#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段四开发任务规划、DAG 校验与进度查询脚本（Phase 4 Plan）

用途:
    管理阶段四开工前的任务明细台账与并行派发计划（docs/phase-4-plan.md），
    并在阶段四开发中随时输出标准 Markdown 进度汇总表。

用法:
    python phase_plan.py init <项目目录> [--force] [--dry-run]
    python phase_plan.py validate <项目目录> [--strict-mode]
    python phase_plan.py progress <项目目录> [--batch N] [--detail] [--next] [--sync]
    python phase_plan.py update <项目目录> [--task ID --status 状态 ...] [--mode 模式] [--sync]

状态枚举:
    pending / 待开始      -> ⬜ 待开始
    in_progress / 进行中  -> 🚧 进行中
    done / 已完成         -> ✅ 已完成
    blocked / 阻塞        -> ⛔ 阻塞

退出码: 0 成功 / 校验通过；1 失败 / 校验不通过。
"""
import argparse
import re
import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = SCRIPT_DIR.parent / "assets"
PLAN_REL = Path("docs") / "phase-4-plan.md"
TEMPLATE_NAME = "phase-4-plan-template.md"

SUMMARY_START = "<!-- AUTO:SUMMARY:START -->"
SUMMARY_END = "<!-- AUTO:SUMMARY:END -->"

STATUS_LABELS = {
    "pending": "⬜ 待开始",
    "in_progress": "🚧 进行中",
    "done": "✅ 已完成",
    "blocked": "⛔ 阻塞",
}

STATUS_ALIASES = {
    "pending": "pending",
    "todo": "pending",
    "⬜": "pending",
    "待开始": "pending",
    "未开始": "pending",
    "⬜ 待开始": "pending",
    "in_progress": "in_progress",
    "in-progress": "in_progress",
    "wip": "in_progress",
    "doing": "in_progress",
    "🚧": "in_progress",
    "进行中": "in_progress",
    "开发中": "in_progress",
    "🚧 进行中": "in_progress",
    "done": "done",
    "completed": "done",
    "✅": "done",
    "已完成": "done",
    "完成": "done",
    "✅ 已完成": "done",
    "blocked": "blocked",
    "⛔": "blocked",
    "阻塞": "blocked",
    "已阻塞": "blocked",
    "⛔ 阻塞": "blocked",
}

VALID_MODES = {"待用户选择", "串行开发", "并行开发", "混合模式"}
CONFIRMED_MODES = {"串行开发", "并行开发", "混合模式"}
EMPTY_VALUES = {"", "-", "—", "--", "无", "none", "n/a", "不适用"}
BAD_TOKENS = ("{{", "}}", "待填写", "待补充", "TODO", "TBD")

# ── 模板降级兜底（权威源：assets/phase-4-plan-template.md） ────────────────
# 仅在 assets 缺失时使用；修改模板时必须同步本常量（反向亦然），保持逐字一致。
PLAN_FALLBACK = """---
record: phase-4-plan
project: {{PROJECT_NAME}}
product_version: {{PRODUCT_VERSION}}
tech_version: {{TECH_VERSION}}
database_version: {{DB_VERSION}}
execution_mode: 待用户选择
mode_decision: 待用户确认（串行开发 / 并行开发 / 混合模式）
updated_at: {{UPDATED_AT}}
---

# 阶段四开发任务规划与台账 · {{PROJECT_NAME}}

> 用途：阶段四（产品实现）开工前的任务拆解、依赖分析、多智能体/多会话并行派发建议与实时进度台账。
> 生成与查询：`python scripts/phase_plan.py init|validate|progress|update <项目目录>`。
> 与交接记录分工：本文件管理细粒度任务批次、依赖与派发；`docs/handoff-record.md` 管理跨会话进度快照与 commit 门禁。
> 执行前须由用户确认 `execution_mode`（`串行开发` / `并行开发` / `混合模式`），未确认前不擅自并行派发或开始编码。

## 一、批次进度汇总

<!-- AUTO:SUMMARY:START -->
### 阶段四 1 批次进度汇总（共 1 项子任务）

详细台账见 `docs/phase-4-plan.md` 与 `docs/handoff-record.md`：

| 批次 | 主题 | 进度 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|
| 第一批 | 基础骨架与核心实现 | **0 / 1 ⬜** | — | `T01`（待填写任务范围） |
<!-- AUTO:SUMMARY:END -->

## 二、依赖关系与串/并行派发建议

