---
name: build-fde-project
description: 面向 FDE 项目交付，从零创建采用标准骨架的产品项目：先准备外层工作目录的 Raw 原始资料区，再创建同级的大驼峰项目并初始化标准目录，依次落盘已确认的 PRD、Product Spec、Feature Map 和逐 Feature spec/plan/tasks，最后实现并验证用户授权的 Feature。用于空目录或尚无实质产品源码的新项目；不用于已有源码现代化、只逆向补文档或尚未准备落盘的想法讨论。
---

# FDE 项目构建与交付

## 跨 Skill 治理衔接

2.0 默认按 [引导式研发](../workflow-governance/references/guided-development.md) 解释自然语言意图、恢复授权目标及节点合同，主动执行就绪事项；新 AGENTS 模板内置公共入口，存量项目按授权增量迁移。不得由仅初始化请求自动扩大范围。

正式新建/接手先检查独立客户端及实际宿主的 [Skill 版本准入](../workflow-governance/references/skill-version-governance.md)；已安装 Agent 缓存须真实重新发现；无本地 checkout 的独立任务采用该协议的可验证远端主动读取路线，不用旧 Skill 内规则冒充独立前置门禁，不以宿主名称或无关设备阻塞任务。

新建、接手及正式研发编排先按同级 workflow-governance 的 [FDE 标准研发流程](../workflow-governance/references/FDE-DEVELOPMENT-WORKFLOW.md) 定位本轮目标与实际依赖；下述初始化及正式实现仍为本 Skill 的专业规则。仅初始化不自动启动后续研发；不新增阶段或审批。

**关键节点主动通知：**遵守 [关键节点通知与执行透明度协议](../workflow-governance/references/execution-transparency.md)。进入已获准的关键工程环节、首次依赖已确认技术/产品合同、形成可运行成果及验证结果时主动通知；普通 Task、提交与整改合并进度，不增加审批点。 必要独立审批保持原规则；无需确认的通知不结束执行，未安装参考仍遵守通知与权限边界。

**持续执行与停止复核：**遵守 [阶段持续执行协议](../workflow-governance/references/execution-continuity.md)。每个已授权 Feature 实现、适用测试、修复及验收证据闭环后继续其他就绪授权 Feature；不得因骨架、一个 Task 或一个 PR 完成就请求继续。准备与正式实现的独立必要门槛仍逐项核对。 只有合法停止原因才结束当前授权目标；实际中断保留最小可恢复交接，不新增人工确认节点。未安装参考时仍遵守上述连续执行及原有授权/证据规则。

应用 [共享治理合同](../workflow-governance/references/governance.md)。初始化不等于正式准入；原型/探针/集成实验可获准隔离探索，进入正式工程时逐项评估复用、合同、架构、安全、Mock 清理及实际验证。正式方案讨论前 guard prepare-feature，写正式实现前 guard start-feature，完成候选验收用 accept-feature；仅在真实权限及当前必要门槛成立时推进。保留已有 PRD/PSC/Feature/Evals 校验器和独立业务验收；status 可恢复当前范围、缺口及版本。

如果同级 workflow-governance 尚未安装，仍按现有本 Skill 的授权、确认及证据规则执行；不得把缺失检查器当作自动放行。正式自动门禁配置存在时必须按 [guard 使用规则](../workflow-governance/references/guard.md) 执行。

初始化或接续前按 [阶段准入协议](../workflow-governance/references/stage-admission.md) 恢复真实目标、依赖、授权及证据；初始化 AGENTS 模板包含强制触发，存量项目增量合并有效条款。没有必要早期依赖不强制补建，已存在必要依赖不能以已有正式草稿自动跳过。

把标准骨架、产品合同和 Feature 规格作为首次产品代码之前的必要准备，然后继续实现用户已经授权的
Feature。文档初始化不是完成信号。

## 路由边界

以下“目标”指实际开发的项目目录。外层工作目录已有客户原件、文档或 Skills，不影响在其中新建独立开发项目。

