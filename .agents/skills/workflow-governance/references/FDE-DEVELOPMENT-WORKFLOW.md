# FDE Standard Development Workflow · v2.0

默认入口为 [引导式研发](guided-development.md) 和 [专业节点执行合同](execution-contract.json)：自然语言恢复真实目标，按授权、适用性、能力及证据动态接续。以下主路径仍是导航，不改变 Guard。

本规范是 FDE 业务项目的统一研发导航与 Skill 编排约定，随 workflow-governance 分发。阶段标识 D01–D09 用于沟通、导航与接续，不是新增 Guard stage、状态枚举、审批点或项目目录。具体门禁、授权、证据和专业合同以现有权威规则为准；冲突时不得以本导航降低门槛。

## 1. 标准主路径

```mermaid
flowchart TD
  D01["D01 项目初始化 / 接手"] --> D02["D02 业务理解与需求分析"]
  D02 --> D03["D03 产品设计与体验验证（按需）"]
  D02 --> D04["D04 正式产品合同"]
  D03 --> D04
  D04 --> D05["D05 架构与 Feature 拆分"]
  D05 --> D06["D06 Feature 实现准备"]
  D06 --> D07["D07 正式工程开发"]
  D07 --> D08["D08 验收与交付"]
  D08 --> D09["D09 持续迭代"]
  D09 -. 最小影响回溯 .-> D02
  D09 -. 最小影响回溯 .-> D04
  D09 -. 局部功能 / 缺陷 .-> D06
```

图示表达典型交接，不是所有入边都必需。D03 不适用时直接 D02→D04；存量项目从实际有效成果及本轮目标进入。D05 内 Architecture 与业务 Map/Spec 可依契约交错；D06–D08 按 Feature 必要依赖循环，独立 Feature 可先行。D09 可发生于原型、开发或交付前后，不要求先交付。治理、质量、上下文恢复贯穿各阶段。

| 阶段 | 目标 | 主责 Skill（按适用范围） | 关键交接 |
|---|---|---|---|
| D01 | 建立工作区或接手 | build-fde-project / understand-existing-system | 真实项目根、Raw、骨架或现状索引、授权范围 |
| D02 | 理解业务并对齐需求 | prepare-requirement-materials → understand-business（必要时） → normalize-project-requirements → review-project-requirements（按需） | 有效来源、需求索引、痛点/功能/效果、未决项 |
| D03 | 体验对齐 | build-frontend-prototype；按需 page-design-workshop、personal-aesthetic-model | 已选设计、可操作模拟、验看及冻结证据 |
| D04 | 正式产品合同 | product-prd；适用时并行 product-ui-ux；product-spec | confirmed PRD、适用 UI/UX、confirmed PSC |
| D05 | 项目架构及功能边界 | product-architecture、feature-spec-planning | confirmed Architecture、Map、Feature Spec |
| D06 | 收敛实现方案与任务 | feature-implementation-discussion（必要时）、feature-spec-planning、project-evals | 真实依赖及技术证据、Plan/Tasks、Evals 定义、ready 候选 |
| D07 | 实现授权范围 | build-fde-project（正式实现编排）、project-evals；存量变更 maintain-project | 实际代码、绑定与执行证据、整改回归 |
| D08 | 验收与交接 | project-evals、deliver-project（需要专门交付时） | 实际独立/组合验收、范围、可运行交接材料 |
| D09 | 影响分析与增量改进 | maintain-project；按影响返回相关 Skill | 变更依据、受影响合同/实现/证据、最窄回归 |

## 2. 每次执行的路由规则

1. 读取实际 AGENTS、Git 根/分支/HEAD/工作区、已安装 Skill 及项目权威索引；确认本轮目标、性质（Explore/Draft/Formal）、权限、现有成果和未决项。
2. 参考 [阶段合同](stage-contracts.md) 选择本轮 D 标识及专业 Skill；列全本次目标必要事项、依赖及适用证据，区分已满足、待补、阻塞、不适用。已有有效成果直接继承；不能因状态标签、目录或聊天摘要推定完成。
3. 按 [Skill 映射](skill-mapping.md) 选择专项能力；缺少可选 Skill 不阻塞独立事项，缺必要检查或证据不自动放行。按实际依赖允许独立并行、条件并行与必要串行，保留 Feature DAG。
4. 执行 [阶段准入](stage-admission.md) 及 [正式 Guard](guard.md) 的适用检查，保留独立授权；保护路径、真实受信证明和实际业务验收不变。先完成当前授权目标未闭环必要事项，不能因“继续”直接跳阶段。
5. 按 [关键节点通知](execution-transparency.md) 告知当前目标、依据、下一环节和用户是否需行动；已授权且准入则继续，不等待重复确认。按 [持续执行](execution-continuity.md) 处理局部失败、整改、回归与退出复核；宿主限制按 [执行环境](execution-routing-feedback.md) 接续。
6. 在现有权威记录保存成果及真实证据。切换、变更或退出时复核本轮全部目标，报告当前阶段/目标、已达证据、阻塞与下一项；不新建平行状态库或强制项目流程文件。

## 3. 适用性与变更

主路径是默认参考而非全项目强制瀑布；允许充分 Raw 直接规范化、已确认需求直接 PRD、无界面项目跳过原型/UI、正式合同已有效的存量项目直接核查 Feature 准入。正式实现不得省略真实必要依赖、合同和验收。技术失败或事实变化只回溯最小权威源及受影响依赖，保持独立已准入工作。具体示例见 [场景路径](workflow-scenarios.md)。

专业 Skill 仍是专业步骤及产物事实源；[治理合同](governance.md) 和实际项目保护规则仍为治理权威。此导航不部署调度器、不改变 Guard、CI、信任根、原型冻结或项目分发授权。
