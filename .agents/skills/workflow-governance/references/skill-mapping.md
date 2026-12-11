# FDE Skill Mapping

覆盖当前全部 32 个中央通用 Skill。D 标识见 [总流程](FDE-DEVELOPMENT-WORKFLOW.md)。主线不等于每项目必跑；条件/专项只按实际目标、必要依赖及权限触发；工具按适用性选择，不逐个执行。正式合同指正式研发路径上的适用权威成果，不新增门禁。下列输入输出是导航摘要，具体规则以链接中的专业 Skill 为准。

| Skill | 阶段 | 定位 | 触发 / 输入 → 输出及边界 |
|---|---|---|---|
| [build-fde-project](../../build-fde-project/SKILL.md) | D01 / D04–D08 | 主线编排 | 新项目骨架、正式开发；输入有效授权及合同；输出项目工程和实际验证；初始化授权不等于全开发。 |
| [prepare-requirement-materials](../../prepare-requirement-materials/SKILL.md) | D01–D02 | 条件 | 准备已确认资料入口；原件不改写，交给业务理解或规范化。 |
| [understand-business](../../understand-business/SKILL.md) | D02 | 条件 | 业务不熟或模糊；原始资料/沟通→业务理解索引、需求/约定/记录。 |
| [normalize-project-requirements](../../normalize-project-requirements/SKILL.md) | D02 | 条件 | 有效来源→可回查规范化上下文；充分 Raw 可直接进入。 |
| [review-project-requirements](../../review-project-requirements/SKILL.md) | D02 | 条件 | 有效需求→痛点/功能/效果看板；阅读分组不等于正式范围或依赖。 |
| [understand-existing-system](../../understand-existing-system/SKILL.md) | D01 / D02 / D09 | 条件 | 旧系统源码、文档、沟通→独立现状参考；不逆向补新合同。 |
| [build-frontend-prototype](../../build-frontend-prototype/SKILL.md) | D03 | 条件主责 | 需求及体验意图→设计、模拟原型、验看证据；非生产实现。 |
| [page-design-workshop](../../page-design-workshop/SKILL.md) | D03 / D07 / D09 | 专项 | 真实设计探索或调整→代表页视觉基线；按需，不替代完整原型或验收。 |
| [personal-aesthetic-model](../../personal-aesthetic-model/SKILL.md) | D03 / D07 / D09 | 专项 | 实际产品方向或反馈→适配审美建议；无模型不阻塞独立功能。 |
| [product-prd](../../product-prd/SKILL.md) | D04 / D09 | 正式合同 | 已确认需求/范围→PRD；正式确认按 Guard。 |
| [product-ui-ux](../../product-ui-ux/SKILL.md) | D04 / D09 | 条件合同 | 适用已确认体验/设计记录→正式 UI/UX；可与 PRD 并行。 |
| [product-spec](../../product-spec/SKILL.md) | D04 / D09 | 正式合同 | confirmed PRD→跨 Feature 行为 PSC；适用 UI/UX 引用。 |
| [product-architecture](../../product-architecture/SKILL.md) | D05 / D09 | 正式合同 | 有效项目合同、环境及证据→项目级 Architecture；必要核心假设验证。 |
| [feature-spec-planning](../../feature-spec-planning/SKILL.md) | D05–D06 / D09 | 正式合同 | PRD、PSC→Map/Spec；架构及收敛方案→Plan/Tasks；不直接实现。 |
| [feature-implementation-discussion](../../feature-implementation-discussion/SKILL.md) | D06 / D07 / D09 | 条件 | Feature 边界、架构及依赖→实现方案与必要探针证据；失效恢复；非正式开发。 |
| [project-evals](../../project-evals/SKILL.md) | D05–D09 | 质量横切 | AC/PSC→用例定义→真实绑定→执行/证据；按适用范围贯穿。 |
| [deliver-project](../../deliver-project/SKILL.md) | D08 | 条件 | 真实代码、合同、验收→交付总览/报告/手册及交接；不自动部署签收。 |
| [maintain-project](../../maintain-project/SKILL.md) | D07 / D09 | 主线增量 | 现有工程及反馈→影响分析、受影响实现/文档、最窄真实回归。 |
| [classify-project-data](../../classify-project-data/SKILL.md) | D02 / D05 / D06 / D09 | 专项 | 指定资料及业务背景→确认的分类索引或成果；不做本体关系建模。 |
| [prepare-business-data](../../prepare-business-data/SKILL.md) | D02 / D05–D07 / D09 | 专项 | 指定数据/用途/环境→解析清洗与可选事实抽取；原件保留。 |
| [docling](../../docling/SKILL.md) | 专项资料处理 | 工具 | 需解析的文档→Markdown/结构化 JSON；按工具条件选择。 |
| [mineru](../../mineru/SKILL.md) | 专项资料处理 | 工具 | 支持格式文档→可回查内容/页块定位；遵循其优先与可用性规则。 |
| [paddleocr-doc-parsing](../../paddleocr-doc-parsing/SKILL.md) | 专项资料处理 | 工具 | 复杂版面/扫描件→结构化 Markdown/JSON；按需授权服务。 |
| [langextract-usage](../../langextract-usage/SKILL.md) | 专项资料处理 | 工具 | 文本及抽取示例→结构化抽取实现；不自动认定业务事实。 |
| [select-rag-architecture](../../select-rag-architecture/SKILL.md) | D05 / D06 / D09 | 专项 | 业务任务、数据及约束→检索选型/必要验证；获准才构建。 |
| [select-agent-architecture](../../select-agent-architecture/SKILL.md) | D05 / D06 / D09 | 专项 | 流程、状态、权限、恢复→Agent 编排/运行方案及必要验证。 |
| [build-ontology](../../build-ontology/SKILL.md) | D05–D07 / D09 | 专项 | 分析目标及数据→有证据的初始本体；按项目授权实施。 |
| [explore-ontology](../../explore-ontology/SKILL.md) | D02 / D05 / D09 | 专项只读 | 现有本体版本→离线探索与比较；不修改本体。 |
| [evolve-ontology](../../evolve-ontology/SKILL.md) | D09 | 专项 | 真实任务及基线→诊断、候选、对照评估及可信改进。 |
| [playground](../../playground/SKILL.md) | 任意适用阶段 | 专项 | 明确交互探索需求→单文件交互工具；不替代专业需求看板或验收。 |
| [read-session-context](../../read-session-context/SKILL.md) | 任意适用阶段 | 上下文横切 | 获准历史会话→原文/决定补充；不恢复执行或自动继承权限。 |
| [workflow-governance](../../workflow-governance/SKILL.md) | D01–D09 | 治理横切 | 真实目标、授权、依赖、证据→阶段路由、检查、影响与接续；不替代专业 Skill。 |

中央专用 manage-fde-skills 不在通用分发范围；中央维护、版本、PR、发布及项目同步按中央 AGENTS 独立处理。

新增、删除、重命名或改变通用 Skill 职责时同步更新本表、受影响阶段/场景及中央回归；不以手工数量代替目录覆盖检查。
