#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_project.py 回归测试

运行方式（技能仓库根目录）:
    python -m unittest discover -s scripts/tests -v

用例:
    C1  全新初始化：D1 未通过、A2/H1/V2 以提示项出现
    C2  填写文档/命令/交接记录：A2 与 H1 纳入检查并通过
    C3  已跟踪文件有未提交改动：G3 失败
    C4  英文 AGENTS.md：A1 仍能识别 commit/test/language
    C5  技术方案已填写但命令缺失：A2 失败
    C6  验收开始后：V2 纳入检查并通过
    C7  发布为可选：只出提示项（V3），跳过不改变通过数与退出码
    C8  交接记录缺失：H1 失败；补齐并提交后通过（阶段四门禁）
    C9  声明涉及数据库：缺少表设计文档时 D2 失败；补齐并提交后通过
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check_project.py"
INIT = Path(__file__).resolve().parents[1] / "init_project.py"
HANDOFF = Path(__file__).resolve().parents[1] / "handoff_record.py"


def run_script(script: Path, target: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), str(target), *extra],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def init_project(target: Path) -> None:
    r = run_script(INIT, target, "--name", "检查器测试", "--commit-lang", "简体中文")
    if r.returncode != 0:
        raise AssertionError(r.stdout + r.stderr)


def commit_all(target: Path, message: str = "test: update") -> None:
    subprocess.run(["git", "-C", str(target), "add", "-A"], capture_output=True, check=True)
    subprocess.run(["git", "-C", str(target), "-c", "user.name=T", "-c", "user.email=t@t",
                    "commit", "-m", message], capture_output=True, check=True)


def fill_docs(target: Path, commands: bool = True, database="否") -> None:
    product = target / "docs" / "product-design.md"
    text = product.read_text(encoding="utf-8").replace("| | | 必须 |", "| 记一笔 | 记录收支 | 必须 |")
    product.write_text(text, encoding="utf-8")

    tech = target / "docs" / "tech-design.md"
    text = tech.read_text(encoding="utf-8")
    text = (text.replace("| 语言 | | |", "| 语言 | TypeScript | 生态成熟 |")
                .replace("| 框架 | | |", "| 框架 | React | 团队熟悉 |")
                .replace("- 是否涉及数据库：是 / 否", "- 是否涉及数据库：" + database)
                .replace("| 构建工具 | | |", "| 构建工具 | Vite | 启动快 |"))
    tech.write_text(text, encoding="utf-8")

    if commands:
        agents = target / "AGENTS.md"
        text = agents.read_text(encoding="utf-8")
        text = (text.replace("运行命令：（如 npm start，填写后更新）", "运行命令：npm run dev")
                    .replace("测试命令：（如 npm test，填写后更新）", "测试命令：npm test"))
        agents.write_text(text, encoding="utf-8")


def change(path, old, new):
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"测试模板缺少 {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def approve_designs(target):
    product = target / "docs/product-design.md"
    tech = target / "docs/tech-design.md"
    for doc, stage, state in ((product, "三", "评审通过"), (tech, "四", "已跳过")):
        change(doc, "草稿 / 已确认（二选一）", "已确认")
        change(doc, "- 是否需要评审：", "- 是否需要评审：" + ("是" if stage == "三" else "否"))
        change(doc, "评审状态：待询问", "评审状态：" + state)
        change(doc, "- 评审版本：", "- 评审版本：v0.1")
        change(doc, "- 授权依据：", "- 授权依据：测试用户确认进入阶段" + stage)
        change(doc, f"允许进入阶段{stage}：否", f"允许进入阶段{stage}：是")
    change(tech, "一致性检查：待检查", "一致性检查：通过")
    change(tech, "- 已核对产品版本：", "- 已核对产品版本：v0.1")
    change(tech, "- 检查依据与未决事项：", "- 检查依据与未决事项：已对照产品第 3 节和技术第 2 节，无阻塞")


DB_DOC = """# 数据库设计
> 版本：v0.1
[技术方案](./tech-design.md)
## 2. 表清单
| 表名 | 用途 |
|---|---|
| items | 收支 |
## 3. 表结构
### 3.1 items
| 字段 | 类型 | 允许空 |
|---|---|---|
| id | BIGINT | 否 |
"""