- 目标没有实质产品源码，用户准备从零落盘或开发：使用本 Skill。
- 目标已有可运行源码、manifest、页面、API 或历史数据：在同一项目按 `$maintain-project` 处理本次迭代；不重新初始化。
- 用户只要求从想法形成 PRD，尚未要求初始化或开发：使用 `$product-prd`。
- 用户已有 confirmed PRD，只要求冻结项目总行为合同：使用 `$product-spec`。
- 用户只要求项目级架构讨论、选型或可行性审查：使用 `$product-architecture`（同级可用时），不启动项目初始化或 Feature 实施。
- 用户已有 confirmed PRD 与 Product Spec，只要求拆 Feature 文档：使用 `$feature-spec-planning`。
- 只根据已有源码补建文档：按项目已有的文档维护约定处理，不运行初始化流程。

## 先准备外层原始资料区

先区分两个路径，再进行任何写操作：

- **外层工作目录**：用户明确指定的工作目录；未指定时使用当前工作目录。
- **开发项目目录**：外层工作目录下的独立 PascalCase 子目录。仅当用户明确将某个路径指定为“开发项目目录/项目根目录”，或明确要求在该路径直接开发时，才以该路径为项目根、其父目录为外层工作目录。
- “当前目录”“在这里初始化”、目录名符合 PascalCase、已有 Git、Skills、资料或数据准备环境，都不能作为用户已指定开发项目根目录的依据。不得因此把外层工作目录改为当前目录的父目录。
- 复用已确认的项目名；没有可用名称时，只询问内层项目名，不从外层目录名推断。展示本次解析出的外层工作目录、开发项目目录和 Raw 目录的绝对路径；路径与名称已明确时直接继续，无需额外审批。

原始资料区与开发项目同级：

```text
<工作目录>/
├── Raw/          # 客户原始资料
├── .agents/skills/
└── AgenticRAG/   # 大驼峰命名的开发项目
```

第一项写操作是在外层准备原始资料目录，已有内容保持原样：

```bash
mkdir -p "<工作目录>/Raw"
```

告知用户将客户原始资料放入该位置，再引导确定大驼峰项目名及下列最小输入；当前对话已明确的信息直接复用。
原件保留在 `Raw/`，不自动搬动其他位置的客户资料；项目代码和派生文档写入独立开发项目。

开发项目一旦明确，后续需求整理、看板、原型设计和体验原型的 `docs/01_*`～`docs/04_*` 默认相对于该开发项目根目录；用户或适用项目指令明确约定其他产物归属时遵循该约定。调用同级 Skills 时分别传递实际开发项目根目录、产物归属根目录和 Skills 位置；Skills 或 Raw 位于外层本身不改变产物归属，不另建同用途产物。已有单层产物只有用户要求迁移时才移动，并同步来源链接、项目入口、生成配置及预览服务，不保留第二份当前版本。

## 开发项目的最小输入

初始化开发项目之前至少确认：

- 符合 PascalCase 的项目根目录名；
- 正式对外产品名；
- 一句话产品定位；
- 唯一目标目录以及本次是规划、开发某些 Feature，还是完整开发。

用户仅要求“初始化”时，本次范围止于 Raw 和标准骨架，报告草稿状态后停止；不自动展开需求访谈、Feature 或产品实现。

目标用户、旅程、范围、技术路线等由后续 PRD/Architecture 流程收敛。只有缺失信息会实质改变写入目标、
产品行为或不可逆范围时才询问，不为填模板重复访谈。

## 在开发项目内初始化标准骨架

先从实际加载的 `SKILL.md` 定位本 Skill 目录，记为 `<SKILL_DIR>`。确认同级 `$product-prd`、
`$product-spec`、`$feature-spec-planning` 和 `$project-evals` 均存在，再运行：

```bash
python3 "<SKILL_DIR>/scripts/init_project.py" \
  "<工作目录>/AgenticRAG" \
  --public-name "<正式产品名>" \
  --summary "<一句话产品定位>"
```

调用前核对脚本目标与上文展示的开发项目绝对路径一致。脚本的目标是 `Raw/` 同级的大驼峰开发项目，不是外层工作目录或 `Raw/`；不能仅因脚本接受某路径，就将其视为用户已确认的项目根目录。脚本在写入开发项目前校验目录名、共享模板、目标路径类型与边界；路径冲突先报错，只创建缺失内容，不覆盖已有文件。它创建：

