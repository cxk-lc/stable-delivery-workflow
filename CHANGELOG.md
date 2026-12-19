# Changelog

本项目遵循 Keep a Changelog 精简风格；版本语义见 README「维护者指引」：
**patch** = 勘误 / 死链 / 措辞修复；**minor** = 能力新增；**major** = 阶段模型或护栏规则变更。

## [v2.1.0] - 2026-12-19

> 本次为能力新增（minor 语义）：阶段四开工前新增任务明细规划与多智能体/多会话并行派发建议，由用户自主选择串行或并行开发；开发中支持随时以标准 Markdown 表格查询阶段四任务进度。

### Added

- 新增 `assets/phase-4-plan-template.md`：阶段四任务规划与台账权威模板（顶部元信息、可同步批次进度汇总、依赖拓扑与串/并行派发建议、并行四条护栏、按批次组织的任务明细台账、并行回执约定）
- 新增 `references/phase-plan.md`：阶段四 4A/4B 流程规范、状态标识（`⬜` 待开始 / `🚧` 进行中 / `✅` 已完成 / `⛔` 阻塞）、5 列 Markdown 进度汇总表聚合规则与并行开发护栏
- 新增 `scripts/phase_plan.py`：零依赖命令行工具，支持 `init`（读取设计版本生成台账骨架）、`validate`（占位符/唯一 ID/DAG 无环/同批无内部依赖/批次顺序校验）、`progress`（输出标准 5 列 Markdown 进度表，支持 `--batch` / `--detail` / `--next` / `--sync`）与 `update`（原子更新任务状态或执行模式并同步汇总表）
- 新增提示词模板 `C-11`（阶段四开工任务拆解与并行派发规划）、`C-12`（并行单任务子会话派发包）与 `C-13`（随时查询当前阶段进度表）
- `check_project.py` 新增渐进式检查项 `P1`：存在 `docs/phase-4-plan.md` 时执行结构与 DAG 强校验，尚未建立时仅出 `[ℹ]` 提示以兼容存量项目
- 新增 `scripts/tests/test_phase_plan.py`（P1–P9，全量回归测试增至 81 个）

### Changed

- 阶段四细分为 **4A 任务规划与派发** 与 **4B 实现、交接与进度追踪**：写代码前先拆任务、给串/并行建议并由用户选定执行模式，开发中随时可查进度表
- `handoff_record.py` 第 7 节自动关联已存在的 `docs/phase-4-plan.md`，刷新幂等不重复
- `SKILL.md`、`references/methodology.md`（新增风险 R15）、`references/handoff-record.md`、`references/prompt-templates.md`、`assets/AGENTS.template.md`（同步 `init_project.py` 兜底常量）、`README.md`、`lint_references.py`（R2 扫描 `phase_plan.py`）与 `build_release_zip.py` 发行清单同步更新
- 版本号升至 2.1.0

## [v2.0.0] - 2026-12-14

### 升级说明

- 产品评审与技术评审分开进行。已有项目按实际决定补齐产品设计第 8 节和技术方案第 7 节，核对版本、授权与一致性依据。初始化脚本会保留现有文档。
- 已使用旧版提交钩子的项目，更新技能后运行 `python scripts/handoff_record.py install-hook <项目目录>` 并核对结果。自定义钩子请手动接入 `check --staged`。首次交接必须暂存记录。

### Changed

- **FIX-14～16、19～20**　产品设计第 8 节和技术方案第 7 节分别记录评审、修改意见与推进授权。技术评审涵盖适用的数据库设计。已明确的授权不重复询问，跳过人工评审不等于授权开发。
- **FIX-17～18**　技术评审前由 AI 核对需求覆盖、权限、业务规则、数据、链接和验收依据。变更后只复审受影响内容，核对版本、未决事项与最新授权。
- **FIX-12～13**　统一工作流、提示词及模板。完整流程可用 `check_project.py --before-implementation` 核对开工前条件。设计阶段不再因技术表格已填而要求交接记录。发布未决定时不代选，标签固定指向受测提交。