### 2.1 批次依赖拓扑

```text
第一批（基座与公共契约锁定）
  T01 ...
    ↓
第二批（模块边界隔离，可按需并行）
  ...
```

### 2.2 执行模式对比与推荐

| 模式 | 执行方式 | 预计并行度 | 适用条件 | 优缺点 |
|---|---|---|---|---|
| 串行开发 | 单会话按批次与编号顺序逐项完成 | 1 | 任务少、模块强耦合或希望零合并成本 | 协调成本最低；总耗时较长 |
| 并行开发 | 前置基座批次串行锁契约，后续批次按写边界拆分多智能体/多会话并行 | 按批次最大可并行数填写 | 批次内任务无依赖且目录边界隔离 | 明显压缩开发周期；需按批合并与主会话统一收口 |
| 混合模式 | 仅对高收益独立批次并行，其余批次串行 | 按批次指定 | 核心模块独立、联调与收口强耦合 | 兼顾速度与可控性 |

- 推荐模式：（AI 根据任务数、依赖深度与修改域隔离度给出建议及理由）
- 用户确认结果：（填写「串行开发 / 并行开发 / 混合模式」及确认日期，并同步更新顶部 `execution_mode` 与 `mode_decision`）

### 2.3 多智能体 / 多会话派发建议

| 批次 | 泳道 / 智能体 | 建议分支 / worktree | 认领任务 | 允许写入范围 | 禁止触碰范围 | 自测验收命令 |
|---|---|---|---|---|---|---|
| 第一批 | 主会话（串行） | 当前开发分支 | `T01` | （填写模块目录） | — | （填写测试命令） |

### 2.4 并行开发护栏

1. **契约先行**：数据库 Schema/迁移、公共类型与共享接口定义放在前置批次先锁定，再扇出下游并行任务。
2. **工作区隔离**：并行会话按任务或泳道使用独立 `git worktree` / 特性分支，禁止多个智能体同时直接修改同一工作区。
3. **写边界清晰**：每个派发任务明确「允许写入范围」与「禁止触碰范围」，避免公共配置或路由文件并发冲突。
4. **台账归口更新**：各并行子会话只交付代码、测试证据与结构化回执；`docs/phase-4-plan.md` 与 `docs/handoff-record.md` 由主协调会话合并分支后统一更新并提交。

## 三、任务明细台账

> 状态枚举：`⬜ 待开始` / `🚧 进行中` / `✅ 已完成` / `⛔ 阻塞`。
> 说明：任务处于 `🚧 进行中` 且有阶段性产出时，可在「阶段标签」填写简短标签（如 `评审完`、`合成通过`），否则填 `—`；已完成但仍需真实现场核验的事项，可将核验提示保留在「剩余 / 待办」列。

### 第一批：基础骨架与核心实现

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T01` | （待填写：依据产品与技术文档拆解任务） | — | （模块路径 / 文档章节） | ⬜ 待开始 | — | — | 待拆解 |

## 四、并行子会话回执与收口约定

- 每个并行子会话完成后按以下四项回报主会话：
  1. 任务 ID 与分支 / commit 短哈希；
  2. 实际改动文件列表（确认未越出允许写入范围）；
  3. 自测命令与结果摘要（附日志/截图路径，如有）；
  4. 剩余待核验事项或新发现风险（无则写「无」）。
- 主会话合并并通过回归验证后，运行 `python scripts/phase_plan.py update . --task <ID> --status done --done "<摘要>" --sync` 更新台账，再刷新 `docs/handoff-record.md` 并提交。
"""


# ── 基础工具 ───────────────────────────────────────────────

def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""


def write_text_lf(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def load_template():
    path = ASSETS_DIR / TEMPLATE_NAME
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return PLAN_FALLBACK


def project_name(target):
    agents = read_text(Path(target) / "AGENTS.md")
    m = re.search(r"^[ \t]*[-*]?[ \t]*项目名称[:：][ \t]*(.+)$", agents, re.M)
    if m:
        name = m.group(1).strip()
        if name and "{{" not in name:
            return name
    return Path(target).name


def design_version(text):
    head = "\n".join(text.splitlines()[:8])
    m = re.search(r"(?:^|[> \t])版本[：:][ \t]*(v?\d[\w.-]*)", head, re.M)
    return m.group(1) if m else ""


def render_template(target):
    target = Path(target)
    prod = read_text(target / "docs" / "product-design.md")
    tech = read_text(target / "docs" / "tech-design.md")
    db = read_text(target / "docs" / "database-design.md")

    prod_ver = design_version(prod) or ("未注明" if prod else "未找到")
    tech_ver = design_version(tech) or ("未注明" if tech else "未找到")
    db_ver = design_version(db) or ("未注明" if db else "不涉及")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    return (
        load_template()
        .replace("{{PROJECT_NAME}}", project_name(target))
        .replace("{{PRODUCT_VERSION}}", prod_ver)
        .replace("{{TECH_VERSION}}", tech_ver)
        .replace("{{DB_VERSION}}", db_ver)
        .replace("{{UPDATED_AT}}", now)
    )


def clean_cell(value):
    return (value or "").strip()


def is_empty(value):
    return clean_cell(value).strip("`").lower() in EMPTY_VALUES