```text
<project>/
├── frontend/
├── backend/
├── docs/
│   ├── PRD.md
│   ├── specs/product-spec.md
│   ├── specs/feature-map.md
│   ├── architecture/architecture.md
│   └── verification/
├── README.md
├── AGENTS.md
└── CLAUDE.md
```

Feature 目录由 `$feature-spec-planning` 在 Map 明确后创建。不在开工时创建最终交付目录。

## 初始化后的产品合同

### 1. PRD

使用同级 `$product-prd` 把对话和已确认材料写入 `docs/PRD.md`：

- 当前输入足以确定用户、核心旅程、范围、需求、NFR 和验收时，可在同一任务确认并继续；
- 存在会改变产品行为的缺口时，保留 `draft`，只向用户呈报这些决定，未确认前不写产品代码；
- confirmed 后运行其 `validate_prd.py --require-confirmed`。

### UI/UX 规范（适用项目按需，与 PRD 并行）

项目已有经确认的体验原型、设计记录且需要正式前端设计合同、同级 $product-ui-ux 可用时，复用该 Skill 提炼唯一 UI/UX 规范，默认 `docs/design/ui-ux.md`。可与 PRD 并行，不重建原型；对齐已有产品验收与设计规则后供总 Spec 引用。既有有效规范直接继承；未要求额外规范或无界面时不新增阻塞门槛。

### 2. Product Spec

使用同级 `$product-spec`，把 confirmed PRD 转成 `docs/specs/product-spec.md`：

- 定义跨 Feature 的对象、状态机、不变量、共享交互/事件、安全恢复、兼容与总体验收；
- 使用稳定 `PSC-NNN`，覆盖全部 PRD REQ/NFR/AC；
- 不重复 Feature 细节，不选择技术栈；
- confirmed 后运行其 `validate_product_spec.py --require-confirmed`。

### 3. Architecture

基于 confirmed PRD、Product Spec、已有 UI/UX 规范（若有）、实际环境与历史验证，使用同级 `$product-architecture`（可用时）收敛项目级技术路线、系统职责、外部服务、持久化、安全和部署边界，执行真正影响全局路线的最小必要可行性验证；优先复用已有证据，首选失败时在约束内验证替代，不提前设计局部 Feature。缺少该 Skill 时按同样边界自主审查。架构级必要假设或重大取舍未闭环时保持 draft，不冻结受影响的 Plan/Tasks。既有有效架构直接核对复用，不要求重建。Feature Map/Spec 可按业务独立梳理或交错推进，不猜局部实现。

### 4. Feature Map 与 Feature Spec

使用同级 `$feature-spec-planning`：

1. 从 confirmed PRD 与 Product Spec 生成并确认 `docs/specs/feature-map.md`；
2. 每个 Feature 同时承接来源 REQ/NFR 与 PSC；
3. 为每个 Feature 创建目录并先写清 `spec.md` 的行为、边界、状态和 AC；
4. 此时不根据空目录猜实现文件、框架或数据流，Plan/Tasks 可保持 draft。

Feature AC 明确后使用 `$project-evals` 设计本次 `evals/FNNN.json`，先确定测试输入、动作与预期；
检查入口可暂未绑定。跨 Feature 门槛按总 Spec 设计 product 套件，注明依赖和验收时机。
`evals/` 在实际有用例时创建，不由初始化脚本预填假业务样例。

确认意味着用户批准了实际语义，不要求用户说特定口令。当前请求已经明确给出并授权的范围无需再次确认。

### 5. Plan 与 Tasks

