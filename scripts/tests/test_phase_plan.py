#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""phase_plan.py 回归测试（P1–P9）

运行方式（技能仓库根目录）:
    python -m unittest discover -s scripts/tests -v

用例:
    P1  权威模板与 PLAN_FALLBACK 逐字一致
    P2  init 创建台账（读取设计版本）、重复保护、--force 与 --dry-run
    P3  validate 合法多批次 DAG 通过；--strict-mode 检查用户执行模式确认
    P4  validate 检出占位符、重复 ID、未知依赖、循环依赖、同批依赖与批次倒挂
    P5  progress 输出标准 5 列 Markdown 进度表（复合阶段标签 / 全完成 / 附现场待核验 / 进行中 / 阻塞 / 未开始）
    P6  progress --batch / --detail / --next（就绪任务与并行提示）
    P7  update 原子更新任务与执行模式，--sync 幂等刷新顶部汇总表
    P8  与 handoff_record.py 联动：第 7 节自动关联且不重复
    P9  与 check_project.py 渐进式 P1 联动：无台账仅提示、合法通过、损坏阻断
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "phase_plan.py"
INIT_SCRIPT = ROOT / "scripts" / "init_project.py"
HANDOFF_SCRIPT = ROOT / "scripts" / "handoff_record.py"
CHECK_SCRIPT = ROOT / "scripts" / "check_project.py"
TEMPLATE = ROOT / "assets" / "phase-4-plan-template.md"


