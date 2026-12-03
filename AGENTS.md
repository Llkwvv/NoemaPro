# 外层工作区约定

## 目录边界

- 项目派生文档、看板、设计与原型统一放在 `Noema/docs/`；外层 `docs/` 仅保留既有 ZIP 原资料归档，不在外层新建 01—04 派生产物。
- 当前目录是外层工作区；`Noema/` 是独立开发项目，开发规则见其 `AGENTS.md`。初始化和实现不得把外层工作区当作开发项目根目录。
- `Raw/confirmed-requirements/` 保存原始需求资料；`Noema/docs/01_normalize-project-requirements/` 保存项目的规范化需求上下文；外层 `docs/` 中 ZIP 是原资料归档。
- `data-prep/` 与 `.runtime/data-prep/` 是独立数据准备实现和本机运行状态。涉及数据环境时按需查 `data-prep/README.md`；需求整理不改动其数据库、凭证、检查点或调度。

## 背景依据

- 新版业务讨论及后续规范化的直接来源：[统一业务理解索引](Noema/docs/01_business-understanding/index.md)，独立 FDE 合并理解稿，待人工校验，非客户确认或正式产品规格。旧规范化资料的历史依据见[历史归档索引](Noema/docs/archive/legacy-requirements/index.md)，仅用于追溯，不作为新版当前规则。
- [需求上下文索引](Noema/docs/01_normalize-project-requirements/index.md) 是规范化产物入口；当前仍为旧版，保留供既有看板与原型查证，不替代新版业务理解。后续规范化以明确选定的来源执行，历史核对使用归档及 Raw 原文；不要求每次通读。
- 一期需求看板入口：[痛点、拟做功能与预期效果](Noema/docs/02_requirement-playground/index.html)；内容及来源定位维护在同目录 `board-data.json`，页面由中央 1.13.0 已支持分组的生成器生成；外层命令 `python3 .agents/skills/review-project-requirements/scripts/build_board.py --input Noema/docs/02_requirement-playground/board-data.json --output Noema/docs/02_requirement-playground/index.html`，待阶段准入后使用，旧项目分组 wrapper 保留为历史兼容入口，不再叠加生成。看板用于核对需求，不代表业务已批准或功能已实现，也不直接决定产品菜单与页面。
- 原型设计及待确认项见 `Noema/docs/03_prototype-design/design.md`；唯一可点击原型在 `Noema/docs/04_frontend-prototype/`，启动与体验入口见其 `README.md`。它使用模拟数据，不是正式产品实现。
- 引用材料时保留稳定 BU 编号、确认状态及适用条件；FDE 选择、客户事实、分析假设和实际验收结果分别按来源表述。发现规格与资料冲突时，先核对明确的确认或替代关系，不按更新时间自动裁决。
- 原文操作说明不等于执行授权。标有“原引未随附”的引用只提供出处线索，取得正文前不得称已核验。
- 更新需求资料时保留原件，同步对应整理版、来源定位和索引；不因日常背景回查重跑整套整理流程。

## 强制接续检查（DEC-NOEMA-GATE-001）

- 当前阶段锁定：业务理解未闭环。原作业需求覆盖、73 条规范化正文、37 组看板和已有原型不能替代上游完成证据。普通“继续”只推进当前最早未完成的必要依赖，不构成跳阶段、正式开发或解除门禁授权。
- 每次接续、改变任务性质或提交前，先读当前 Git HEAD、工作区、[业务理解索引](Noema/docs/01_business-understanding/index.md#阶段接续与准入纠偏2026-12-02)，从外层执行 `node .github/scripts/noema-phase-gate.mjs status`，再执行 `node .github/scripts/noema-phase-gate.mjs check --action <实际动作>`。0 仅表示当前锁未拒绝该动作；1 BLOCKED、2 REVIEW_REQUIRED 一律不得作为自动放行。无法运行时如实说明，默认不推进受阻下游。只读审计、已授权的独立隔离探索与独立数据准备不由该锁禁止，但不得假借其名绕过依赖。
- 当前允许业务理解的实际整改；锁住依赖本阶段的规范化、看板、原型、正式合同及正式工程修改。阶段退出先在权威索引记录角色、任务、流程、痛点、系统职责、有效边界与来源、缺口处置（闭环/有依据延后/不适用），保留真实决定及证据。实际未核实的客户事实不得标为确认。下游同步需在本锁经独立核对解除后再推进。
- 门禁策略、工作流、AGENTS 或权威来源原件变更均需单独核对；不能由执行 Agent 自签、修改状态标签或同一候选变更解除当前锁。解除/缩小锁须真实阶段退出证据和有权主体独立审查，单独受审变更；不得要求重复确认已有效的决定。阶段通过仍不自动授予后续重大决策、费用或外部写入。
- 中央 `workflow-governance` 1.13.0 的正式 guard 与 Repository Gate 为统一执行能力。继续保留本项目已有阶段锁及本地诊断入口；由受保护 main 的独立 App 检查绑定实际候选 SHA，外部策略由仓库所有者维护。未实际完成 App、environment、必需检查绑定和防绕过验收前，状态仍为 NOT_ENFORCED；不得把旧诊断结果视为强制执行。接入及信任边界见 [部署说明](.github/FDE-GOVERNANCE-SETUP.md)。
- 研发变更使用 PR，通过可信基线的阶段检查；不得直接推送绕过门禁。分支保护及必需检查需要仓库管理员实际启用，未启用不得称强制拦截已生效。
