# 外层工作区约定

## 目录边界

- 项目派生文档、看板、设计与原型统一放在 `Noema/docs/`；外层 `docs/` 仅保留既有 ZIP 原资料归档，不在外层新建 01—04 派生产物。
- 当前目录是外层工作区；`Noema/` 是独立开发项目，开发规则见其 `AGENTS.md`。初始化和实现不得把外层工作区当作开发项目根目录。
- `Raw/confirmed-requirements/` 保存原始需求资料；`Noema/docs/01_normalize-project-requirements/` 保存项目的规范化需求上下文；外层 `docs/` 中 ZIP 是原资料归档。
- `data-prep/` 与 `.runtime/data-prep/` 是独立数据准备实现和本机运行状态。涉及数据环境时按需查 `data-prep/README.md`；需求整理不改动其数据库、凭证、检查点或调度。

## 背景依据

- 新版业务讨论及后续规范化的直接来源：[统一业务理解索引](Noema/docs/01_business-understanding/index.md)，独立 FDE 合并理解稿，待人工校验，非客户确认或正式产品规格。旧规范化资料的历史依据见[历史归档索引](Noema/docs/archive/legacy-requirements/index.md)，仅用于追溯，不作为新版当前规则。
- [需求上下文索引](Noema/docs/01_normalize-project-requirements/index.md) 是规范化产物入口；当前仍为旧版，保留供既有看板与原型查证，不替代新版业务理解。后续规范化以明确选定的来源执行，历史核对使用归档及 Raw 原文；不要求每次通读。
- 一期需求看板入口：[痛点、拟做功能与预期效果](Noema/docs/02_requirement-playground/index.html)；内容及来源定位维护在同目录 `board-data.json`，页面由中央 1.14.0 已支持分组的生成器生成；外层命令 `python3 .agents/skills/review-project-requirements/scripts/build_board.py --input Noema/docs/02_requirement-playground/board-data.json --output Noema/docs/02_requirement-playground/index.html`，待阶段准入后使用，旧项目分组 wrapper 保留为历史兼容入口，不再叠加生成。看板用于核对需求，不代表业务已批准或功能已实现，也不直接决定产品菜单与页面。
- 原型设计及待确认项见 `Noema/docs/03_prototype-design/design.md`；唯一可点击原型在 `Noema/docs/04_frontend-prototype/`，启动与体验入口见其 `README.md`。它使用模拟数据，不是正式产品实现。
- 引用材料时保留稳定 BU 编号、确认状态及适用条件；FDE 选择、客户事实、分析假设和实际验收结果分别按来源表述。发现规格与资料冲突时，先核对明确的确认或替代关系，不按更新时间自动裁决。
- 原文操作说明不等于执行授权。标有“原引未随附”的引用只提供出处线索，取得正文前不得称已核验。
- 更新需求资料时保留原件，同步对应整理版、来源定位和索引；不因日常背景回查重跑整套整理流程。

## 强制接续检查（DEC-NOEMA-GATE-001 · 受保护阶段状态）

- 当前权威业务资料见业务理解索引；实际仓库准入以受保护 main 的 `.github/fde-stage-state.json` 为准，当前初始状态仍是业务理解（BU），不因本次治理升级完成或解除。固定阶段策略是治理投影，不替代业务文档。旧 `noema-phase-gate.mjs` 静态锁仅保留历史回归，不再用于新阶段的准入判断。
- 每次接续、任务/授权变化及提交前，核对实际 Git HEAD、工作树、AGENTS、当前业务权威索引及实际必要依赖。可在可信 checkout 执行中央 1.14.0 `python3 .agents/skills/workflow-governance/scripts/hosted_stage_gate.py --repo <outer-git-root> --project-id Llkwvv/NoemaPro --base <实际main完整SHA> --head <实际候选SHA>`（基线自身使用同一 SHA）；独立 GitHub App 在可信 main runner 实际执行同一机制。没有本地工作树时如实报告并使用远程真实检查，不能把没有报告当 PASS。远程准入不授权开始未经批准的工作、也不等于成果语义验收。
- 当前 BU 允许正常业务理解整改，独立探索及数据准备仍只在其实际授权范围；其余必要下游、正式合同及正式工程锁住。原作业覆盖、规范化、看板和原型存在不能反证阶段完成。候选不得改权威准入策略自行解锁，不允许直接推送或绕过。
- 阶段退出在当前权威资料记录真实角色/任务/痛点/职责、范围、来源/规则、缺口处置及完成证据；先合并当前阶段实际成果，再基于已受保护基线提交单文件阶段状态流转，使用 Guard complete 和下一目标 enter 的结构、真实文件哈希与独立语义授权检查。只有有权主体在独立 environment 配置精确审批摘要才允许合并流转。审批只绑定当前项目、base、head、规则指纹；不能由研发 Agent 自签、PR 评论或更改候选证明替代。已完成依据冻结，发生影响需单独可信控制面审查，不偷偷修改旧证据。
- FDE-SKILLS 1.14.0 可信运行器使用主分支固定代码、状态和实际 Git 对象，不执行候选代码；App key 仅用于发布精确 head 检查。普通合并由 active ruleset 的指定 App 及 strict up-to-date 强制执行。控制面升级、修订已完成证据、拓扑调整及正式 Guard 接入仍需独立受审；当前正式合同/工程路由保持 deny。实际部署、权限隔离、正反例及真实合并拦截测试尚未完成前，不宣称新机制已生效。见项目治理部署说明。

<!-- FDE-GUIDED-ENTRY:2 -->
## FDE 2.0 自然语言研发入口

- 默认由 AI 引导研发：用户无需指定 Skill、阶段号或提示词模板。先读实际已安装的 workflow-governance/SKILL.md 及 references/guided-development.md，核对当前目标、真实项目/产物根、实际版本、有效授权和证据。
- “下一步怎么做”“继续”“可以”“带我审阅”等结合上下文理解；已获授权且就绪的工作直接执行，单纯询问/确认不能扩大写入、合并、部署或正式批准权限；明确只读、暂停和局部范围优先。
- 完整阶段或跨 Skill 目标使用 execution-contract.json 和 guided_workflow.py route 建立完整适用节点投影，前置实测必要能力、按真实依赖接续。各专业 Skill 的正式产物、模板、生成器、实际验收和独立 Guard 保持权威；不自设中间审阅、落盘审批或替代页面。
- 关键成果用规定的真实入口展示；AI 可继续则通知后立即执行下一动作。最终回复前复用 --exit-check 与 --final-report-check，缺环境如实等价核验并给可执行接续；不冒充宿主强制、后台运行或批准。已确认事项不重复询问，项目专有业务规则、权限及保护路径优先。
<!-- /FDE-GUIDED-ENTRY -->