def load_module():
    spec = importlib.util.spec_from_file_location("phase_plan_mod", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_py(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def sample_plan_text(mode="并行开发", decision="2026-12-19 用户确认并行开发"):
    return f"""---
record: phase-4-plan
project: DemoApp
product_version: v0.2
tech_version: v0.2
database_version: v0.1
execution_mode: {mode}
mode_decision: {decision}
updated_at: 2026-12-19 10:00
---

# 阶段四开发任务规划与台账 · DemoApp

## 一、批次进度汇总

<!-- AUTO:SUMMARY:START -->
（待同步）
<!-- AUTO:SUMMARY:END -->

## 二、依赖关系与串/并行派发建议

### 2.1 批次依赖拓扑

第一批 -> 第二批 -> 第三批 -> 第四批 -> 第五批

## 三、任务明细台账

### 第一批：评审、核查与测试准备

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T04-1` | 架构核查 | — | docs/ | 🚧 进行中 | 评审完 | 设计评审完成 | 等待签收 |
| `T04-2` | 接口核查 | — | docs/ | 🚧 进行中 | 评审完 | 设计评审完成 | 等待签收 |
| `T20-1` | 金蝶只读验证 | — | sync/kingdee/ | 🚧 进行中 | 合成通过 | 合成金蝶验证通过 | 真实只读授权 |
| `T21-1` | FR 只读验证 | — | sync/fr/ | 🚧 进行中 | 合成通过 | 合成 FR 验证通过 | 真实只读授权 |
| `T05` | 钉钉账号验收 | — | auth/ | ⬜ 待开始 | — | — | 真实账号与钉钉人工验收 |

### 第二批：数据库与基础业务

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T04-3` | 建表与迁移 | `T04-1` | migrations/ | ✅ 已完成 | — | 91 表与迁移通过 | — |
| `T07` | 订单模块 | `T04-2` | orders/ | ✅ 已完成 | — | 隔离专项通过 | — |

### 第三批：正式发布与现场基础

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T16-2` | 现场转线服务 | `T04-3, T07` | shopfloor/ | ✅ 已完成 | — | 单元测试通过 | 现场转线待真实现场核验 |
| `T22-2` | 导出与看板 | `T07` | export/ | ✅ 已完成 | — | 原生 xlsx 导出完成 | 现场验证待核验 |

### 第四批：跨模块联调与压测

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T17-3` | 联调验证 A | `T16-2` | integration/a/ | ✅ 已完成 | — | 隔离联调通过 | — |
| `T23-2` | 性能压测 | `T22-2` | perf/ | 🚧 进行中 | — | — | 2,000 单性能压测 |
| `T24-1` | 部署环境准备 | `T16-2` | deploy/ | ⛔ 阻塞 | — | — | 等待运维开放环境权限 |

### 第五批：综合回归与交付

| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T23-3` | 全系统回归与 E2E | `T17-3, T23-2` | e2e/ | ⬜ 待开始 | — | — | 全系统回归与 E2E |
| `T24-2` | 演练与联调 | `T17-3` | deploy/ | ⬜ 待开始 | — | — | 部署演练与真实数据联调 |
| `T24-3` | 四角色验收 | `T17-3` | docs/ | ⬜ 待开始 | — | — | 四角色人工验收与签收 |
"""


class TestPhasePlan(unittest.TestCase):
    def test_p1_template_matches_fallback(self):
        """P1 权威模板与脚本内兜底常量逐字一致。"""
        mod = load_module()
        tpl = TEMPLATE.read_text(encoding="utf-8").replace("\r\n", "\n")
        fb = mod.PLAN_FALLBACK.replace("\r\n", "\n")
        self.assertEqual(tpl, fb)

    def test_p2_init_versions_protection_and_dry_run(self):
        """P2 init 自动带入设计版本，默认保护已有文件，支持 --dry-run 和 --force。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            (proj / "docs").mkdir(parents=True)
            (proj / "AGENTS.md").write_text("- 项目名称：任务看板\n", encoding="utf-8")
            (proj / "docs" / "product-design.md").write_text("> 版本：v1.2 ｜ 状态：已确认\n", encoding="utf-8")
            (proj / "docs" / "tech-design.md").write_text("> 版本：v1.3 ｜ 状态：已确认\n", encoding="utf-8")
            (proj / "docs" / "database-design.md").write_text("> 版本：v0.9 ｜ 状态：已确认\n", encoding="utf-8")

            dry = run_py(SCRIPT, "init", str(proj), "--dry-run")
            self.assertEqual(dry.returncode, 0, msg=dry.stdout + dry.stderr)
            self.assertFalse((proj / "docs" / "phase-4-plan.md").exists())
            self.assertIn("product_version: v1.2", dry.stdout)
            self.assertIn("tech_version: v1.3", dry.stdout)
            self.assertIn("database_version: v0.9", dry.stdout)

            r1 = run_py(SCRIPT, "init", str(proj))
            self.assertEqual(r1.returncode, 0, msg=r1.stdout + r1.stderr)
            plan_file = proj / "docs" / "phase-4-plan.md"
            self.assertTrue(plan_file.is_file())
            content = plan_file.read_text(encoding="utf-8")
            self.assertIn("project: 任务看板", content)
            self.assertIn("execution_mode: 待用户选择", content)

            # 保护已有文件
            plan_file.write_text(content + "\n<!-- custom -->\n", encoding="utf-8")
            r2 = run_py(SCRIPT, "init", str(proj))
            self.assertEqual(r2.returncode, 1)
            self.assertIn("<!-- custom -->", plan_file.read_text(encoding="utf-8"))

            # --force 允许重建
            r3 = run_py(SCRIPT, "init", str(proj), "--force")
            self.assertEqual(r3.returncode, 0, msg=r3.stdout + r3.stderr)
            self.assertNotIn("<!-- custom -->", plan_file.read_text(encoding="utf-8"))

    def test_p3_validate_valid_and_strict_mode(self):
        """P3 合法台账校验通过；--strict-mode 要求用户确认执行模式。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            (proj / "docs").mkdir(parents=True)
            plan_file = proj / "docs" / "phase-4-plan.md"
            plan_file.write_text(sample_plan_text(mode="待用户选择"), encoding="utf-8")

            r_default = run_py(SCRIPT, "validate", str(proj))
            self.assertEqual(r_default.returncode, 0, msg=r_default.stdout + r_default.stderr)
            self.assertIn("5 批次，共 15 项子任务", r_default.stdout)
            self.assertIn("待用户选择", r_default.stdout)

            r_strict = run_py(SCRIPT, "validate", str(proj), "--strict-mode")
            self.assertEqual(r_strict.returncode, 1)
            self.assertIn("尚未由用户确认", r_strict.stdout)

            plan_file.write_text(sample_plan_text(mode="并行开发"), encoding="utf-8")
            r_strict_ok = run_py(SCRIPT, "validate", str(proj), "--strict-mode")
            self.assertEqual(r_strict_ok.returncode, 0, msg=r_strict_ok.stdout + r_strict_ok.stderr)

    def test_p4_validate_catches_dag_and_structure_errors(self):
        """P4 validate 检出占位符、重复 ID、未知依赖、环路、同批依赖与批次倒挂。"""
        mod = load_module()

        # 同批依赖 + 未知依赖
        bad_same_batch = """---
record: phase-4-plan
project: Bad
execution_mode: 并行开发
---
## 三、任务明细台账
### 第一批：基座
| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T01` | A | — | a/ | ⬜ 待开始 | — | — | a |
| `T02` | B | `T01, T99` | b/ | ⬜ 待开始 | — | — | b |
"""
        issues = mod.validate_text(bad_same_batch)
        joined = "\n".join(issues)
        self.assertIn("同批次依赖冲突", joined)
        self.assertIn("前置依赖不存在：T99", joined)

        # 循环依赖 + 批次倒挂 + 重复 ID + 非法状态
        bad_cycle = """---
record: phase-4-plan
project: Cycle
execution_mode: 并行开发
---
## 三、任务明细台账
### 第一批：批一
| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T01` | A | `T02` | a/ | ⬜ 待开始 | — | — | a |
| `T01` | A2 | — | a2/ | 未知状态 | — | — | a2 |
### 第二批：批二
| 任务 ID | 任务名称与范围 | 前置依赖 | 修改域 / 关联文档 | 状态 | 阶段标签 | 已完成交付与专项记录 | 剩余 / 待办 |
|---|---|---|---|---|---|---|---|
| `T02` | B | `T01` | b/ | ⬜ 待开始 | — | — | b |
"""
        issues2 = mod.validate_text(bad_cycle)
        joined2 = "\n".join(issues2)
        self.assertIn("任务 ID 重复：T01", joined2)
        self.assertIn("状态非法", joined2)
        self.assertIn("批次顺序倒挂", joined2)
        self.assertIn("存在循环依赖", joined2)

    def test_p5_progress_markdown_table_format(self):
        """P5 progress 输出与截图同构的 5 列 Markdown 进度汇总表。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            (proj / "docs").mkdir(parents=True)
            (proj / "docs" / "phase-4-plan.md").write_text(sample_plan_text(), encoding="utf-8")

            r = run_py(SCRIPT, "progress", str(proj))
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            out = r.stdout
            self.assertIn("### 阶段四 5 批次进度汇总（共 15 项子任务）", out)
            self.assertIn("| 批次 | 主题 | 进度 | 已完成交付与专项记录 | 剩余 / 待办 |", out)
            # 第一批：复合阶段标签 + 🚧
            self.assertIn("2 评审完 + 2 合成通过 / 5 🚧", out)
            # 第二批：全完成 ✅ 且剩余为 —
            self.assertIn("| 第二批 | 数据库与基础业务 | **2 / 2 ✅** |", out)
            self.assertIn("隔离专项通过） | — |", out)
            # 第三批：全完成 ✅ 但保留现场待核验说明
            self.assertIn("| 第三批 | 正式发布与现场基础 | **2 / 2 ✅** |", out)
            self.assertIn("现场转线待真实现场核验", out)
            self.assertIn("现场验证待核验", out)
            # 第四批：进行中 🚧 + 阻塞 ⛔
            self.assertIn("**1 / 3 🚧**（1 阻塞 ⛔）", out)
            self.assertIn("[阻塞]", out)
            # 第五批：未开始 ⬜
            self.assertIn("| 第五批 | 综合回归与交付 | **0 / 3 ⬜** | — |", out)

    def test_p6_progress_batch_detail_and_next(self):
        """P6 --batch 筛选、--detail 展开与 --next 计算可并行就绪任务。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            (proj / "docs").mkdir(parents=True)
            (proj / "docs" / "phase-4-plan.md").write_text(sample_plan_text(), encoding="utf-8")

            r = run_py(SCRIPT, "progress", str(proj), "--batch", "4", "--detail", "--next")
            self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
            out = r.stdout
            self.assertIn("第四批，共 3 项子任务", out)
            self.assertNotIn("| 第一批 |", out)
            self.assertIn("#### 未完成 / 待核验明细", out)
            self.assertIn("`T23-2`", out)
            # 第五批中 T24-2、T24-3 仅依赖已完成的 T17-3，故可立即并行；T23-3 依赖未完成的 T23-2 不在就绪列表
            self.assertIn("当前可立即派发的就绪任务", out)
            self.assertIn("可并行派发", out)
            self.assertIn("`T24-2`", out)
            self.assertIn("`T24-3`", out)
            self.assertNotIn("`T23-3` 全系统回归", out)

    def test_p7_update_task_mode_and_sync_summary(self):
        """P7 update 原子更新任务状态与执行模式，并 --sync 幂等同步汇总区块。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            (proj / "docs").mkdir(parents=True)
            plan_file = proj / "docs" / "phase-4-plan.md"
            plan_file.write_text(sample_plan_text(mode="待用户选择"), encoding="utf-8")

            r1 = run_py(
                SCRIPT, "update", str(proj),
                "--task", "T23-2",
                "--status", "done",
                "--done", "2,000 单压测达标（commit 9f8e7d）",
                "--mode", "并行开发",
                "--decision", "2026-12-19 用户拍板并行",
                "--sync",
            )
            self.assertEqual(r1.returncode, 0, msg=r1.stdout + r1.stderr)
            updated = plan_file.read_text(encoding="utf-8")
            self.assertIn("execution_mode: 并行开发", updated)
            self.assertIn("mode_decision: 2026-12-19 用户拍板并行", updated)
            self.assertIn("2,000 单压测达标（commit 9f8e7d）", updated)
            self.assertIn("**2 / 3 🚧**（1 阻塞 ⛔）", updated)

            # 再次 validate 仍应通过
            r_val = run_py(SCRIPT, "validate", str(proj), "--strict-mode")
            self.assertEqual(r_val.returncode, 0, msg=r_val.stdout + r_val.stderr)

    def test_p8_handoff_links_phase4_plan_without_duplication(self):
        """P8 handoff_record.py 自动在第 7 节关联 docs/phase-4-plan.md 且刷新不重复。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            r_init = run_py(INIT_SCRIPT, str(proj), "--name", "DemoApp", "--commit-lang", "简体中文")
            self.assertEqual(r_init.returncode, 0, msg=r_init.stdout + r_init.stderr)

            (proj / "docs" / "phase-4-plan.md").write_text(sample_plan_text(), encoding="utf-8")
            r_h1 = run_py(HANDOFF_SCRIPT, "init", str(proj), "--mode", "new-project", "--no-hook")
            self.assertEqual(r_h1.returncode, 0, msg=r_h1.stdout + r_h1.stderr)
            text1 = (proj / "docs" / "handoff-record.md").read_text(encoding="utf-8")
            self.assertEqual(text1.count("| docs/phase-4-plan.md |"), 1)

            r_h2 = run_py(HANDOFF_SCRIPT, "update", str(proj), "--mode", "new-session", "--no-hook")
            self.assertEqual(r_h2.returncode, 0, msg=r_h2.stdout + r_h2.stderr)
            text2 = (proj / "docs" / "handoff-record.md").read_text(encoding="utf-8")
            self.assertEqual(text2.count("| docs/phase-4-plan.md |"), 1)

    def test_p9_check_project_progressive_p1(self):
        """P9 check_project.py 渐进式 P1：无台账仅提示，合法台账通过，非法台账报 ✗。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo"
            r_init = run_py(INIT_SCRIPT, str(proj), "--name", "DemoApp", "--commit-lang", "简体中文")
            self.assertEqual(r_init.returncode, 0, msg=r_init.stdout + r_init.stderr)

            # 无台账时仅输出 [ℹ] P1
            c1 = run_py(CHECK_SCRIPT, str(proj))
            self.assertIn("[ℹ] P1", c1.stdout)
            self.assertNotIn("[✗] P1", c1.stdout)

            # 存在合法台账时输出 [✓] P1
            plan_file = proj / "docs" / "phase-4-plan.md"
            plan_file.write_text(sample_plan_text(), encoding="utf-8")
            c2 = run_py(CHECK_SCRIPT, str(proj))
            self.assertIn("[✓] P1", c2.stdout)
            self.assertIn("5 批次、15 项子任务", c2.stdout)

            # 写入同批依赖冲突的台账时输出 [✗] P1 且返回 1
            plan_file.write_text(
                sample_plan_text().replace("| `T07` | 订单模块 | `T04-2` |", "| `T07` | 订单模块 | `T04-3` |"),
                encoding="utf-8",
            )
            c3 = run_py(CHECK_SCRIPT, str(proj))
            self.assertEqual(c3.returncode, 1)
            self.assertIn("[✗] P1", c3.stdout)
            self.assertIn("同批次依赖冲突", c3.stdout)


if __name__ == "__main__":
    unittest.main()
