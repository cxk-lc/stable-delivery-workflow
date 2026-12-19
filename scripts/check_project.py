#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DoD 可执行校验器：检查项目的「护栏就绪度」信号。

用法:
    python scripts/check_project.py [项目目录] [--commits N] [--before-implementation]
    --before-implementation  完整流程的开工前检查，允许尚未提交的文档，不要求已有交接记录

检查项（逐项 ✓ / ✗）:
    G1  版本护栏   存在 .git 目录
    G2  版本基线   至少 1 个 commit
    G3  纳入管理   AGENTS.md 与 docs/ 已跟踪且无未提交改动
    A1  交付规则   AGENTS.md 含 commit / 测试 / 语种 三类硬规则
    D1  规格文档   docs 双文档存在且表格已填写（启发式）
    D2  数据设计   数据库声明、设计文档互链、表清单及字段类型
    R2/R3 阶段放行  评审状态、授权及一致性依据；开工前检查时均须通过
    V1  验收清单   docs/acceptance-checklist.md 存在
    A2  自测命令   技术方案填写后，AGENTS.md 的运行/测试命令已填写
    P1  任务计划   存在 docs/phase-4-plan.md 时：结构、DAG 无环与同批无依赖校验
    H1  交接记录   阶段四起：结构完整，后续提交有更新或本地校验证据
    V2  验收结论   验收开始后，验收结论、验收人与日期已填写

提示项（ℹ，不计入通过率）:
    C1  提交粒度   最近 N 次提交的文件数分布（>15 个文件视为「一锅烩」信号）
    V3  发布（可选）发布是阶段五的可选子流程：只提示当前状态，绝不参与通过率与退出码
    A2/P1/H1/V2 未到对应阶段或尚未建台账时以提示项出现，不参与通过率