### Fixed

- **FIX-01、05、09、11**　Git 提交门禁直接校验当前工作树索引中的交接记录。重建记录不会替换自定义钩子。支持解释器覆盖、安装时解释器和可用的 Python 3.9+ 回退。
- **FIX-02、10**　空白字段不再跨行取值，验收签署校验姓名和日期。D2 核对数据库声明、双向链接、表清单、字段名及类型。
- **FIX-03～04**　初始化保护已有删除、重命名与未检出的文件。发布包仅收录发行清单内的普通文件，在仓库中还须受 Git 跟踪。替换输出前检查 ZIP 清单与 CRC。
- **FIX-06～08**　依据实际勾选生成下一步，刷新保留人工进度。H1 按父提交与提交树核对本地校验证据，缺失时提示核对并刷新记录。新克隆不会自动获得这些证据。

## [v1.6.0] - 2026-11-30

> 本次为能力新增（minor 语义）：阶段三在涉及数据库时新增独立的数据库表设计文档，并与技术方案互链。

### Added
- 新增 `assets/database-design-template.md`：数据库表设计文档模板（选型约定 / 表清单 / 表结构 / 索引约束 / 表关系 / 迁移方式）
- `check_project.py` 新增 D2：技术方案声明涉及数据库时，校验 `docs/database-design.md` 存在且被技术方案链接；新增 C9 回归测试
- `handoff_record.py` 的「关联设计文档」自动纳入已产出的数据库表设计文档

### Changed
- 阶段三：涉及数据库时必须单独产出 `docs/database-design.md`，并在技术方案「数据库表设计」一节提供跳转链接；技术方案「运行与测试方式」「文档审核」顺延为第 6 / 7 节
- 技术方案模板、`init_project.py` 兜底、验收清单、提示词 C-5 / C-6、methodology、SKILL 与 README 同步更新
- 版本号升至 1.6.0

## [v1.5.0] - 2026-11-22

> 本次为能力新增（minor 语义）：阶段四新增「开发进度交接记录」，阶段三→四新增「文档审核询问」闸门；交接记录支持独立调用与提交门禁。

### Added
- 新增 `scripts/handoff_record.py`：交接记录的唯一生成 / 校验入口，四个子命令 `init` / `update` / `check` / `install-hook`
  - 场景判定（两级）：先分 `new-project`（新项目）与已有项目，已有项目再分 `existing-continue`（非新会话：上下文摘要 + 目录事实）与 `existing-new-session`（新会话：仅目录 + Git 历史），`auto` 自动判定
  - 七节必填结构（已完成内容 / 变更范围 / 关键决策 / 未完成事项 / 风险或阻塞 / 下一步计划 / 关联设计文档）+ 显式空态约定
  - `check` 校验 frontmatter、小节完整性与未填写占位；`--staged` 作为 pre-commit 门禁
  - 提交门禁二选一：记录随本次提交更新，或 `--stamp` 写入一次性校验签（`.git/handoff-verified`，按 HEAD 失效）
  - 钩子安全：不覆盖自定义 `pre-commit`，`--force` 备份后替换
- 新增 `assets/handoff-record-template.md`：交接记录模板（唯一权威源，脚本内置逐字兜底）
- 新增 `references/handoff-record.md`：场景判定 / 文档结构 / 阶段四接入 / 门禁机制 / 上下文摘要格式 / 反模式
- 新增提示词模板 C-9（交接记录开工 / 续接 / 新会话）
- `check_project.py` 新增 H1：阶段四起检查记录结构完整且与代码提交同步
- `init_project.py`：AGENTS.md 新增第 4 条 commit 门禁；验收清单新增「交接记录已更新」交付物检查
- 新增 `scripts/tests/test_handoff_record.py`（HR1–HR11），`test_check_project.py` 新增 C8
- 阶段三→四新增文档审核闸门：两份文档完成后、阶段四任何动作之前，必须显式询问一次是否审核
  - 选择「需要审核」→ 暂停流程，提供双文档审核要点（新增提示词 C-10），等用户逐项确认；用户明确发出「开始阶段四」指令后才进入阶段四
  - 选择「不需要」→ 记录选择后直接进入阶段四
  - 禁止以「文档已确认 / 已读文档」代替用户审核；用户未明确表态时停在闸门