1. 核对 Architecture 已确认及必要架构级证据适用性；如 Feature 边界或实际验证反证全局路线，回 `$product-architecture` 最小重审，不在局部 Plan 私自改写全局架构。同步 AGENTS 必要全局约束，不重开未受影响项。
2. 完整实现方案讨论或关键技术假设未收敛时，衔接同级 `$feature-implementation-discussion`（可用时），只解决真正影响选型与重大风险的最小前置验证；普通实施测试保留在正式 Task，不预写一遍业务功能。回到 `$feature-spec-planning`，基于 Architecture 完成本次授权 Feature 的 `plan.md` 与 `tasks.md`。不按前端、后端或集成车道拆 Task，不使用 FE/BE/INT 标签；运行 `validate_feature_specs.py --feature FNNN --require-ready`，多个 Feature 重复传入 `--feature`。其余 Feature 可保留 draft 或延期状态。
3. 本次包含业务前端时，在写页面代码前完成下方“首次前端实现前”的设计；即使已有 API、选择了组件库或未单独制作原型，也不能跳过。
4. 在 `frontend/`、`backend/` 中创建项目真正需要的框架、manifest、入口、测试和配置。由 `$project-evals`
   复用或补齐本次行为检查，绑定用例；只在真实入口与输入存在后要求 `--require-bound` 通过。
5. 只实现用户点名或本次明确授权的 Feature；按 `tasks.md` 依赖执行，一个 Task 可跨页面、服务、数据和测试。
   实施中发现核心方案失效或继续实施可能带来重大不可接受风险时，强制暂停受影响任务，按 [技术方案失效与恢复](../feature-implementation-discussion/references/technical-failure-recovery.md) 重新探查、处置阻塞、增量规划及复验后恢复；独立授权任务继续。普通缺陷直接修复；任何阶段发现需求、设计、架构、依赖或验收反证时，同一参考 §5–6 适用，不静默覆盖前序合同。若同级 Skill 未安装，仍按上述原则保持阻塞，不绕过产品合同或开工门槛。
6. 通过 `$project-evals` 执行本次必要用例，记录真实结果、运行条件和未验证项；只有完成证据和最窄验证
   真实通过后才勾选 Task。Feature 完成后将 Map 行与 tasks 状态改为 `completed`，
   运行 `validate_feature_specs.py --feature FNNN --require-complete`。
7. 从真实 manifest 和脚本回填 README 与 AGENTS 中的命令，不凭经验编造。
8. 把验收结果写入 `docs/verification/`；完整交付还需执行本次范围内跨 Feature 的产品门槛。日志等运行
   产物先配置忽略规则，不把结构校验冒充验收。完成授权范围后停止，不自动实现下一个 Feature。

### 首次前端实现前

缺少适用视觉方向或新产品首次设计时，可按需调用同级 [personal-aesthetic-model](../personal-aesthetic-model/SKILL.md) 提供候选审美策略，优先继承已有已确认 UI/UX 规范；不提前开展无关类别研究，不额外建立原型、审批或正式门禁。缺个人模型时由专业设计判断继续，受影响视觉方向按既有确认规则处理，独立已准入功能继续。

把界面设计作为首次实现的一部分，不等用户指出“看不懂、像说明页、点进去找不到”后才补。使用项目已有的前端设计文档或相关 Feature Plan，简记下列决定即可，不另设审批关卡：

- **业务语言**：从来源资料/主数据核对主要对象名称和状态含义。有名称时不能只用设备代号、字段键或运行 ID 作标题；用户日常使用的订单号等业务编号保留。名称不足标为待核实，模拟名称不冒充事实；按钮用语与实际动作、结果一致。
- **页面结构**：先确定用户任务、主工作区、对象上下文、辅助信息及适合记录规模的浏览方式。不要照搬接口/Feature 划菜单，也不要用大标题、说明文字和卡片纵向堆叠替代应用设计。
- **详情与导航**：按实际任务选择页签、分栏或展开；不强制每页分签。明确主要入口 → 对象/页面/页签 → 可见结果 → 返回位置；同一对象的名称和状态在直接相关入口一致，保存后可找到结果。
- **验看**：把本次关键路径交给 `$project-evals`，检查来源名称、按钮落点、返回上下文和目标视口中的实际操作；不能仅以编译成功或页面有这些文字判断完成。

同级 `build-frontend-prototype` 可用时，读取并应用其中的 [应用产品设计方法](../build-frontend-prototype/references/product-design.md)。这里复用设计方法，不启动额外原型工程，也不将原型的模拟实现用于替代正式功能。独立分发未包含该 Skill 时，直接执行以上要求；无需为此安装额外设计工具。

