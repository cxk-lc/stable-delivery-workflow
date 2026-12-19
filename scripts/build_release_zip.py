#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建发布用技能包 zip（维护者用）。

固定规则:
    - 顶层目录 = SKILL.md frontmatter 的 name（如 stable-delivery-workflow/）
    - 仅打包发行清单中的普通文件。仓库内还必须已被 Git 跟踪，链接及本地文件不会被自动收录
    - 核对 ZIP 文件清单与 CRC，验证成功后替换输出
    - 默认输出 <包名>.zip（通用名，如 stable-delivery-workflow.zip）

用法:
    python scripts/build_release_zip.py [--output PATH]
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
# 只允许明确列出的文件，防止丢进 assets/、references/ 或 scripts/ 的本地草稿随包发布。
RELEASE_FILES = frozenset({
    "CHANGELOG.md", "LICENSE", "README.md", "SKILL.md",
    "assets/AGENTS.template.md", "assets/acceptance-checklist.md",
    "assets/database-design-template.md", "assets/handoff-record-template.md",
    "assets/issue-report-template.md", "assets/phase-4-plan-template.md",
    "assets/product-design-template.md",
    "assets/release-record-template.md", "assets/self-test-report-template.md",
    "assets/tech-design-template.md",
    "references/handoff-record.md", "references/methodology.md",
    "references/phase-plan.md",
    "references/prompt-templates.md", "references/release-subflow.md",
    "references/risk-playbook.md", "references/tooling-matrix.md",
    "scripts/build_release_zip.py", "scripts/check_project.py",
    "scripts/handoff_record.py", "scripts/init_project.py",
    "scripts/lint_references.py", "scripts/phase_plan.py",
    "scripts/tests/test_build_release_zip.py", "scripts/tests/test_check_project.py",
    "scripts/tests/test_git_gate.py", "scripts/tests/test_handoff_record.py",
    "scripts/tests/test_init_project.py", "scripts/tests/test_lint_references.py",
    "scripts/tests/test_phase_plan.py", "scripts/tests/test_review_flow.py",
})


def release_paths():
    """仓库使用清单与索引普通文件的交集。无 Git 元数据的副本仍遵守同一清单。"""
    candidates = RELEASE_FILES
    if any((p / ".git").exists() for p in (ROOT, *ROOT.parents)):
        result = subprocess.run(
            ["git", "ls-files", "--stage", "-z", "--", *sorted(RELEASE_FILES)], cwd=ROOT,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if result.returncode:
            raise ValueError("无法核对 Git 索引：" + result.stderr.strip())
        tracked = set()
        for entry in result.stdout.split("\0"):
            if not entry:
                continue
            meta, path = entry.split("\t", 1)
            mode, _, stage = meta.split()
            if stage != "0":
                raise ValueError(f"发行文件有未解决的 Git 冲突：{path}")
            if mode in ("100644", "100755"):
                tracked.add(path)
        candidates = RELEASE_FILES.intersection(tracked)
    paths = []
    for rel in sorted(candidates):
        source = ROOT / rel
        # resolve 也能识别中间目录的符号链接和 Windows junction。
        if source.is_file() and not source.is_symlink() and source.resolve() == source:
            paths.append(rel)
    if "SKILL.md" not in paths:
        raise ValueError("缺少可发布的 SKILL.md，请检查 Git 跟踪状态与链接。")
    return paths


def package_name() -> str:
    """读取 SKILL.md 的 name 作为包名；失败时回退目录名。"""
    path = ROOT / "SKILL.md"
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("不能从链接读取 SKILL.md")
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^name:[ \t]*([a-z0-9-]+)[ \t]*$", text, re.M)
    return m.group(1) if m else ROOT.name


def build(output: Path) -> tuple:
    """生成 zip；返回 (包名, 文件数, SHA256)。"""
    paths = release_paths()
    name = package_name()
    if output.is_symlink() or output.resolve() in {ROOT / rel for rel in RELEASE_FILES}:
        raise ValueError("输出路径不能是链接或发行源文件")
    expected = [f"{name}/{rel}" for rel in paths]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as td:
        temp = Path(td) / "release.zip"
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
            for rel, arcname in zip(paths, expected):
                z.write(ROOT / rel, arcname)
        with zipfile.ZipFile(temp) as z:
            if z.namelist() != expected or z.testzip() is not None:
                raise ValueError("ZIP 清单或 CRC 校验失败")
        digest = hashlib.sha256(temp.read_bytes()).hexdigest()
        os.replace(temp, output)
    return name, len(paths), digest


def main() -> int:
    parser = argparse.ArgumentParser(description="按发行清单构建并验证技能包 zip")
    parser.add_argument("--output", default=None, help="输出 zip 路径（默认：仓库上级目录/<包名>.zip）")
    args = parser.parse_args()

    try:
        output = Path(args.output).expanduser() if args.output else ROOT.parent / f"{package_name()}.zip"
        name, count, digest = build(output)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"[x] 构建失败: {exc}")
        return 1

    print(f"包名: {name}")
    print(f"文件数: {count}")
    print(f"输出: {output.resolve()}")
    print(f"SHA256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