- `assets/tech-design-template.md` 新增第 6 节「文档审核（阶段三→四）」：是否审核 / 审核结论 / 审核人·日期 / 备注（`init_project.py` 兜底同步）
- 新增提示词模板 C-10：文档审核时汇总要点、交叉检查、输出问题清单，不改实现

### Changed
- 场景判定明确为两级：**先分新项目 / 已有项目，已有项目再分非新会话 / 新会话**；「新会话」不再与「新项目」并列，新项目处在新会话时仍判为 `new-project`
- **统一文档框架**：三种场景共用同一套模板与九节结构（七节必填 + 更新记录 + 交接提示），场景只决定取证来源；生成结果写入前统一走 `validate_text` 校验，缺节 / 空节 / 占位符 / 残留 AUTO 标记都会中止写入
- `detect_mode` 不再以记录是否存在参与判定：重复执行 `init` 不会把新项目改判为已有项目
- 阶段四动作与 DoD 纳入交接记录：开工建记录 → 每次 commit 前更新或校验 → DoD 要求记录与代码提交同步
- SKILL：阶段四增加前置条件，新增关键约束第 9 条（文档审核必须问一次且不得代用户放行）
- methodology：新增「阶段三→四：文档审核询问」小节；依赖表、执行清单、速查卡、风险表（R14）同步；精简路径跳过 ②③ 时闸门随之跳过
- risk-playbook 新增 D13；prompt C-5 / C-6 用法与 handoff 开工步骤同步
- SKILL.md / methodology / prompt-templates / risk-playbook（新增 R13 / D12）/ README 同步更新
- `lint_references.py` R2 同时扫描 `handoff_record.py` 的占位符支持
- 版本号定为 1.5.0；回归测试增至 38 个

## [v1.4.5] - 2026-10-25

> 本次为能力新增（minor 语义），版本号按维护者指定取 `v1.4.5`。

### Added
- 新增 `references/release-subflow.md`：把阶段五的发布动作拆为**相对独立、用户可选**的子流程——触发时机（验收签署后的收口询问，前置条件 P1–P3）、与主流程的衔接（接口物 / 闭环判定 / 四条出口）、S0–S5 步骤、可选约束 CN1–CN9 与反模式
- 新增提示词模板 C-8（发布前检查与版本号建议）
- 新增 `scripts/build_release_zip.py`：发布包固定排除 `.gitignore`、`.git/`、`.github/` 与缓存；新增 B1 回归测试
- `check_project.py` 新增提示项 V3（发布状态）：只提示，不计入通过率与退出码；新增 C7 回归测试（共 26 个）
- `assets/acceptance-checklist.md` 新增「6. 发布（可选）」一节，签署「是否发布」的选择（同步 `init_project.py` 兜底常量，保持逐字一致）

### Changed
- 阶段五拆为「5A 人工验证（闭环必需）」与「5B 发布子流程（可选 · 条件项）」；DoD 分为必需项 / 条件项——跳过发布同样闭环成立
- `SKILL.md`：新增收口询问硬动作、关键约束第 7 条（发布可选且必须问一次）、资源索引补发布子流程、提示词索引升至 C-1 ~ C-8
- methodology：重写阶段五，联动 1.2 / 3.1 衔接图、3.2 依赖表、3.3 回路说明、3.4 层级表、新风险 R12、5.5 实践、7.2 / 7.3 清单与附录 D 速查卡
- `assets/release-record-template.md`：增补发布方式 / tag 指向 commit / 是否推送，并注明「跳过发布时本文件缺失属正常」
- 固定 Release 命名：附件统一为 `stable-delivery-workflow.zip`，Release 标题统一为 `stable-delivery-workflow-vX.Y.Z`
- 发布附件固定不含 `.gitignore`