重大 UI 方向影响本次产品决定且尚未明确时，先讨论具体差异；用户需要可点击原型辅助对齐时，可使用
现有 `$build-frontend-prototype`，不把额外制作原型设为默认开发前提。

## 项目交付

完成当前授权范围后，交付项目源码、必要配置和文档。README 提供已验证的安装、启动、测试与构建命令，
`docs/verification/` 记录验收结果、未验证项、外部依赖和已知限制；未定义的命令如实标注，不编造。

项目交付不默认附加培训或推广材料、演示截图或视频，也不为这些额外材料创建目录。开发验收所需的界面截图仍可作为验证证据。

## 不可覆盖的项目合同

- 项目根使用 PascalCase，只允许英文字母和数字且以大写字母开头。
- 用户可见名称使用已确认的对外产品名；内部仓库名和临时代号不进入界面。
- 不默认向最终用户显示“演示模式”“Mock”“测试版”等内部研发阶段标签；只有产品规格明确要求用户告知时才展示。
- 使用用户任务、业务对象、动作和可观察状态命名，避免包装性黑话。
- 不读取、回显或提交真实凭证；不调用计费服务、不写外部系统、不部署，除非用户明确授权。
- 初始化报告中的 `kept_files` 属于用户已有资产；读取并增量合并，不覆盖。
- PRD、Product Spec、Feature Map、Spec、Plan、Tasks、Architecture、实现和验证证据保持同一需求 ID、PSC 与验收语义。

## 完成标准

- 外层 `Raw/` 与大驼峰开发项目同级，客户原件与项目产物分开存放；
- 标准骨架在首次产品代码之前建立；
- `docs/PRD.md`、`product-spec.md`、Architecture 与 `feature-map.md` confirmed，授权 Feature 三件套通过 ready 校验；
- 授权 Feature 的 Task 有真实完成证据并通过 complete 校验；
- README 与 AGENTS 命令对应真实脚本；
- 本次包含前端时，业务名称有来源，页面结构与详情落点有设计依据，必要界面路径有真实验看结果；
- 未把目录初始化、文档落盘或部分 Feature 完成误报为整个产品或项目交付完成。

## 可选的独立工作区管理脚本

`scripts/fde-project.sh` 是保留的独立管理工具，适用于其明确支持的 Ubuntu、HOME 下 `PascalCasePro` 工作区及 GitHub 环境，不是本技能默认初始化入口。它可归档并重置整个工作区、覆盖远程默认分支；普通初始化、Skill 同步、现有项目维护均不得调用其重置流程。仅在用户明确要求独立工作区管理且了解具体影响时，先检查环境和 `--dry-run` 计划，再按脚本要求取得针对目标的明确确认。不得自动输入 RESET 确认或绕过保护；优先使用上述非覆盖式 `init_project.py`。该脚本需独立放在目标工作区外运行，保留原有执行权限。

## 正式初始化与本地 Skills 测试

安装入口：在中央仓库根运行 `bash skills/build-fde-project/scripts/install.sh`。
`fde-project` 默认从 `~/usr_local_project/fde-skills/`（可用 `FDE_SKILLS_SOURCE` 覆盖仓库根目录）校验 origin 为 `Llkwvv/FDE-SKILLS`、远程默认分支、干净工作树及仅快进关系，同步到远程最新提交；任何认证、网络、领先、分叉或完整性错误均停止。只分发该仓库的 `skills/`，不分发中央管理目录。模板统一使用分发快照，不再支持跨源 `FDE_PROJECT_ASSETS`。

`fde-project --local-skills` 允许未提交修改和未推送 commit，跳过远程访问，但仍要求普通 Git 仓库及完整、安全的 Skills 和模板。来源、分支、完整 HEAD、dirty 状态和文件摘要保存在工程 `.agents/skills-source.json`。该模式不提交或推送源仓库。

`--dry-run` 不 fetch、不快进、不创建工程文件、不写远程；正式模式仅只读查询远程，若 HEAD 不一致则报错说明未同步。工程原有 RESET 确认、归档、备份和回滚机制继续适用。已经初始化的工程保持独立副本，不自动更新。
