"""分阶段评审的模板契约。用真实资产验证字段能被开工前检查器读取。"""
import importlib.util
import shlex
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("review_checker", ROOT / "scripts/check_project.py")
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def template(name):
    text = (ROOT / "assets" / name).read_text(encoding="utf-8")
    return text.replace("{{PROJECT_NAME}}", "本地记账").replace("{{DATE}}", "2026-12-01")


class TestReviewFlow(unittest.TestCase):
    def test_independent_review_records_start_closed(self):
        for filename, section, stage in (("product-design-template.md", 8, "三"),
                                         ("tech-design-template.md", 7, "四")):
            with self.subTest(filename=filename):
                text = template(filename)
                body = checker.section(text, f"{section}.")
                self.assertTrue(body)
                self.assertEqual(checker.field(body, "评审状态"), "待询问")
                self.assertEqual(checker.field(body, "允许进入阶段" + stage), "否")
                for label in ("是否需要评审", "评审范围", "评审版本", "评审结论",
                              "评审人 / 日期", "修改意见", "授权依据"):
                    # 一个当前值，旧版本和旧决定写入历史表，避免与当前记录混淆。
                    self.assertEqual(body.splitlines().count(f"- {label}："), 1, label)
                self.assertTrue(checker.review_issues(text, stage))
                if stage == "四":
                    self.assertEqual(checker.field(body, "一致性检查"), "待检查")
                    self.assertIn("- 检查依据与未决事项：", body)

    def test_history_does_not_authorize_new_revision(self):
        product = template("product-design-template.md")
        body = product.replace("> 版本：v0.1", "> 版本：v0.2")
        body = body.replace("评审状态：待询问", "评审状态：待复审")
        body += "| 2026-12-01 v0.1 | 记录 | 范围变更 | 评审通过，允许进入阶段三：是 |\n"
        self.assertEqual(checker.field(body, "允许进入阶段三"), "否")
        self.assertTrue(checker.review_issues(body, "三"))
        self.assertIn("待复审", checker.section(body, "产品设计文档评审"))

    def test_database_template_links_and_schema_are_checkable(self):
        tech = template("tech-design-template.md").replace("是否涉及数据库：是 / 否", "是否涉及数据库：是")
        db = template("database-design-template.md")
        self.assertEqual(checker.db_declaration(tech), "yes")
        self.assertTrue(checker.has_doc_link(db, "tech-design.md"))
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            path = target / "docs/database-design.md"
            path.parent.mkdir()
            path.write_text(db, encoding="utf-8")
            self.assertTrue(checker.database_issues(target, tech, db))
            db = (db.replace("| | | | |", "| entries | 收支记录 | 100 | 首版 |")
                    .replace("（表名）", "entries")
                    .replace("| id | |", "| id | BIGINT |")
                    .replace("| created_at | |", "| created_at | TIMESTAMP |"))
            path.write_text(db, encoding="utf-8")
            self.assertEqual(checker.database_issues(target, tech, db), [])

    def test_release_uses_recorded_acceptance_commit(self):
        checklist = template("acceptance-checklist.md")
        self.assertEqual(checklist.splitlines().count("- 验收 commit："), 1)
        flow = (ROOT / "references/release-subflow.md").read_text(encoding="utf-8")
        # 归档签署清单后 HEAD 可能已前移。示例必须明确指定验收哈希和单个标签。
        commands = [shlex.split(line) for line in flow.splitlines() if line.startswith("git ")]
        tags = [cmd for cmd in commands if cmd[:2] == ["git", "tag"] and "-a" in cmd]
        pushes = [cmd for cmd in commands if cmd[:2] == ["git", "push"]]
        self.assertEqual(len(tags), 1)
        self.assertIn("$accepted", tags[0])
        self.assertIn(["git", "rev-parse", "${tag}^{commit}"], commands)
        self.assertEqual(pushes, [["git", "push", "--no-follow-tags", "$remote",
                                   "refs/tags/$tag:refs/tags/$tag"]])


if __name__ == "__main__":
    unittest.main()