退出码: 存在 ✗ 时返回 1，否则返回 0。
边界: 本脚本只提供「信号」，通过 ≠ 满足验收——人工验证不可省；跳过发布同样不算未完成。
"""
import argparse
import importlib.util
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def run_git(args, cwd):
    return subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""


def without_examples(text):
    """模板字段与链接只认正文，不采纳注释和围栏代码块中的例子。"""
    return re.sub(r"<!--.*?-->|^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$",
                  "", text, flags=re.S | re.M)


def field(text, *labels):
    """只识别同一行中的唯一字段。空值不能借用下一行的标题、命令或签名。"""
    pattern = "|".join(re.escape(label) for label in labels)
    values = re.findall(rf"^[ \t]*[-*]?[ \t]*(?:{pattern})[ \t]*[:：]([^\r\n]*)",
                        without_examples(text), re.M | re.I)
    return values[0].strip() if len(values) == 1 else ""


def placeholder(value):
    return (value.strip(" `-_…./") in {"", "待填", "待确认", "无", "不适用", "未填写"}
            or any(x in value for x in ("{{", "填写后更新", "待填写", "待补充", "（如", "(如"))
            or bool(re.match(r"^(?:TODO|TBD)\b", value, re.I)))


def valid_signature(value):
    name, sep, day = value.rpartition("/")
    if not sep or placeholder(name.strip()) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day.strip()):
        return False
    try:
        date.fromisoformat(day.strip())
    except ValueError:
        return False
    return True


def acceptance_progress(text: str) -> bool:
    """验收清单是否已经开始填写（至少勾选一项）。"""
    return bool(re.search(r"^\s*-\s*\[[xX]\]", text, re.M))


def acceptance_conclusion(text: str) -> tuple:
    """只验证签署字段，不能代替人判断验收是否通过。"""
    conclusion = field(text, "结论")
    if conclusion not in {"通过", "有条件通过", "不通过"}:
        conclusion = ""
    signature = field(text, "验收人 / 日期", "验收人/日期", "验收人")
    return conclusion, signature if valid_signature(signature) else ""


def release_choice(text: str) -> str:
    """读取验收清单中「是否发布」的选择；未填写时返回空串（跳过发布是合法状态）。"""
    value = field(text, "是否发布")
    return value if value in {"立即发布", "仅本地留痕（打 tag 不推送）", "仅本地留痕", "跳过"} else ""


def db_declaration(text: str) -> str:
    """读取技术方案「是否涉及数据库」；返回 yes / no / 空串（未声明或占位）。"""
    value = field(text, "是否涉及数据库")
    return {"是": "yes", "否": "no"}.get(value, "")


def section(text, title):
    """读取模板的一个二级小节，包含下级标题。"""
    for part in re.split(r"^##[ \t]+", text, flags=re.M)[1:]:
        heading, _, body = part.partition("\n")
        if title in heading:
            return body
    return ""


def has_doc_link(text, filename):
    # 两份文档均在 docs/。仅接受同目录的实际 Markdown 链接，忽略示例代码和注释。
    text = re.sub(r"`[^`\n]*`", "", without_examples(text))
    return bool(re.search(r"(?<!!)\[[^\]\n]+\]\([ \t]*(?:\./)?" + re.escape(filename)
                          + r"(?:#[^)\s]*)?[ \t]*\)", text))


def table_data(text, first_columns, second_columns=()):
    """按表头识别模板中的数据行，排除表头、对齐行和无关表格。"""
    active = False
    for line in without_examples(text).splitlines():
        line = line.strip()
        if not line.startswith("|"):
            active = False
            continue
        cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
        if cells[0] in first_columns:
            active = not second_columns or (len(cells) > 1 and cells[1] in second_columns)
        elif active and not all(re.fullmatch(r":?-+:?", c) for c in cells):
            yield cells


def database_issues(target, tech_text, db_text):
    issues = []
    if not has_doc_link(section(tech_text, "数据库表设计"), "database-design.md"):
        issues.append("技术方案第 5 节缺少指向 database-design.md 的有效链接")
    if not (target / "docs/database-design.md").is_file():
        return issues + ["缺少 docs/database-design.md"]
    if not db_text.strip():
        return issues + ["数据库设计文档为空"]
    if not has_doc_link(db_text, "tech-design.md"):
        issues.append("数据库设计未反向链接 tech-design.md")
    if "{{" in db_text or "（表名）" in db_text:
        issues.append("数据库设计仍含模板占位")
    tables = [row[0] for row in table_data(section(db_text, "表清单"), {"表名", "表名称"})]
    if not tables or any(placeholder(name) for name in tables):
        issues.append("表清单缺少有效表名")
    structure = section(db_text, "表结构")
    parts = re.split(r"^###[ \t]+", structure, flags=re.M)
    for name in tables:
        if placeholder(name):
            continue
        # 单表可以直接在表结构下写字段。多表按表名匹配，防止借用其他表的字段。
        body = structure if len(parts) == 1 and len(tables) == 1 else ""
        for part in parts[1:]:
            heading, _, content = part.partition("\n")
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", heading):
                body = content
                break
        rows = list(table_data(body, {"字段", "字段名", "字段名称"}, {"类型", "数据类型", "字段类型"}))
        if not rows or any(len(row) < 2 or placeholder(row[0]) or placeholder(row[1]) for row in rows):
            issues.append(f"{name} 缺少完整的表结构、字段名或字段类型")
    return issues


def design_version(text):
    head = "\n".join(text.splitlines()[:8])
    match = re.search(r"(?:^|[> \t])版本[：:][ \t]*(v?\d[\w.-]*)", head, re.M)
    return match.group(1) if match else ""


def review_issues(text, next_stage, database=None, product_version=""):
    """只检查当前模板记录。评审与授权分开判断，不能从文档存在或表格已填推断。"""
    issues = []
    state = field(text, "评审状态")
    version = design_version(text)
    if state not in {"评审通过", "已跳过"}:
        issues.append("评审尚未结束")
    choice = field(text, "是否需要评审")
    if ((state == "已跳过" and choice in {"是", "需要"})
            or (state == "评审通过" and choice in {"否", "不需要"})):
        issues.append("评审选择与状态冲突")
    if field(text, "允许进入阶段" + next_stage) != "是":
        issues.append(f"未放行阶段{next_stage}")
    if placeholder(field(text, "授权依据")):
        issues.append("缺少授权依据")
    if not version or field(text, "评审版本") != version:
        issues.append("评审版本缺失或与文档版本不一致")
    if next_stage == "四":
        if not product_version or field(text, "已核对产品版本") != product_version:
            issues.append("请对照当前产品版本重新检查技术方案")
        if field(text, "一致性检查") != "通过" or placeholder(field(text, "检查依据与未决事项")):
            issues.append("一致性检查未通过或缺少依据")
        if database is not None:
            scope = field(text, "评审范围")
            db_version = design_version(database)
            if not db_version or not re.search(
                    r"database-design\.md[` \t：:（(]*" + re.escape(db_version) + r"(?![\w.])", scope):
                issues.append("技术评审范围缺少数据库文档或当前版本")
    return issues


def load_handoff_validator():
    """复用 handoff_record.py 的结构校验逻辑；文件缺失时返回 None。"""
    path = Path(__file__).with_name("handoff_record.py")
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("handoff_record_validator", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def load_phase_plan_validator():
    """复用 phase_plan.py 的台账与 DAG 校验逻辑；文件缺失时返回 None。"""
    path = Path(__file__).with_name("phase_plan.py")
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("phase_plan_validator", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="检查项目的交付护栏就绪度信号")
    parser.add_argument("target", nargs="?", default=".", help="项目目录（默认当前目录）")
    parser.add_argument("--commits", type=int, default=5, help="C1 统计的最近提交数（默认 5）")
    parser.add_argument("--before-implementation", action="store_true",
                        help="完整流程开工前核对产品和技术评审、授权及一致性依据，暂不要求已提交文档和交接记录")
    args = parser.parse_args()

    target = Path(args.target).expanduser().resolve()
    if not target.is_dir():
        print(f"[x] 目录不存在: {target}")
        return 1

    results = []  # (编号, 是否通过, 描述, 修复提示)
    infos = []    # (编号, 说明)，不计入通过率
    is_repo = (target / ".git").exists()
    results.append(("G1", is_repo, "版本护栏：.git 目录存在",
                    "见 risk-playbook D3 → 先执行 git init 建立仓库"))

    commit_count = 0
    if is_repo:
        r = run_git(["rev-list", "--count", "HEAD"], target)
        try:
            commit_count = int((r.stdout or "0").strip())
        except ValueError:
            commit_count = 0
    results.append(("G2", commit_count >= 1, f"版本基线：提交数 = {commit_count}",
                    "见 risk-playbook D3 → 创建首次 commit"))

    required = ("AGENTS.md", "docs/product-design.md", "docs/tech-design.md",
                "docs/acceptance-checklist.md")
    if args.before_implementation:
        infos.append(("G3", "开工前允许未提交的设计文档，常规体检再核对 Git 跟踪状态"))
    elif is_repo:
        st = run_git(["status", "--porcelain", "--", "AGENTS.md", "docs"], target)
        lines = [ln for ln in (st.stdout or "").splitlines() if ln.strip()]
        untracked = [ln[3:].strip() for ln in lines if ln.startswith("??")]
        modified = [ln[3:].strip() for ln in lines if not ln.startswith("??")]
        missing = [rel for rel in required if not (target / rel).is_file()]
        not_tracked = []
        for rel in required:
            if (target / rel).is_file():
                r = run_git(["ls-files", "--error-unmatch", rel], target)
                if r.returncode != 0:
                    not_tracked.append(rel)
        notes = []
        if st.returncode:
            notes.append("无法读取工作区状态")
        if missing:
            notes.append(f"缺少: {'、'.join(missing[:5])}")
        if untracked:
            notes.append(f"未跟踪: {'、'.join(untracked[:5])}")
        if modified:
            notes.append(f"未提交: {'、'.join(modified[:5])}")
        if not_tracked:
            notes.append(f"未纳入版本管理: {'、'.join(not_tracked[:5])}")
        g3_ok = not (missing or untracked or modified or not_tracked)
        note = f"（{'；'.join(notes)}）" if notes else ""
        results.append(("G3", g3_ok, "纳入管理：AGENTS.md / docs 已跟踪且无未提交改动" + note,
                        "见 risk-playbook D3/D9 → git add 并提交；确认文件未被 .gitignore 忽略"))
    else:
        results.append(("G3", False, "纳入管理：AGENTS.md / docs 已跟踪且无未提交改动（无仓库）",
                        "见 risk-playbook D3 → 先建立仓库"))

    agents = read_text(target / "AGENTS.md")
    has_commit = ("commit" in agents.lower()) or ("提交" in agents)
    has_test = ("测试" in agents) or ("test" in agents.lower())
    has_lang = (("语种" in agents) or ("统一使用" in agents) or ("提交信息" in agents)
                or ("language" in agents.lower()) or ("commit message" in agents.lower()))
    missing = [n for n, ok in (("commit 规则", has_commit), ("测试规则", has_test), ("语种规则", has_lang)) if not ok]
    a1_ok = bool(agents.strip()) and not missing
    note = f"（缺: {'、'.join(missing)}）" if missing else ""
    results.append(("A1", a1_ok, "交付规则：AGENTS.md 含 commit / 测试 / 语种" + note,
                    "见 risk-playbook D2/D4 → 按 assets/AGENTS.template.md 补齐规则"))

    d_ok, d_note = True, []
    empty_row = re.compile(r"^\|[ \t]*\|[ \t]*\|[ \t]*必须[ \t]*\|", re.M)
    empty_field = re.compile(r"^\|[ \t]*(语言|框架|构建工具)[ \t]*\|[ \t]*\|", re.M)
    product_text = read_text(target / "docs/product-design.md")
    tech_text = read_text(target / "docs/tech-design.md")
    doc_filled = {}
    for rel, text in (("docs/product-design.md", product_text), ("docs/tech-design.md", tech_text)):
        filled = bool(text.strip()) and not (empty_row.search(text) or empty_field.search(text))
        doc_filled[rel] = filled
        if not text:
            d_ok = False
            d_note.append(f"缺少 {rel}")
        elif not filled:
            d_ok = False
            d_note.append(f"{rel} 表格疑似未填写")
    results.append(("D1", d_ok, "规格文档：" + ("双文档已填写" if d_ok else "；".join(d_note)),
                    "见 risk-playbook D1/D8 → 补做文档（模板见 assets/）"))

    # 用户可能已评审文档但尚未授权开发。仅在显式放行或开工前检查时要求放行证据。
    preflight = args.before_implementation
    wants_implementation = field(tech_text, "允许进入阶段四") == "是"
    db_state = db_declaration(tech_text)
    database = read_text(target / "docs/database-design.md") if db_state == "yes" else None
    checks = (("R2", "产品设计", product_text, "三"), ("R3", "技术设计", tech_text, "四"))
    for code, label, doc, next_stage in checks:
        state = field(doc, "评审状态") or "无当前评审记录"
        description = f"{label}：{state}"
        if preflight or wants_implementation or field(doc, "允许进入阶段" + next_stage) == "是":
            issues = review_issues(doc, next_stage, database, design_version(product_text))
            note = "；".join(issues) if issues else f"已记录进入阶段{next_stage}的授权"
            results.append((code, not issues, f"{description}，{note}",
                            "核对当前版本的用户决定与检查依据，未授权时暂停，不得代填"))
        else:
            infos.append((code, f"{description}，未记录进入阶段{next_stage}的授权"))

    # D2：确认数据库声明，不能仅搜索文件名或检查文件存在。
    if db_state == "yes":
        db_notes = database_issues(target, tech_text, database)
        note = "；".join(db_notes) if db_notes else "文档互链、表清单与字段类型已核对"
        results.append(("D2", not db_notes, "数据库表设计：" + note,
                        "见 assets/database-design-template.md，补齐表清单、表结构和双向链接"))
    elif db_state == "no":
        infos.append(("D2", "数据库表设计：技术方案声明不涉及数据库，跳过"))
    elif preflight or wants_implementation or (doc_filled["docs/tech-design.md"] and "是否涉及数据库" in tech_text):
        results.append(("D2", False, "数据库表设计：是否涉及数据库尚未明确",
                        "在技术方案第 5 节填写「是」或「否」"))
    elif doc_filled["docs/tech-design.md"]:
        infos.append(("D2", "数据库表设计：尚未声明是否涉及数据库，暂不检查"))

    v1_ok = (target / "docs" / "acceptance-checklist.md").is_file()
    results.append(("V1", v1_ok, "验收清单：docs/acceptance-checklist.md 存在",
                    "见 risk-playbook D11 → 从 assets/acceptance-checklist.md 复制"))

    # A2：技术方案填写后，运行/测试命令必须就绪（阶段四 AI 自测的前提）
    tech_filled = doc_filled.get("docs/tech-design.md", False)
    run_cmd = field(agents, "运行命令", "Run command")
    test_cmd = field(agents, "测试命令", "Test command")
    cmd_missing = [name for name, cmd in (("运行命令", run_cmd), ("测试命令", test_cmd)) if placeholder(cmd)]
    a2_ok = not cmd_missing
    if tech_filled or preflight or wants_implementation:
        cmd_note = f"缺/未填: {'、'.join(cmd_missing)}" if cmd_missing else "运行和测试命令已填写"
        results.append(("A2", a2_ok, "自测命令：" + cmd_note,
                        "见 risk-playbook D4 → 在 AGENTS.md 填写运行/测试命令"))
    else:
        infos.append(("A2", "自测命令：技术方案尚未填写，暂不检查"))

    # P1（渐进式）：存在阶段四任务台账时强校验结构与 DAG；尚未创建时仅提示，兼容存量项目
    plan_rel = "docs/phase-4-plan.md"
    plan_path = target / plan_rel
    if plan_path.is_file():
        plan_validator = load_phase_plan_validator()
        if not plan_validator:
            results.append(("P1", False, "任务计划：无法加载 phase_plan.py 校验器",
                            "核对技能包中 scripts/phase_plan.py 是否完整"))
        else:
            plan_text = read_text(plan_path)
            plan_issues = plan_validator.validate_text(plan_text)
            if plan_issues:
                note = "；".join(plan_issues[:3])
                results.append(("P1", False, f"任务计划：docs/phase-4-plan.md 待修正（{note}）",
                                "运行 python scripts/phase_plan.py validate <项目> 查看并修复"))
            else:
                parsed = plan_validator.parse_plan(plan_text)
                tasks = plan_validator.all_tasks(parsed)
                mode = parsed["meta"].get("execution_mode", "待用户选择")
                results.append(("P1", True,
                                f"任务计划：{len(parsed['batches'])} 批次、{len(tasks)} 项子任务，DAG 校验通过（模式：{mode}）",
                                ""))
    elif preflight:
        infos.append(("P1", "任务计划：开工前检查不要求提前创建 docs/phase-4-plan.md"))
    elif wants_implementation or (target / "docs" / "handoff-record.md").is_file():
        infos.append(("P1", "任务计划：尚未创建 docs/phase-4-plan.md（可按 references/phase-plan.md 拆解任务并选择串/并行）"))
    else:
        infos.append(("P1", "任务计划：尚未进入阶段四，暂不检查"))

    # H1：阶段四起必须维护交接记录（结构完整 + 与代码提交同步）
    record_rel = "docs/handoff-record.md"
    record_path = target / record_rel
    # 旧项目和独立交接也可做体检，但记录存在本身不代表用户授权开发。
    prior_record = ""
    if is_repo and commit_count and not preflight:
        r = run_git(["log", "-1", "--format=%H", "--", record_rel], target)
        prior_record = r.stdout.strip() if r.returncode == 0 else ""
    if preflight:
        infos.append(("H1", "开工前检查不要求事先创建交接记录"))
    elif wants_implementation or record_path.is_file() or prior_record:
        if not record_path.is_file():
            results.append(("H1", False, "交接记录：docs/handoff-record.md 尚未创建",
                            "见 references/handoff-record.md，确认已放行后再建立或恢复交接记录"))
        else:
            notes = []
            validator = load_handoff_validator()
            record_text = read_text(record_path)
            if validator:
                notes.extend(validator.validate_text(record_text))
            else:
                notes.append("无法加载交接记录校验器")
            if is_repo:
                if not prior_record or run_git(["cat-file", "-e", f"HEAD:{record_rel}"], target).returncode:
                    notes.append("记录尚未提交")
                elif validator:
                    try:
                        behind = validator.unverified_commit_count(target, prior_record)
                    except RuntimeError as exc:
                        notes.append(f"无法核对提交：{exc}")
                    else:
                        if behind:
                            notes.append(f"{behind} 个提交缺少交接更新或本地校验证据")
            note = f"（{'；'.join(notes[:3])}）" if notes else ""
            desc = ("交接记录：结构完整且已同步到当前 commit" if not notes
                    else "交接记录：结构 / 同步状态待处理" + note)
            results.append(("H1", not notes, desc,
                            "核对历史提交，刷新并提交记录。check --stamp 仅用于后续提交"))
    else:
        infos.append(("H1", "交接记录：尚无阶段四放行或交接记录，暂不检查"))

    # V2：验收开始后，结论与验收人必须落字
    acceptance = read_text(target / "docs" / "acceptance-checklist.md")
    conclusion, reviewer = acceptance_conclusion(acceptance)
    if acceptance_progress(acceptance) or conclusion or reviewer:
        v2_ok = bool(conclusion and reviewer)
        note = f"结论为「{conclusion}」，验收人及日期已填写" if v2_ok else "缺少有效的结论、验收人或日期"
        results.append(("V2", v2_ok, "验收结论：" + note,
                        "见 risk-playbook D11，填写验收结论，并由验收人按「姓名 / YYYY-MM-DD」签署"))
    else:
        infos.append(("V2", "验收结论：验收尚未开始，暂不检查"))

    # V3（仅提示，不计入通过率）：发布是阶段五的可选子流程，跳过不影响闭环
    choice = release_choice(acceptance)
    if (target / "docs" / "release-record.md").is_file():
        infos.append(("V3", "发布（可选）：docs/release-record.md 已归档"))
    elif choice:
        infos.append(("V3", f"发布（可选）：验收清单记录「{choice}」——跳过不影响闭环"))
    elif conclusion in {"通过", "有条件通过"} and reviewer:
        infos.append(("V3", "发布（可选）：尚未记录「是否发布」——跳过不影响闭环（见 references/release-subflow.md）"))

    c1_info = ""
    if is_repo and commit_count > 0:
        r = run_git(["log", f"-{args.commits}", "--pretty=format:@@%h", "--name-only"], target)
        counts, cur = {}, None
        for line in (r.stdout or "").splitlines():
            if line.startswith("@@"):
                cur = line[2:]
                counts[cur] = 0
            elif line.strip() and cur:
                counts[cur] += 1
        if counts:
            dist = "、".join(f"{h}={n}" for h, n in counts.items())
            big = [h for h, n in counts.items() if n > 15]
            c1_info = f"最近 {len(counts)} 次提交的文件数：{dist}"
            if big:
                c1_info += f"（{ '、'.join(big) } 超过 15 个文件，可能是「一锅烩」提交）"

    print(f"项目目录: {target}")
    print("=" * 60)
    passed = 0
    for cid, ok, text, hint in results:
        passed += 1 if ok else 0
        print(f"[{'✓' if ok else '✗'}] {cid}  {text}")
        if not ok:
            print(f"      ↳ {hint}")
    if c1_info:
        print(f"[ℹ] C1  {c1_info}")
    for cid, text in infos:
        print(f"[ℹ] {cid}  {text}")
    print("=" * 60)
    print(f"通过 {passed}/{len(results)} 项。")
    print("提示：本脚本仅提供「护栏信号」；通过 ≠ 满足验收——人工验证不可省。")
    if not d_ok:
        print("提示：刚初始化的项目 D1 未通过属预期；填写 docs 后复查。")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