def make_handoff(target: Path) -> None:
    r = subprocess.run(
        [sys.executable, str(HANDOFF), "init", str(target), "--mode", "new-project", "--no-hook"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if r.returncode != 0:
        raise AssertionError(r.stdout + r.stderr)


class TestCheckProject(unittest.TestCase):
    def test_c1_fresh_project(self):
        """C1 全新初始化：D1 未通过，A2/H1/V2 以提示项出现。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            r = run_script(SCRIPT, target)
            self.assertEqual(r.returncode, 1, msg=r.stdout + r.stderr)
            self.assertIn("[✗] D1", r.stdout)
            self.assertIn("[ℹ] A2", r.stdout)
            self.assertIn("[ℹ] H1", r.stdout)
            self.assertIn("[ℹ] V2", r.stdout)
            self.assertIn("刚初始化的项目 D1 未通过属预期", r.stdout)

    def test_c2_filled_docs_enable_a2_and_h1(self):
        """C2 填写文档与命令、建立交接记录：A2 与 H1 纳入检查并通过。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            make_handoff(target)
            commit_all(target)
            r = run_script(SCRIPT, target)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            self.assertIn("[✓] A2", r.stdout)
            self.assertIn("[✓] H1", r.stdout)
            self.assertIn("通过 8/8", r.stdout)

    def test_c3_dirty_tracked_file_fails_g3(self):
        """C3 已跟踪文件有未提交改动：G3 失败。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            with (target / "AGENTS.md").open("a", encoding="utf-8") as f:
                f.write("\n- wip\n")
            r = run_script(SCRIPT, target)
            self.assertEqual(r.returncode, 1, msg=r.stdout + r.stderr)
            self.assertIn("[✗] G3", r.stdout)
            self.assertIn("未提交: AGENTS.md", r.stdout)

    def test_c4_english_agents_rules(self):
        """C4 英文 AGENTS.md：A1 仍能识别 commit/test/language。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            (target / "AGENTS.md").write_text(
                "# AGENTS.md\n\n"
                "1. Commit every change.\n"
                "2. Update tests and ensure they pass.\n"
                "3. Use English for all commit messages.\n\n"
                "- Run command: npm test\n"
                "- Test command: npm test\n",
                encoding="utf-8",
            )
            commit_all(target)
            r = run_script(SCRIPT, target)
            self.assertIn("[✓] A1", r.stdout, msg=r.stdout + r.stderr)

    def test_c5_a2_fails_when_commands_missing(self):
        """C5 技术方案已填写但运行/测试命令缺失：A2 失败。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target, commands=False)
            make_handoff(target)
            commit_all(target)
            r = run_script(SCRIPT, target)
            self.assertEqual(r.returncode, 1, msg=r.stdout + r.stderr)
            self.assertIn("[✗] A2", r.stdout)

    def test_c6_acceptance_conclusion(self):
        """C6 验收开始后：V2 纳入检查并通过。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            checklist = target / "docs" / "acceptance-checklist.md"
            text = checklist.read_text(encoding="utf-8")
            text = text.replace("- [ ] 按文档中的运行命令可正常启动",
                                "- [x] 按文档中的运行命令可正常启动")
            text = text.replace("- 结论：通过 / 有条件通过 / 不通过", "- 结论：通过")
            text = text.replace("- 验收人 / 日期：", "- 验收人 / 日期：测试者 / 2026-10-20")
            checklist.write_text(text, encoding="utf-8")
            commit_all(target)
            r = run_script(SCRIPT, target)
            self.assertIn("[✓] V2", r.stdout, msg=r.stdout + r.stderr)

    def test_c7_release_is_optional_hint_only(self):
        """C7 发布为可选：只出提示项，跳过不改变通过数与退出码。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            make_handoff(target)
            checklist = target / "docs" / "acceptance-checklist.md"
            text = checklist.read_text(encoding="utf-8")
            text = text.replace("- [ ] 按文档中的运行命令可正常启动",
                                "- [x] 按文档中的运行命令可正常启动")
            text = text.replace("- 结论：通过 / 有条件通过 / 不通过", "- 结论：通过")
            text = text.replace("- 验收人 / 日期：", "- 验收人 / 日期：测试者 / 2026-10-20")
            text = text.replace("- 是否发布：立即发布 / 仅本地留痕（打 tag 不推送）/ 跳过",
                                "- 是否发布：跳过")
            checklist.write_text(text, encoding="utf-8")
            commit_all(target)

            skipped = run_script(SCRIPT, target)
            self.assertEqual(skipped.returncode, 0, msg=skipped.stdout + skipped.stderr)
            self.assertIn("[ℹ] V3", skipped.stdout)
            self.assertIn("跳过不影响闭环", skipped.stdout)
            self.assertIn("通过 9/9", skipped.stdout)  # 发布不参与通过率分母（8 项 + V2）

            # 记录发布产物后，仍为提示项，不新增检查项
            (target / "docs" / "release-record.md").write_text("# 发布记录\n", encoding="utf-8")
            make_handoff(target)
            commit_all(target)
            published = run_script(SCRIPT, target)
            self.assertEqual(published.returncode, 0, msg=published.stdout + published.stderr)
            self.assertIn("已归档", published.stdout)
            self.assertIn("通过 9/9", published.stdout)

    def test_c8_handoff_record_required_in_stage4(self):
        """C8 交接记录缺失：H1 失败；补齐并提交后通过。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            approve_designs(target)
            commit_all(target)
            missing = run_script(SCRIPT, target)
            self.assertEqual(missing.returncode, 1, msg=missing.stdout + missing.stderr)
            self.assertIn("[✗] H1", missing.stdout)
            self.assertIn("尚未创建", missing.stdout)

            make_handoff(target)
            commit_all(target)
            ready = run_script(SCRIPT, target)
            self.assertEqual(ready.returncode, 0, msg=ready.stdout + ready.stderr)
            self.assertIn("[✓] H1", ready.stdout)

    def test_c9_database_design_required_when_declared(self):
        """C9 声明涉及数据库：缺少表设计文档时 D2 失败；补齐并提交后通过。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target, database="是")
            make_handoff(target)
            commit_all(target)

            missing = run_script(SCRIPT, target)
            self.assertEqual(missing.returncode, 1, msg=missing.stdout + missing.stderr)
            self.assertIn("[✗] D2", missing.stdout)
            self.assertIn("缺少 docs/database-design.md", missing.stdout)

            (target / "docs" / "database-design.md").write_text(DB_DOC, encoding="utf-8")
            make_handoff(target)
            commit_all(target)

            ready = run_script(SCRIPT, target)
            self.assertEqual(ready.returncode, 0, msg=ready.stdout + ready.stderr)
            self.assertIn("[✓] D2", ready.stdout)
            self.assertIn("通过 9/9", ready.stdout)


    def test_empty_fields_must_not_capture_next_line(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            agents = target / "AGENTS.md"
            change(agents, "运行命令：npm run dev", "运行命令：  ")
            change(agents, "测试命令：npm test", "测试命令：")
            checklist = target / "docs/acceptance-checklist.md"
            change(checklist, "- [ ]", "- [x]")
            change(checklist, "- 结论：通过 / 有条件通过 / 不通过", "- 结论：通过")
            commit_all(target)
            r = run_script(SCRIPT, target)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("[✗] A2", r.stdout)
            self.assertIn("运行命令、测试命令", r.stdout)
            self.assertIn("[✗] V2", r.stdout)
            self.assertNotIn("[ℹ] V3", r.stdout)
            for signature in ("仅姓名", "/ 2026-12-01", "审核人 / 2026-02-30"):
                with self.subTest(signature=signature):
                    raw = checklist.read_text(encoding="utf-8")
                    change(checklist, "验收人 / 日期：", "验收人 / 日期：" + signature)
                    self.assertIn("[✗] V2", run_script(SCRIPT, target).stdout)
                    checklist.write_text(raw, encoding="utf-8")

    def test_documents_filled_do_not_authorize_implementation(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            approve_designs(target)
            tech = target / "docs/tech-design.md"
            change(tech, "评审状态：已跳过", "评审状态：评审通过")
            change(tech, "是否需要评审：否", "是否需要评审：是")
            change(tech, "允许进入阶段四：是", "允许进入阶段四：否")
            commit_all(target)
            normal = run_script(SCRIPT, target)
            self.assertEqual(normal.returncode, 0, normal.stdout + normal.stderr)
            self.assertIn("[ℹ] H1", normal.stdout)
            self.assertIn("[ℹ] R3", normal.stdout)
            waiting = run_script(SCRIPT, target, "--before-implementation")
            self.assertEqual(waiting.returncode, 1)
            self.assertIn("未放行阶段四", waiting.stdout)
            self.assertNotIn("[✗] H1", waiting.stdout)
            change(tech, "允许进入阶段四：否", "允许进入阶段四：是")
            ready = run_script(SCRIPT, target, "--before-implementation")
            self.assertEqual(ready.returncode, 0, ready.stdout + ready.stderr)
            self.assertFalse((target / "docs/handoff-record.md").exists())

    def test_preflight_requires_current_reviews_permission_and_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target)
            approve_designs(target)
            prod = target / "docs/product-design.md"
            tech = target / "docs/tech-design.md"
            ready = run_script(SCRIPT, target, "--before-implementation")
            self.assertEqual(ready.returncode, 0, ready.stdout + ready.stderr)
            self.assertIn("[✓] R3  技术设计：已跳过", ready.stdout)
            for doc, old, new, error in (
                    (prod, "- 评审状态：评审通过", "- 评审状态：需修订", "评审尚未结束"),
                    (prod, "允许进入阶段三：是", "允许进入阶段三：否", "未放行阶段三"),
                    (prod, "> 版本：v0.1", "> 版本：v0.2", "评审版本缺失或与文档版本不一致"),
                    (tech, "- 评审状态：已跳过", "- 评审状态：待复审", "评审尚未结束"),
                    (tech, "是否需要评审：否", "是否需要评审：是", "评审选择与状态冲突"),
                    (tech, "已核对产品版本：v0.1", "已核对产品版本：v0.0", "对照当前产品版本"),
                    (tech, "- 授权依据：测试用户确认进入阶段四", "- 授权依据：", "缺少授权依据"),
                    (tech, "一致性检查：通过", "一致性检查：有阻塞", "一致性检查未通过"),
                    (tech, "已对照产品第 3 节和技术第 2 节，无阻塞", "", "缺少依据"),
                    (tech, "是否涉及数据库：否", "是否涉及数据库：是 / 否", "[✗] D2")):
                with self.subTest(change=new):
                    raw = doc.read_text(encoding="utf-8")
                    change(doc, old, new)
                    result = run_script(SCRIPT, target, "--before-implementation")
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn(error, result.stdout)
                    doc.write_text(raw, encoding="utf-8")

    def test_full_workflow_review_revision_implementation_acceptance(self):
        """临时仓库串联设计提交、复审、开工、真实钩子与验收签署。"""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "workflow"
            init_project(target)
            fill_docs(target, database="是")
            product = target / "docs/product-design.md"
            tech = target / "docs/tech-design.md"
            (target / "docs/database-design.md").write_text(DB_DOC, encoding="utf-8")
            commit_all(target, "docs: 草案")
            self.assertFalse((target / ".git/hooks/pre-commit").exists())
            self.assertIn("[ℹ] H1", run_script(SCRIPT, target).stdout)
            approve_designs(target)
            change(tech, "- 评审范围：", "- 评审范围：技术及 database-design.md v0.1")
            # 产品已复审，技术方案仍引用旧版产品，下一会话不能沿用旧检查。
            change(product, "> 版本：v0.1", "> 版本：v0.2")
            change(product, "评审版本：v0.1", "评审版本：v0.2")
            self.assertIn("[✗] R3", run_script(SCRIPT, target, "--before-implementation").stdout)
            change(tech, "已核对产品版本：v0.1", "已核对产品版本：v0.2")
            ready = run_script(SCRIPT, target, "--before-implementation")
            self.assertEqual(ready.returncode, 0, ready.stdout + ready.stderr)
            self.assertFalse((target / "docs/handoff-record.md").exists())
            commit_all(target, "docs: 评审并放行")
            init = run_script(HANDOFF, "init", str(target), "--mode", "new-project")
            self.assertEqual(init.returncode, 0, init.stdout + init.stderr)
            commit_all(target, "docs: 建立交接")
            (target / "app.py").write_text("print('ok')\n", encoding="utf-8")
            record = target / "docs/handoff-record.md"
            change(record, "- [ ] 记一笔", "- [x] 记一笔")
            update = run_script(HANDOFF, "update", str(target), "--mode", "new-session")
            self.assertEqual(update.returncode, 0, update.stdout + update.stderr)
            self.assertNotIn("完成「记一笔」", record.read_text(encoding="utf-8"))
            commit_all(target, "feat: 录入")
            accepted = subprocess.check_output(["git", "-C", str(target), "rev-parse", "HEAD"],
                                               encoding="utf-8").strip()
            checklist = target / "docs/acceptance-checklist.md"
            change(checklist, "- 结论：通过 / 有条件通过 / 不通过", "- 结论：通过")
            change(checklist, "- 验收 commit：", "- 验收 commit：" + accepted)
            change(checklist, "- 验收人 / 日期：", "- 验收人 / 日期：测试者 / 2026-12-14")
            change(checklist, "立即发布 / 仅本地留痕（打 tag 不推送）/ 跳过", "跳过")
            text = checklist.read_text(encoding="utf-8").replace("- [ ]", "- [x]")
            checklist.write_text(text, encoding="utf-8")
            subprocess.run(["git", "-C", str(target), "add", "docs/acceptance-checklist.md"], check=True)
            stamp = run_script(HANDOFF, "check", str(target), "--stamp")
            self.assertEqual(stamp.returncode, 0, stamp.stdout + stamp.stderr)
            commit_all(target, "docs: 签署测试清单")
            final = run_script(SCRIPT, target)
            self.assertEqual(final.returncode, 0, final.stdout + final.stderr)
            for code in ("R2", "R3", "H1", "D2", "V2"):
                self.assertIn("[✓] " + code, final.stdout)
            self.assertIn("「跳过」", final.stdout)
            self.assertFalse((target / "docs/release-record.md").exists())

    def test_database_links_schema_and_review_version(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "app"
            init_project(target)
            fill_docs(target, database="是")
            approve_designs(target)
            tech = target / "docs/tech-design.md"
            db = target / "docs/database-design.md"
            db.write_text(DB_DOC, encoding="utf-8")
            self.assertIn("技术评审范围缺少数据库文档", run_script(SCRIPT, target, "--before-implementation").stdout)
            change(tech, "- 评审范围：", "- 评审范围：技术及 database-design.md v0.1")
            ready = run_script(SCRIPT, target, "--before-implementation")
            self.assertEqual(ready.returncode, 0, ready.stdout + ready.stderr)
            for doc, old, new, error in (
                    (tech, "](database-design.md)", "](broken.md)", "有效链接"),
                    (db, DB_DOC, "", "设计文档为空"),
                    (db, DB_DOC, "# 标题\n", "表清单缺少有效表名"),
                    (db, "](./tech-design.md)", "](other/tech-design.md)", "未反向链接"),
                    (db, "BIGINT", "", "字段类型"),
                    (db, "BIGINT", "待填写", "字段类型"),
                    (db, "| 字段 | 类型 |", "| 字段 | 备注 |", "字段类型"),
                    (db, "| items | 收支 |", "| items | 收支 |\n| users | 用户 |", "users 缺少"),
                    (db, "v0.1", "v0.10", "技术评审范围缺少数据库文档")):
                with self.subTest(error=error):
                    raw = doc.read_text(encoding="utf-8")
                    change(doc, old, new)
                    result = run_script(SCRIPT, target, "--before-implementation")
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn(error, result.stdout)
                    doc.write_text(raw, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