def strip_code(value):
    return clean_cell(value).strip("`").strip()


def normalize_status(raw):
    s = clean_cell(raw)
    if not s:
        return ""
    key = re.sub(r"\s+", " ", s).lower()
    if key in STATUS_ALIASES:
        return STATUS_ALIASES[key]
    if s in STATUS_ALIASES:
        return STATUS_ALIASES[s]
    # 兜底按前缀符号识别
    if s.startswith("✅"):
        return "done"
    if s.startswith("🚧"):
        return "in_progress"
    if s.startswith("⬜"):
        return "pending"
    if s.startswith("⛔"):
        return "blocked"
    return ""


def parse_deps(raw):
    if is_empty(raw):
        return []
    parts = re.split(r"[,，、;；\s]+", clean_cell(raw))
    deps = []
    for p in parts:
        token = strip_code(p)
        if token and token.lower() not in EMPTY_VALUES:
            deps.append(token)
    return deps


def split_row(line):
    """按 Markdown 表格分隔符拆分单元格，支持单元格内的转义管道符 \\|。"""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells = re.split(r"(?<!\\)\|", s)
    return [c.replace(r"\|", "|").strip() for c in cells]


def format_row(cells):
    escaped = [str(c).replace("|", r"\|").replace("\n", " ").strip() for c in cells]
    return "| " + " | ".join(escaped) + " |"


# ── 解析台账 ───────────────────────────────────────────────

def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    return meta


def parse_batch_heading(heading):
    """拆分三级标题为 (批次标签, 主题)，如 '第一批：数据库与同步' -> ('第一批', '数据库与同步')。"""
    h = heading.strip()
    m = re.match(r"^((?:第\s*[一二三四五六七八九十百\d]+\s*批|Batch\s*\d+))\s*(?:[：:\-·—]\s*(.*))?$", h, re.I)
    if m:
        label = re.sub(r"\s+", "", m.group(1)) if m.group(1).startswith("第") else m.group(1).strip()
        theme = (m.group(2) or "").strip() or label
        return label, theme
    return h, h


def find_task_section_bounds(lines):
    """定位「## 三、任务明细台账」或包含「任务明细」的二级小节起止行号。"""
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^##\s+", line):
            if start is not None:
                return start, i
            if "任务明细" in line:
                start = i
    if start is not None:
        return start, len(lines)
    return None, None


