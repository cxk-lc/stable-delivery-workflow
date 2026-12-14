#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_release_zip.py 回归测试

运行方式（技能仓库根目录）:
    python -m unittest discover -s scripts/tests -v

用例:
    B1–B7  发行清单、Git 跟踪状态、链接保护、构建失败时保留原文件
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "build_release_zip.py"
IGNORE = shutil.ignore_patterns(".git", ".github", "__pycache__", "*.pyc", ".pytest_cache")


def build_zip(root, output):
    return subprocess.run(
        [sys.executable, str(root / "scripts" / "build_release_zip.py"), "--output", str(output)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def make_skill(td):
    root = Path(td) / "skill"
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "assets").mkdir()
    shutil.copy(SCRIPT, root / "scripts")
    (root / "SKILL.md").write_text("---\nname: sample\n---\n", encoding="utf-8")
    return root, Path(td) / "published.zip"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, check=True, timeout=30).stdout.strip()


class TestBuildReleaseZip(unittest.TestCase):
    def test_b1_excludes_gitignore(self):
        """B1 发布包：不含 .gitignore，顶层目录为包名。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "skill"
            shutil.copytree(ROOT, root, ignore=IGNORE)
            output = Path(td) / "stable-delivery-workflow.zip"

            r = build_zip(root, output)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            self.assertTrue(output.is_file())
            self.assertIn("SHA256:", r.stdout)

            with zipfile.ZipFile(output) as z:
                names = z.namelist()

            self.assertTrue(names)
            self.assertTrue(all(n.startswith("stable-delivery-workflow/") for n in names))
            self.assertIn("stable-delivery-workflow/SKILL.md", names)
            self.assertIn("stable-delivery-workflow/scripts/handoff_record.py", names)
            self.assertIn("stable-delivery-workflow/assets/database-design-template.md", names)
            self.assertIn("stable-delivery-workflow/references/methodology.md", names)
            self.assertFalse(any(n.endswith("/.gitignore") for n in names),
                             msg="发布包不应包含 .gitignore")
            self.assertFalse(any(n.startswith("stable-delivery-workflow/.git/") for n in names))
            self.assertFalse(any(n.startswith("stable-delivery-workflow/.github/") for n in names))

    def test_b2_export_only_known_paths_without_git(self):
        """B2 无 Git 副本也仅按清单导出，避免夹带私有文件或历史附件。"""
        with tempfile.TemporaryDirectory() as td:
            root, output = make_skill(td)
            for rel in (".env", ".env.local", "key.pem", "draft.md", "skill.zip",
                        "scripts/debug.py", "scripts/tests/test_local.py", "assets/local.md"):
                (root / rel).write_text("private fixture", encoding="utf-8")
            r = build_zip(root, output)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            with zipfile.ZipFile(output) as z:
                self.assertEqual(sorted(z.namelist()), ["sample/SKILL.md", "sample/scripts/build_release_zip.py"])

    def test_b3_git_intersection_and_index_link(self):
        """B3 忽略清单外受控文件、清单内未跟踪文件、被忽略文件和索引中登记的链接。"""
        with tempfile.TemporaryDirectory() as td:
            root, output = make_skill(td)
            git(root, "init")
            (root / ".gitignore").write_text("CHANGELOG.md\n", encoding="utf-8")
            for rel in (".env", "LICENSE", "assets/local.md", "scripts/tests/test_review_flow.py"):
                (root / rel).write_text("fixture", encoding="utf-8")
            git(root, "add", "-A")
            for rel in ("README.md", "CHANGELOG.md", "assets/AGENTS.template.md"):
                (root / rel).write_text("private fixture", encoding="utf-8")
            blob = git(root, "hash-object", "-w", "README.md")
            git(root, "update-index", "--add", "--cacheinfo", "120000", blob, "README.md")
            r = build_zip(root, output)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            with zipfile.ZipFile(output) as z:
                self.assertEqual(sorted(z.namelist()), [
                    "sample/LICENSE", "sample/SKILL.md", "sample/scripts/build_release_zip.py",
                    "sample/scripts/tests/test_review_flow.py",
                ])

    def test_b4_linked_paths(self):
        """B4 对未带 Git 的副本，文件链接和链接目录都不能将外部内容带进包中。"""
        with tempfile.TemporaryDirectory() as td:
            root, output = make_skill(td)
            source = Path(td) / "outside"
            source.mkdir()
            secret = source / "methodology.md"
            secret.write_text("private fixture", encoding="utf-8")
            if sys.platform == "win32":
                # Windows 非管理员环境通常不能创建符号链接。目录联接也必须排除。
                import _winapi
                _winapi.CreateJunction(str(source), str(root / "references"))
            else:
                (root / "README.md").symlink_to(secret)
                (root / "references").symlink_to(source, target_is_directory=True)
            r = build_zip(root, output)
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            with zipfile.ZipFile(output) as z:
                self.assertNotIn("sample/README.md", z.namelist())
                self.assertNotIn("sample/references/methodology.md", z.namelist())

    def test_b5_failure_preserves_output(self):
        """B5 仓库索引损坏不得改走无 Git 路径，也不得覆盖旧附件。"""
        with tempfile.TemporaryDirectory() as td:
            root, output = make_skill(td)
            git(root, "init")
            (root / ".git" / "index").write_bytes(b"invalid index")
            output.write_bytes(b"previous artifact")
            r = build_zip(root, output)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Git", r.stdout)
            self.assertEqual(output.read_bytes(), b"previous artifact")

    def test_b6_protect_source_file(self):
        """B6 意外将输出路径指定为源文件时不得覆盖。"""
        with tempfile.TemporaryDirectory() as td:
            root, _ = make_skill(td)
            source = root / "SKILL.md"
            before = source.read_bytes()
            r = build_zip(root, source)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(source.read_bytes(), before)

    def test_b7_crc_failure_preserves_output(self):
        """B7 完成压缩后若 CRC 检查失败，保留旧附件。"""
        with tempfile.TemporaryDirectory() as td:
            root, output = make_skill(td)
            spec = importlib.util.spec_from_file_location("release", root / "scripts" / SCRIPT.name)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            output.write_bytes(b"previous artifact")
            with mock.patch.object(zipfile.ZipFile, "testzip", return_value="sample/SKILL.md"):
                with self.assertRaisesRegex(ValueError, "CRC"):
                    module.build(output)
            self.assertEqual(output.read_bytes(), b"previous artifact")


if __name__ == "__main__":
    unittest.main()
