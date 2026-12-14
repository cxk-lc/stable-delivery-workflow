"""真实本地 Git 仓库中的提交门禁、校验留痕和工作树隔离。"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "handoff_record.py"
SPEC = importlib.util.spec_from_file_location("handoff_for_gate", SCRIPT)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
RECORD = gate.RECORD_REL.as_posix()


class TestGitGate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "main project"
        self.repo.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        for key in ("HANDOFF_PYTHON", "GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
            self.env.pop(key, None)
        self.git("init")
        self.git("config", "user.name", "T")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.run_gate("init")
        self.hook = self.repo / ".git" / "hooks" / "pre-commit"
        self.record = self.repo / RECORD
        self.original = self.record.read_bytes()

    def run_cmd(self, command, *args, cwd=None, ok=True):
        p = subprocess.run([command, *args], cwd=cwd or self.repo, env=self.env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60)
        self.assertEqual(p.returncode == 0, ok, msg=f"{p.args}\n{p.stdout}{p.stderr}")
        return p.stdout + p.stderr

    def git(self, *args, **kwargs):
        return self.run_cmd("git", *args, **kwargs)

    def run_gate(self, *args, **kwargs):
        return self.run_cmd(sys.executable, str(SCRIPT), *args, ".", **kwargs)

    def baseline(self):
        self.git("add", RECORD)
        self.git("commit", "-m", "baseline")
        return self.git("rev-parse", "HEAD").strip()

    def test_staged_content_is_authoritative_even_for_initial_commit(self):
        """首次提交不能跳过索引校验。反向情形也只看索引，不读尚未暂存的更改。"""
        self.run_gate("check", "--staged", ok=False)
        self.record.write_bytes(b"# broken")
        self.git("add", RECORD)
        self.record.write_bytes(self.original)
        self.assertIn("暂存区", self.git("commit", "-m", "bad first record", ok=False))

        self.git("add", RECORD)
        self.record.write_bytes(b"# unstaged changes")
        self.run_gate("check", ok=False)
        self.git("commit", "-m", "valid staged record")
        self.assertIn("record: handoff", self.git("show", "HEAD:" + RECORD))

    def test_stamp_does_not_override_broken_deleted_or_renamed_record(self):
        self.baseline()
        self.run_gate("check", "--stamp")
        self.record.write_bytes(b"# broken")
        self.git("add", RECORD)
        self.record.write_bytes(self.original)
        self.run_gate("check", "--stamp", ok=False)
        self.assertIn("暂存区", self.git("commit", "-m", "bad record", ok=False))
        self.git("add", RECORD)
        self.git("rm", "--cached", RECORD)
        self.assertTrue(self.record.is_file())
        self.run_gate("check", "--stamp", ok=False)
        self.assertIn("暂存区", self.git("commit", "-m", "delete record", ok=False))
        (self.record.parent / "moved.md").write_bytes(self.original)
        self.git("add", "docs/moved.md")
        self.run_gate("check", "--staged", ok=False)
        self.git("commit", "-m", "rename record", ok=False)

    def test_unreadable_index_and_invalid_encoding_fail_closed(self):
        self.baseline()
        self.record.write_bytes(self.original + b"\xff")
        self.git("add", RECORD)
        self.record.write_bytes(self.original)
        self.assertIn("UTF-8", self.run_gate("check", "--staged", ok=False))
        damaged = self.root / "damaged-index"
        damaged.write_bytes(b"bad index")
        self.env["GIT_INDEX_FILE"] = str(damaged)
        self.assertIn("提交门禁", self.run_gate("check", "--staged", ok=False))
        self.run_gate("check", "--stamp", ok=False)
        with self.assertRaises(RuntimeError):
            gate.unverified_commit_count(self.repo, "no-such-revision")

    def test_force_rebuild_never_replaces_custom_hook(self):
        custom = b"#!/bin/sh\n# private project hook\nexit 1\n"
        self.hook.write_bytes(custom)
        for cmd in ("init", "update"):
            self.assertIn("未覆盖", self.run_gate(cmd, "--force"))
            self.assertEqual(self.hook.read_bytes(), custom)
            self.assertFalse(list(self.hook.parent.glob("pre-commit.bak.*")))
        self.run_gate("install-hook", "--force")
        backup, = self.hook.parent.glob("pre-commit.bak.*")
        self.assertEqual(backup.read_bytes(), custom)
        self.assertIn(gate.HOOK_MARKER, self.hook.read_text(encoding="utf-8"))

    def test_marker_alone_does_not_authorize_overwriting_a_merged_hook(self):
        legacy = gate.legacy_hook_content(self.repo.resolve()).encode("utf-8")
        self.hook.write_bytes(legacy)
        self.run_gate("update")
        current = self.hook.read_bytes()
        self.assertIn(b"git rev-parse --show-toplevel", current)
        self.assertFalse(list(self.hook.parent.glob("pre-commit.bak.*")))
        for content in (current, legacy):
            marker = gate.HOOK_MARKER.encode() + b"\n"
            merged = content.replace(marker, marker + b"# company-specific check\nexit 1\n", 1)
            self.hook.write_bytes(merged)
            self.assertIn("未覆盖", self.run_gate("init", "--force"))
            self.assertEqual(self.hook.read_bytes(), merged)
            self.run_gate("install-hook", ok=False)
            self.run_gate("install-hook", "--force")
            backups = [p.read_bytes() for p in self.hook.parent.glob("pre-commit.bak.*")]
            self.assertIn(merged, backups)
            self.assertEqual(self.hook.read_bytes(), current)

    def test_external_hooks_and_non_repository_are_untouched(self):
        shared = self.root / "shared-hooks"
        self.git("config", "core.hooksPath", shared.as_posix())
        self.assertIn("手动接入", self.run_gate("update", "--force"))
        self.run_gate("install-hook", "--force", ok=False)
        self.assertFalse(shared.exists())
        plain = self.root / "plain"
        (plain / "docs").mkdir(parents=True)
        (plain / RECORD).write_bytes(self.original)
        self.run_gate("install-hook", cwd=plain, ok=False)
        self.assertFalse((plain / ".git").exists())

    def test_shared_hook_uses_current_worktree_and_its_private_signature(self):
        self.baseline()
        linked = self.root / "linked 项目"
        self.git("worktree", "add", "-b", "linked", str(linked))
        self.run_gate("check", "--stamp")
        (linked / "code").write_text("1", encoding="utf-8")
        self.git("add", "code", cwd=linked)
        self.assertIn("交接记录未更新", self.git("commit", "-m", "wrong token", cwd=linked, ok=False))

        self.record.write_bytes(b"# broken only in primary worktree")
        self.run_gate("check", "--stamp", cwd=linked)
        self.git("commit", "-m", "valid linked", cwd=linked)
        self.record.write_bytes(self.original)
        (linked / RECORD).write_bytes(b"# broken only in linked worktree")
        self.git("add", RECORD, cwd=linked)
        self.assertIn("暂存区", self.git("commit", "-m", "broken linked", cwd=linked, ok=False))
        self.assertFalse((self.repo / ".git" / "handoff-verified-trees").exists())
        self.assertTrue((gate.git_dir(linked) / "handoff-verified-trees").is_file())

    def test_h1_needs_evidence_for_each_commit_and_exact_tree(self):
        checker = str(SCRIPT.with_name("check_project.py"))
        docs = {
            "AGENTS.md": "Commit language: English\n- Run command: python main.py\n- Test command: python -m unittest\n",
            "docs/product-design.md": "## 功能清单\n| 功能 | 说明 | 优先级 |\n|---|---|---|\n| 录入 | 保存 | 必须 |\n",
            "docs/tech-design.md": "## 技术栈\n| 层面 | 选型 | 理由 |\n|---|---|---|\n| 语言 | Python | 标准库 |\n- 是否涉及数据库：否\n",
            "docs/acceptance-checklist.md": "# 验收清单\n- [ ] 验证录入结果\n",
        }
        for name, content in docs.items():
            (self.repo / name).write_text(content, encoding="utf-8")
        self.git("add", *docs)
        base = self.baseline()
        for i in range(2):
            # 盖章可以先于 git add，实际树由钩子核对。
            self.run_gate("check", "--stamp")
            (self.repo / "code").write_text(str(i), encoding="utf-8")
            self.git("add", "code")
            self.git("commit", "-m", "format")
        self.assertEqual(gate.unverified_commit_count(self.repo, base), 0)
        self.assertNotIn("缺少校验证据", self.run_gate("check"))
        self.assertIn("[✓] H1", self.run_cmd(sys.executable, checker, "."))

        self.run_gate("check", "--stamp")
        (self.repo / "code").write_text("staged", encoding="utf-8")
        self.git("add", "code")
        self.run_gate("check", "--staged")
        (self.repo / "code").write_text("unverified", encoding="utf-8")
        self.git("add", "code")
        self.git("commit", "--no-verify", "-m", "different tree")
        self.assertEqual(gate.unverified_commit_count(self.repo, base), 1)
        self.assertIn("[✗] H1", self.run_cmd(sys.executable, checker, ".", ok=False))
        self.run_gate("check", "--stamp")
        self.assertEqual(gate.unverified_commit_count(self.repo, base), 1)
        self.git("commit", "--allow-empty", "-m", "verified later")
        self.assertEqual(gate.unverified_commit_count(self.repo, base), 1)
        self.assertIn("1 个提交缺少校验证据", self.run_gate("check"))
        self.run_gate("update", "--mode", "new-session")
        self.git("add", RECORD)
        self.git("commit", "-m", "refresh")
        self.assertIn("[✓] H1", self.run_cmd(sys.executable, checker, "."))

    def test_hook_prefers_override_then_installer_python(self):
        hook = self.hook.read_text(encoding="utf-8")
        recorded = gate.sh_quote(Path(sys.executable).as_posix())
        self.assertLess(hook.index("HANDOFF_PYTHON"), hook.index(recorded))
        self.assertLess(hook.index(recorded), hook.index("python3 python"))
        self.env["HANDOFF_PYTHON"] = str(self.root / "not-installed")
        self.baseline()


if __name__ == "__main__":
    unittest.main()