def parse_plan(text):
    """解析 docs/phase-4-plan.md，返回结构化字典。"""
    lines = text.splitlines()
    meta = parse_frontmatter(text)
    sec_start, sec_end = find_task_section_bounds(lines)
    batches = []
    if sec_start is None:
        return {"meta": meta, "batches": batches, "has_task_section": False}

    cur_batch = None
    in_fence = False
    headers = None

    for idx in range(sec_start + 1, sec_end):
        line = lines[idx]
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        m = re.match(r"^###\s+(.+)$", line)
        if m:
            label, theme = parse_batch_heading(m.group(1))
            cur_batch = {
                "index": len(batches) + 1,
                "label": label,
                "theme": theme,
                "heading_line": idx,
                "tasks": [],
                "has_stage_col": True,
            }
            batches.append(cur_batch)
            headers = None
            continue

        if cur_batch is None:
            continue

        if not stripped.startswith("|"):
            headers = None
            continue

        cells = split_row(stripped)
        if not cells:
            continue

        # 识别表头
        if headers is None:
            first = cells[0].replace(" ", "").lower()
            if first in {"任务id", "id", "编号"}:
                headers = cells
                cur_batch["has_stage_col"] = any("阶段" in h for h in headers)
            continue

        # 跳过对齐行
        if all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c):
            continue

        # 映射列
        def col(name_keywords, fallback_idx=None):
            for hi, h in enumerate(headers):
                if any(kw in h for kw in name_keywords) and hi < len(cells):
                    return cells[hi]
            if fallback_idx is not None and fallback_idx < len(cells):
                return cells[fallback_idx]
            return ""

        task_id = strip_code(col(("任务 ID", "任务ID", "ID", "编号"), 0))
        title = clean_cell(col(("名称", "范围", "任务"), 1))
        deps_raw = clean_cell(col(("前置依赖", "依赖"), 2))
        scope = clean_cell(col(("修改域", "关联文档", "模块"), 3))
        status_raw = clean_cell(col(("状态",), 4))
        has_stage = any("阶段" in h for h in headers)
        if has_stage:
            stage = clean_cell(col(("阶段标签", "阶段"), 5))
            done_note = clean_cell(col(("已完成", "交付", "专项"), 6))
            todo_note = clean_cell(col(("剩余", "待办"), 7))
        else:
            stage = "—"
            done_note = clean_cell(col(("已完成", "交付", "专项"), 5))
            todo_note = clean_cell(col(("剩余", "待办"), 6))

        cur_batch["tasks"].append({
            "id": task_id,
            "title": title,
            "deps_raw": deps_raw,
            "deps": parse_deps(deps_raw),
            "scope": scope,
            "status_raw": status_raw,
            "status": normalize_status(status_raw),
            "stage": "" if is_empty(stage) else stage,
            "done_note": "" if is_empty(done_note) else done_note,
            "todo_note": "" if is_empty(todo_note) else todo_note,
            "line_index": idx,
            "batch_index": cur_batch["index"],
            "batch_label": cur_batch["label"],
            "batch_theme": cur_batch["theme"],
            "col_count": len(headers),
            "has_stage_col": has_stage,
        })

    return {"meta": meta, "batches": batches, "has_task_section": True}


def all_tasks(plan):
    out = []
    for b in plan["batches"]:
        out.extend(b["tasks"])
    return out


# ── 校验逻辑（供 validate 与 check_project.py 共用） ────────