## [v1.4.0] - 2026-10-20

### Fixed
- `init_project.py` 不再 `git add -A`：只提交本次创建的文件；已有未提交改动不卷入首提，已有暂存改动时跳过自动提交
- 首次提交/远端关联失败返回非 0；仅在确属缺少身份时补齐仓库本地身份，且不覆盖已有配置
- 繁體中文首次提交使用繁体模板；locale 代码（`en-GB` / `zh-TW` 等）自动归一化；不支持的语种要求 `--commit-msg`
- C-4/C-6 提示词改为精确路径（`AGENTS.md` + `docs/` 双文档）；C-1 改为 must / should / could / won't 分档
- `check_project.py` G3 覆盖已跟踪文件的未提交改动；A1 支持英文规则；新增 A2（自测命令）/ V2（验收结论）阶段检查
- `lint_references.py` 支持多级路径、CHANGELOG 扫描、frontmatter name/description 校验

### Added
- 新增 `scripts/tests/test_check_project.py`、`scripts/tests/test_lint_references.py`；初始化测试扩展至 T9–T13
- 新增 `assets/self-test-report-template.md`
- 新增 CI：`.github/workflows/ci.yml`（lint + 24 个回归测试，Linux/Windows）
- AGENTS 模板新增密钥/敏感数据规则；项目 `.gitignore` 补 `.env.*` / Python 缓存

### Changed
- methodology 升至 v1.4.0；README 修正测试/模板数量漂移；版本号 v1.4.0

## [v1.3.0] - 2026-10-17

### Added
- `init_project.py` 新增 `--dry-run`：只演练不落盘，输出「将执行」步骤
- 回归测试扩展至 T1–T8（干跑 / 语种优先级 / 非交互 / 已有仓库 / 参数组合 / assets 缺失降级）
- `assets/release-record-template.md`：发布记录模板（版本号 / 变更摘要 / 验证证据 / 已知问题 / 回滚指令）
- SKILL.md 阶段五 DoD 增补「若发布」条件项；methodology 阶段五与 7.3 清单联动

### Changed
- README 维护者指引补充发布纪律（lint + tests → CHANGELOG → 版本号 → tag）

## [v1.2.0] - 2026-10-17

### Added
- DoD 可执行校验器 `scripts/check_project.py`（G1-G3 / A1 / D1 / V1 + C1 提示）
- 问题反馈模板 `assets/issue-report-template.md`；验证工具矩阵 `references/tooling-matrix.md`
- 引用完整性 lint `scripts/lint_references.py`

### Changed
- SKILL.md 去重瘦身至 6,138 字节（-39%），明确与 methodology 的权威关系
- README 新增维护者指引

## [v1.1.1] - 2026-10-17

### Fixed
- 分发死链：旧路径 `AGENTS.md.template` → `assets/AGENTS.template.md`（保住 .md 后缀以通过打包过滤），同步全部引用

### Added
- 验收清单随初始化落地（`docs/acceptance-checklist.md`，含 `ACCEPTANCE_FALLBACK` 兜底）
- 最小回归测试 T1/T2（`scripts/tests/`）

### Changed
- 模板权威源统一：`assets/` 为唯一权威源，4 个兜底常量逐字对齐
- methodology 附录 B 补齐「边界约定」

## [v1.1.0] - 2026-10-16

### Added
- commit 语种默认值改为跟随用户系统语言（Windows LANGID / `LC_*` / locale 三级检测）

## [v1.0.0] - 2026-10-15

### Added
- 首版：五阶段闭环 + 三重护栏、初始化脚本、模板体系、提示词模板 C-1~C-7、风险诊断手册
