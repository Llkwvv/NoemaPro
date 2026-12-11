# FDE Stage Contracts

本表是 [标准主路径](FDE-DEVELOPMENT-WORKFLOW.md) 的输入、交接与检查导航。复用既有 [阶段准入](stage-admission.md)、[正式 Guard](guard.md) 和专业验证器；D01–D09 不作为 guard action/stage 参数，不创建新状态或额外审批。按实际授权目标选择必要条件，区分阶段工作完成、正式批准及生产验收。

| 阶段 | 必要输入 / 进入依据（按实际目标） | 输出 / 退出证据 | 现有检查入口及衔接 |
|---|---|---|---|
| D01 | 真实路径、项目名及定位（新建）；当前工程、资料与权限（接手） | Raw 与工程边界、非覆盖骨架或已核实系统参考；明确本轮范围 | build-fde-project 初始化及实际目录核对；接手保留原合同 |
| D02 | 有效来源及其身份/适用范围；必要业务理解已闭环 | 角色、流程、痛点、规则、需求稳定 ID 和来源追溯；看板若适用需生成与验看；未决项处置 | stage-check: business-understanding / normalize-requirements / requirement-playground（各自适用时）；非需求范围不强制三项 |
| D03 | 适用需求、关键旅程、必要体验决定、模拟隔离和授权 | 设计归属、实际交互操作检查、缺陷回归、必要人工认可及候选冻结证据（按目标） | stage-check: prototype-design / prototype-implementation / prototype-review；协同草案不等于最终冻结，不提前写受保护路径 |
| D04 | 当前有效需求/范围、适用设计证据及实际确认主体 | PRD REQ/NFR/AC、必要 UI/UX 合同、PSC 及追溯、真实确认 | product-prd / product-spec 验证器；confirm-prd、confirm-product-spec；早期 product-prd stage-check 不替代正式确认 |
| D05 | confirmed PRD/PSC、适用 UI/UX、环境与架构证据；Map 可先按业务梳理 | confirmed Architecture、Map 及必要 Feature Spec AC；核心架构假设有真实依据 | confirm-architecture、confirm-feature-map（map-only）；不得要求尚未产生的 Plan/Tasks；Evals 可先设计 |
| D06 | 选中 Feature 的已确认边界、适用架构/合同、必要直接与传递上游真实实现及独立验收 | 收敛方案、必要技术探针、Plan/Tasks、Evals 定义、ready 候选；真实开发授权单独核对 | prepare-feature；Feature ready 验证器；start-feature 前检查全部适用合同、依赖和证据；定义不等于绑定/执行 |
| D07 | 本轮正式实施授权、适用 start-feature 门禁和 ready 三件套 | 真实实现、绑定及适用检查、Task 完成证据、缺陷回归；反证回溯最小权威源 | project-evals 绑定/执行；Feature complete 验证器；accept-feature 对拟完成候选核查 |
| D08 | 交付范围、真实独立/组合验收证据、实际版本及适用授权 | 验收结果、运行/交接资料、未验证项及限制；真实交付与签收/部署分开 | accept-feature、deliver（显式本期 Feature）；独立交付材料不等于正式交付 |
| D09 | 明确变更授权、有效基线、实际影响 | 增量更新受影响合同/代码/设计/验收；真实回归及剩余限制 | maintain-project；按影响重用 D02–D08 专业检查；普通缺陷不重走全链 |

## 2.0 执行合同

[机器可读专业节点](execution-contract.json) 补充本表的触发、产物、责任、检查及条件依赖；按 [引导式研发](guided-development.md) 核对完整目标，不增加人工审批。D02 规范化不默认生成 HTML，真实正式看板由 review-project-requirements 的既有模板和生成器在原入口生成；需要用户审阅时直接展示该实际产物，不新增临时审阅。写入属于获准 Skill 内部操作。

## 依赖与并行

- D02：充分 Raw 可直接规范化或基于确认需求直接进入 PRD；若选择依赖未闭环业务理解，则不得正式接续。看板阅读顺序不定义 Feature DAG。
- D03：只在体验对齐需要时执行；可按授权独立探索，与不依赖原型的需求工作并行。若正式产品合同依赖其认可，必须核对适用真实证据。
- D04：适用 UI/UX 可与 PRD 并行；Product Spec 依赖 confirmed PRD，实际引用适用已确认设计。无界面不新增设计阻塞。
- D05：业务 Map/Spec 与 Architecture 可条件并行；正式实现准备/Plan 冻结不得绕过必要架构与实际技术证据。
- D06–D08：必要上游未实际实现并独立验收，不准提前讨论受阻 Feature 的内部实现；允许原协议许可的只读核查与最小交接。独立已准入 Feature 继续。Evals 定义可前置，绑定待真实入口，执行和通过需证据；正式验收独立于自测。
- D09：根据变化对象回溯 PRD、PSC、架构、Map、局部规格或设计，保留未受影响成果；技术失效按 [恢复协议](../../feature-implementation-discussion/references/technical-failure-recovery.md)。

结构通过、语义确认、真实测试、独立受信审核分别报告；自动门禁非 PASS 不放行。无适配器/执行能力须说明实际限制并按既有规则处理，不能默认跳过。复核范围及退出条件按 [持续执行](execution-continuity.md)；项目实际保护规则优先。