def find_cycle(graph):
    """三色 DFS 检出依赖环，返回环路节点列表或空列表。"""
    color = {}  # 0=未访 1=访问中 2=已完成
    stack = []

    def dfs(node):
        color[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if nxt not in graph:
                continue
            state = color.get(nxt, 0)
            if state == 1:
                pos = stack.index(nxt)
                return stack[pos:] + [nxt]
            if state == 0:
                cyc = dfs(nxt)
                if cyc:
                    return cyc
        stack.pop()
        color[node] = 2
        return []

    for node in graph:
        if color.get(node, 0) == 0:
            cyc = dfs(node)
            if cyc:
                return cyc
    return []


def validate_text(text, strict_mode=False):
    """校验阶段四任务计划文本，返回问题列表（空列表表示通过）。"""
    issues = []
    if not text or not text.strip():
        return ["阶段四任务计划文档为空"]

    # 忽略 HTML 注释与代码块后再查占位符
    body_only = re.sub(r"<!--.*?-->|^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$",
                       "", text, flags=re.S | re.M)
    for tok in BAD_TOKENS:
        if tok in body_only:
            issues.append(f"仍包含模板占位符「{tok}」")
            break

    plan = parse_plan(text)
    meta = plan["meta"]
    if meta.get("record") != "phase-4-plan":
        issues.append("frontmatter 缺少 record: phase-4-plan")

    mode = meta.get("execution_mode", "")
    if mode not in VALID_MODES:
        issues.append(f"execution_mode 非法（当前：{mode or '空'}；应为 待用户选择 / 串行开发 / 并行开发 / 混合模式）")
    elif strict_mode and mode not in CONFIRMED_MODES:
        issues.append("执行模式尚未由用户确认（当前仍为「待用户选择」）")

    if not plan["has_task_section"]:
        issues.append("缺少「## 三、任务明细台账」小节")
        return issues

    batches = plan["batches"]
    if not batches:
        issues.append("任务明细台账下未找到任何批次（需要 `### 第一批：主题`）")
        return issues

    tasks = all_tasks(plan)
    if not tasks:
        issues.append("任务明细台账中没有任何任务条目")
        return issues

    seen = {}
    graph = OrderedDict()
    for t in tasks:
        tid = t["id"]
        if not tid:
            issues.append(f"{t['batch_label']} 存在空任务 ID")
            continue
        if tid in seen:
            issues.append(f"任务 ID 重复：{tid}")
        else:
            seen[tid] = t
            graph[tid] = list(t["deps"])
        if not t["status"]:
            issues.append(f"任务 {tid} 状态非法（当前：{t['status_raw'] or '空'}）")

    # 依赖存在性与批次顺序校验
    for t in tasks:
        tid = t["id"]
        if not tid:
            continue
        for dep in t["deps"]:
            if dep == tid:
                issues.append(f"任务 {tid} 不能依赖自身")
            elif dep not in seen:
                issues.append(f"任务 {tid} 的前置依赖不存在：{dep}")
            else:
                dep_batch = seen[dep]["batch_index"]
                cur_batch = t["batch_index"]
                if dep_batch == cur_batch:
                    issues.append(f"同批次依赖冲突：{t['batch_label']} 中 {tid} 依赖同批任务 {dep}（无法同批并行）")
                elif dep_batch > cur_batch:
                    issues.append(f"批次顺序倒挂：{t['batch_label']} 的 {tid} 依赖更晚批次的 {dep}（{seen[dep]['batch_label']}）")

    cycle = find_cycle(graph)
    if cycle:
        issues.append("存在循环依赖：" + " -> ".join(cycle))

    return issues


# ── 进度汇总与就绪任务 ─────────────────────────────────────

def format_batch_progress(tasks):
    total = len(tasks)
    if total == 0:
        return "**0 / 0 ⬜**"

    done = [t for t in tasks if t["status"] == "done"]
    in_prog = [t for t in tasks if t["status"] == "in_progress"]
    blocked = [t for t in tasks if t["status"] == "blocked"]
    pending = [t for t in tasks if t["status"] == "pending"]

    if len(done) == total:
        return f"**{total} / {total} ✅**"
    if len(pending) == total:
        return f"**0 / {total} ⬜**"

    staged = [t for t in in_prog if t["stage"]]
    if staged:
        parts = []
        if done:
            parts.append(f"{len(done)} 完成")
        counts = OrderedDict()
        for t in staged:
            counts[t["stage"]] = counts.get(t["stage"], 0) + 1
        for label, cnt in counts.items():
            parts.append(f"{cnt} {label}")
        plain_in_prog = len(in_prog) - len(staged)
        if plain_in_prog:
            parts.append(f"{plain_in_prog} 进行中")
        text = f"{' + '.join(parts)} / {total} 🚧"
        if blocked:
            text += f"（{len(blocked)} 阻塞 ⛔）"
        return text

    if not done and not in_prog and blocked:
        return f"**0 / {total} ⛔**（{len(blocked)} 阻塞）"

    base = f"**{len(done)} / {total} 🚧**"
    if blocked:
        base += f"（{len(blocked)} 阻塞 ⛔）"
    return base


def format_done_column(tasks):
    items = []
    for t in tasks:
        if t["status"] == "done":
            if t["done_note"]:
                items.append(f"`{t['id']}`（{t['done_note']}）")
            else:
                items.append(f"`{t['id']}`")
        elif t["status"] == "in_progress" and (t["done_note"] or t["stage"]):
            note = t["done_note"] or t["stage"]
            items.append(f"`{t['id']}`（{note}）")
    return "、".join(items) if items else "—"


def format_todo_column(tasks):
    items = []
    for t in tasks:
        if t["status"] != "done":
            desc = t["todo_note"] or t["title"]
            suffix = " [阻塞]" if t["status"] == "blocked" and "阻塞" not in desc else ""
            if desc:
                items.append(f"`{t['id']}`（{desc}{suffix}）")
            else:
                items.append(f"`{t['id']}`{suffix}")
        elif t["todo_note"]:
            # 已完成但保留了现场/真实环境待核验附注
            items.append(f"`{t['id']}`（{t['todo_note']}）")
    return "、".join(items) if items else "—"


def render_summary_markdown(plan, batch_filter=None):
    batches = plan["batches"]
    if batch_filter is not None:
        batches = [b for b in batches if b["index"] == batch_filter]
    total_tasks = sum(len(b["tasks"]) for b in batches)

    if batch_filter is not None and batches:
        heading = f"### 阶段四 批次进度汇总（{batches[0]['label']}，共 {total_tasks} 项子任务）"
    else:
        heading = f"### 阶段四 {len(batches)} 批次进度汇总（共 {total_tasks} 项子任务）"

    lines = [
        heading,
        "",
        "详细台账见 `docs/phase-4-plan.md` 与 `docs/handoff-record.md`：",
        "",
        "| 批次 | 主题 | 进度 | 已完成交付与专项记录 | 剩余 / 待办 |",
        "|---|---|---|---|---|",
    ]
    for b in batches:
        row = format_row([
            b["label"],
            b["theme"],
            format_batch_progress(b["tasks"]),
            format_done_column(b["tasks"]),
            format_todo_column(b["tasks"]),
        ])
        lines.append(row)
    return "\n".join(lines)


def ready_tasks(plan):
    """返回所有状态为待开始且前置依赖全部已完成的任务列表。"""
    by_id = {t["id"]: t for t in all_tasks(plan) if t["id"]}
    ready = []
    for t in all_tasks(plan):
        if t["status"] != "pending":
            continue
        if all(dep in by_id and by_id[dep]["status"] == "done" for dep in t["deps"]):
            ready.append(t)
    return ready


def render_next_markdown(plan):
    ready = ready_tasks(plan)
    if not ready:
        return "\n> 当前没有依赖已满足且待开始的任务（可能全部已完成、进行中或被前置依赖阻塞）。"
    lines = ["", "> **当前可立即派发的就绪任务（前置依赖均已满足）：**"]
    by_batch = OrderedDict()
    for t in ready:
        by_batch.setdefault(t["batch_label"], []).append(t)
    for label, group in by_batch.items():
        hint = "（同批无内部依赖，可并行派发）" if len(group) > 1 else ""
        lines.append(f"> - **{label}**{hint}：")
        for t in group:
            scope = f"｜修改域：{t['scope']}" if t["scope"] and not is_empty(t["scope"]) else ""
            lines.append(f">   - `{t['id']}` {t['title']}{scope}")
    return "\n".join(lines)


def render_detail_markdown(plan, batch_filter=None):
    batches = plan["batches"]
    if batch_filter is not None:
        batches = [b for b in batches if b["index"] == batch_filter]
    unfinished = [
        t for b in batches for t in b["tasks"]
        if t["status"] != "done" or t["todo_note"]
    ]
    if not unfinished:
        return "\n> 所有筛选批次内无剩余未完成或待核验事项。"
    lines = [
        "",
        "#### 未完成 / 待核验明细",
        "",
        "| 批次 | 任务 ID | 状态 | 阶段标签 | 任务与剩余待办 |",
        "|---|---|---|---|---|",
    ]
    for t in unfinished:
        detail = t["todo_note"] or t["title"]
        lines.append(format_row([
            t["batch_label"],
            f"`{t['id']}`",
            STATUS_LABELS.get(t["status"], t["status_raw"]),
            t["stage"] or "—",
            detail,
        ]))
    return "\n".join(lines)


# ── 文档同步与更新 ─────────────────────────────────────────

def update_frontmatter_field(text, key, value):
    m = re.match(r"^(---\s*\n)(.*?)(\n---\s*\n)", text, re.S)
    if not m:
        return text
    fm = m.group(2)
    pattern = re.compile(rf"^{re.escape(key)}:[ \t]*.*$", re.M)
    new_line = f"{key}: {value}"
    if pattern.search(fm):
        fm = pattern.sub(lambda _: new_line, fm, count=1)
    else:
        fm = fm.rstrip("\n") + "\n" + new_line
    return m.group(1) + fm + m.group(3) + text[m.end():]


def sync_summary_block(text):
    plan = parse_plan(text)
    summary = render_summary_markdown(plan)
    if SUMMARY_START in text and SUMMARY_END in text:
        pattern = re.compile(
            re.escape(SUMMARY_START) + r".*?" + re.escape(SUMMARY_END),
            re.S,
        )
        replacement = f"{SUMMARY_START}\n{summary}\n{SUMMARY_END}"
        text = pattern.sub(lambda _: replacement, text, count=1)
    else:
        # 若手工删掉了标记注释，在「## 一、批次进度汇总」下方重插
        m = re.search(r"^##\s+一、批次进度汇总[^\n]*\n", text, re.M)
        if m:
            nxt = re.search(r"^##\s+", text[m.end():], re.M)
            end = m.end() + nxt.start() if nxt else len(text)
            replacement = f"\n{SUMMARY_START}\n{summary}\n{SUMMARY_END}\n\n"
            text = text[:m.end()] + replacement + text[end:]
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return update_frontmatter_field(text, "updated_at", now)


def apply_task_update(text, task_id, status=None, stage=None, done_note=None, todo_note=None):
    plan = parse_plan(text)
    target = None
    for t in all_tasks(plan):
        if t["id"] == task_id:
            target = t
            break
    if target is None:
        raise ValueError(f"未在任务明细台账中找到任务 ID：{task_id}")

    new_status = target["status"]
    if status is not None:
        new_status = normalize_status(status)
        if not new_status:
            raise ValueError(f"无法识别的状态值：{status}（支持 pending / in_progress / done / blocked）")

    new_stage = target["stage"] if stage is None else ("" if is_empty(stage) else stage.strip())
    if new_status in {"done", "pending"} and stage is None:
        # 完成或回退到待开始时，默认清空过程性阶段标签
        new_stage = ""

    new_done = target["done_note"] if done_note is None else ("" if is_empty(done_note) else done_note.strip())
    new_todo = target["todo_note"] if todo_note is None else ("" if is_empty(todo_note) else todo_note.strip())
    if new_status == "done" and todo_note is None:
        # 标记完成且未显式保留待核验附注时，自动清空原待办
        new_todo = ""

    lines = text.splitlines()
    if target["has_stage_col"]:
        cells = [
            f"`{target['id']}`",
            target["title"],
            target["deps_raw"] or "—",
            target["scope"] or "—",
            STATUS_LABELS[new_status],
            new_stage or "—",
            new_done or "—",
            new_todo or "—",
        ]
    else:
        cells = [
            f"`{target['id']}`",
            target["title"],
            target["deps_raw"] or "—",
            target["scope"] or "—",
            STATUS_LABELS[new_status],
            new_done or "—",
            new_todo or "—",
        ]

    lines[target["line_index"]] = format_row(cells)
    updated = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return update_frontmatter_field(updated, "updated_at", now)


# ── 子命令入口 ─────────────────────────────────────────────

def cmd_init(args):
    target = Path(args.target).expanduser().resolve()
    if not target.is_dir():
        print(f"[x] 目录不存在: {target}", file=sys.stderr)
        return 1
    out_path = target / PLAN_REL
    if out_path.exists() and not args.force:
        print(f"[x] 已存在 {PLAN_REL}，为避免覆盖人工台账已停止（如需重建请加 --force）", file=sys.stderr)
        return 1
    content = render_template(target)
    if args.dry_run:
        print(f"[演练] 将写入: {out_path}")
        print(content)
        return 0
    write_text_lf(out_path, content)
    print(f"[✓] 已创建阶段四任务台账骨架: {out_path}")
    print("    下一步：根据设计文档填充批次与任务明细，运行 validate 检查依赖，再请用户选择串行/并行模式。")
    return 0


def cmd_validate(args):
    target = Path(args.target).expanduser().resolve()
    plan_path = target / PLAN_REL
    if not plan_path.is_file():
        print(f"[x] 未找到 {PLAN_REL}（请先运行 init 创建）", file=sys.stderr)
        return 1
    text = read_text(plan_path)
    issues = validate_text(text, strict_mode=args.strict_mode)
    if issues:
        print(f"[✗] 阶段四任务计划校验未通过（{len(issues)} 项问题）：")
        for item in issues:
            print(f"  - {item}")
        return 1
    plan = parse_plan(text)
    tasks = all_tasks(plan)
    mode = plan["meta"].get("execution_mode", "待用户选择")
    print(f"[✓] 阶段四任务计划校验通过：{len(plan['batches'])} 批次，共 {len(tasks)} 项子任务（执行模式：{mode}）")
    if mode == "待用户选择":
        print("[!] 提示：execution_mode 仍为「待用户选择」，正式编码或并行派发前请先由用户确认模式。")
    return 0


def cmd_progress(args):
    target = Path(args.target).expanduser().resolve()
    plan_path = target / PLAN_REL
    if not plan_path.is_file():
        print(f"[x] 未找到 {PLAN_REL}", file=sys.stderr)
        return 1
    text = read_text(plan_path)
    plan = parse_plan(text)
    if not plan["batches"]:
        print(f"[x] {PLAN_REL} 中未解析到任何批次与任务", file=sys.stderr)
        return 1
    if args.batch is not None and not any(b["index"] == args.batch for b in plan["batches"]):
        print(f"[x] 未找到第 {args.batch} 批（当前共 {len(plan['batches'])} 批）", file=sys.stderr)
        return 1

    if args.sync:
        synced = sync_summary_block(text)
        write_text_lf(plan_path, synced)

    output = render_summary_markdown(plan, batch_filter=args.batch)
    if args.detail:
        output += "\n" + render_detail_markdown(plan, batch_filter=args.batch)
    if args.next:
        output += "\n" + render_next_markdown(plan)
    print(output)
    return 0


def cmd_update(args):
    target = Path(args.target).expanduser().resolve()
    plan_path = target / PLAN_REL
    if not plan_path.is_file():
        print(f"[x] 未找到 {PLAN_REL}", file=sys.stderr)
        return 1
    if not args.task and not args.mode and not args.decision:
        print("[x] 请至少指定 --task 或 --mode / --decision", file=sys.stderr)
        return 1

    text = read_text(plan_path)
    try:
        if args.task:
            text = apply_task_update(
                text,
                task_id=args.task,
                status=args.status,
                stage=args.stage,
                done_note=args.done,
                todo_note=args.todo,
            )
        if args.mode:
            if args.mode not in VALID_MODES:
                raise ValueError(f"execution_mode 非法：{args.mode}（可选：{' / '.join(sorted(VALID_MODES))}）")
            text = update_frontmatter_field(text, "execution_mode", args.mode)
        if args.decision:
            text = update_frontmatter_field(text, "mode_decision", args.decision)
        if args.mode or args.decision:
            text = update_frontmatter_field(text, "updated_at", datetime.now().strftime("%Y-%m-%d %H:%M"))
        if args.sync:
            text = sync_summary_block(text)
    except ValueError as exc:
        print(f"[x] {exc}", file=sys.stderr)
        return 1

    write_text_lf(plan_path, text)
    summary_msg = "并已同步顶部汇总表" if args.sync else ""
    if args.task:
        print(f"[✓] 已更新任务 `{args.task}` {summary_msg}".strip())
    else:
        print(f"[✓] 已更新执行模式配置 {summary_msg}".strip())
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="阶段四开发任务规划、DAG 校验与进度查询工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="创建 docs/phase-4-plan.md 骨架")
    p_init.add_argument("target", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_init.add_argument("--force", action="store_true", help="覆盖已存在的台账文件")
    p_init.add_argument("--dry-run", action="store_true", help="演练输出，不写文件")
    p_init.set_defaults(func=cmd_init)

    p_val = sub.add_parser("validate", help="校验台账结构、DAG 无环与同批无依赖冲突")
    p_val.add_argument("target", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_val.add_argument("--strict-mode", action="store_true", help="要求 execution_mode 已由用户确认（非「待用户选择」）")
    p_val.set_defaults(func=cmd_validate)

    p_prog = sub.add_parser("progress", help="输出阶段四 Markdown 进度汇总表")
    p_prog.add_argument("target", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_prog.add_argument("--batch", type=int, default=None, help="仅显示第 N 批（从 1 开始）")
    p_prog.add_argument("--detail", action="store_true", help="附加未完成 / 待核验明细表")
    p_prog.add_argument("--next", action="store_true", help="列出当前依赖已满足、可立即派发的就绪任务")
    p_prog.add_argument("--sync", action="store_true", help="把最新汇总表同步回写到 docs/phase-4-plan.md")
    p_prog.set_defaults(func=cmd_progress)

    p_upd = sub.add_parser("update", help="原子更新单个任务状态或执行模式")
    p_upd.add_argument("target", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_upd.add_argument("--task", default=None, help="目标任务 ID，如 T04-3")
    p_upd.add_argument("--status", default=None, help="任务状态：pending / in_progress / done / blocked 或对应中文")
    p_upd.add_argument("--stage", default=None, help="阶段标签，如 评审完 / 合成通过；填 — 清空")
    p_upd.add_argument("--done", default=None, help="已完成交付与专项记录说明；填 — 清空")
    p_upd.add_argument("--todo", default=None, help="剩余 / 待办或现场待核验说明；填 — 清空")
    p_upd.add_argument("--mode", default=None, help="执行模式：串行开发 / 并行开发 / 混合模式 / 待用户选择")
    p_upd.add_argument("--decision", default=None, help="用户确认执行模式的依据与日期")
    p_upd.add_argument("--sync", action="store_true", help="同步刷新顶部「一、批次进度汇总」区块")
    p_upd.set_defaults(func=cmd_update)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
