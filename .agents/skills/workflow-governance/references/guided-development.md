# FDE Guided Development Workflow · 2.0

默认协作方式由“用户指定 Skill、逐次指挥”变为“FDE 表达业务意图，AI 主动编排已获授权的目标”。低提示词依赖（Low-Prompt Dependency）是产品原则，不是自动授予权限。保留 D01–D09、32 个通用 Skill、现有正式 Guard、独立证据/审批及业务事实源；不新增正式阶段、业务状态库、调度服务或人工审批。

## 1. 自然语言入口

| 用户表达示例 | 默认语义（须结合上下文，不是关键词授权） | AI 的第一行动 |
|---|---|---|
| 我有个产品想法，带我做出来 | explore，主动业务探索 | 读取已有成果/资料，识别目标、必要决策，选择合法最小下一项 |
| 下一步怎么做 / 接下来呢 | guide，当前目标引导 | 恢复真实状态与授权；已有授权且必要事项就绪，直接执行；新范围只建议 |
| 继续 | resume | 恢复当前授权目标的全部未闭环必要事项，不自动换阶段 |
| 可以 / 按你的建议来 | confirm | 从相邻真实对话核实精确确认对象、版本、范围及主体；不明确则仅核实/询问最小决定 |
| 带我审阅 | review | 找到实际规定成果与可用入口；已获授权的准备/生成直接执行，必要决策集中展示 |
| 感觉不对 / 修改这里 | feedback | 定位受影响范围，客观整改按已有授权继续，重大业务取舍先决策 |
| 做完了吗 / 只说明下一步 / 不要修改 | status / advice | 真实只读核查、报告；不扩大操作 |
| 暂停 / 停止 | pause | 停止新执行；保存获准接续依据，不调度 |

优先实际语义与当前授权；“可以”只有确认对象明确且真实授权主体适用才生效；“下一步”不是新写入、跨仓库合并、部署或正式审批授权。已有受权目标内也不要求用户重复“继续”。只读/暂停/局部明确范围优先；用户问题可与已获准执行并存，但不得在明确只咨询时擅自实施。已有效的上游决定直接继承，不重做需求讨论。

## 2. 执行合同与动态路由

[execution-contract.json](execution-contract.json) 是各阶段专业节点、条件依赖、输出、检查、责任与不默认产物的统一机器可读导航。专业 Skill 仍决定确切格式、实际路径、条件和完成标准；[阶段合同](stage-contracts.md)、[阶段准入](stage-admission.md)、[Guard](guard.md) 和真实项目保护规则优先。Dxx.xxx 仅为编排节点，不是 Guard stage。各专业/专项 Skill 仍按 [32 项映射](skill-mapping.md) 选择，工作坊、PAM、数据处理、RAG/Agent/本体等按需调用；不硬排所有 Skill，不重建 Feature DAG。

完整阶段从真实目标建立全部该阶段节点清单；局部目标可只激活授权范围内节点，但仍显式记录其余节点不适用依据（不是完成）。条件节点不是默认遗漏：按真实输入与用户意图明确适用性；已完成有效成果使用 done 及实际证据；直接充分 Raw/已确认需求、无 UI、无需专门交付等仍可合法裁剪。D01 新建/接手至少有实际对应入口；完整 D02 的看板在用户要求审阅、已有看板或后续确实依赖时必须选中，不能以“按需”逃避。若仅规范化，选 local；无看板需求可有真实依据不适用，不虚构业务理解或额外审批。

1. 恢复 Git 根、实际开发/产物根、HEAD、授权、权威索引及现有证据；前置实测当前目标所需读取、写入、运行时、模板/生成器、视觉检查等能力；区分 verified/unavailable/unknown。缺能力先合理尝试合法替代，不默认另造产物。
2. 使用 `guided_workflow.py route` 或 `fde-skills guide --project <Git根> route --artifact-root <相对路径>` 从 stdin 读取临时投影；所有阶段节点须出现，stage 模式 core 不得 not-applicable；local 模式仍说明省略依据。投影包含 intent（guide/resume/confirm/review/feedback/explore/status/advice/pause）、scope_evidence、objective、stage、mode、capabilities、nodes，每节点 state（pending/done/blocked/not-applicable）、authority（authorized/unknown/denied）、依据及适用 blocker。confirm 另需 confirmation_ref；状态不能自动授予授权。
3. route 复用现有依赖评估器，给出 CONTINUE / PROBE / AUTHORITY_CHECK / USER_ACTION / WAIT / ADVICE / PAUSED / CHECK_EXIT；只有既有真实授权、依赖和能力均满足才列 AI ready。需要用户审阅的节点，仅在真实产物就绪后提示；独立 AI 就绪项优先，未知能力先探测，权限未知先核查实际授权而非立刻询问。每次真实执行后重新投影，维持原完整目标基线；有原连续执行基线时将原 projection 作为 baseline 传给 route，复用原依赖/任务不可静默消失检查。跨阶段及多 Feature 实际依赖仍由原持续执行和 Guard 管理。
4. 完整目标的原 `--exit-check` 和 `--final-report-check` 保持必需；以原任务基线、真实专业验证及适用 Guard 核对，不把 route 建议当机器放行。实际运行不以最终答复为停止点。没有执行环境，按合同等价核验并给明确未执行项/恢复入口。

投影示例（仅示意，不能当授权；完整 D02 节点见 JSON）：

```json
{
  "schema": 1, "objective": "更新现有需求并生成正式看板", "stage": "D02",
  "mode": "stage", "intent": "guide", "scope_evidence": "实际请求和授权定位",
  "capabilities": {"read":"verified","write":"verified","runtime":"verified"},
  "nodes": {
    "D02.materials":{"state":"not-applicable","authority":"denied","basis":"已有充分来源"},
    "D02.business":{"state":"not-applicable","authority":"denied","basis":"有效业务理解已核对且本轮无实质歧义"},
    "D02.normalize":{"state":"done","authority":"authorized","basis":"实际授权定位","evidence":"实际索引和语义核对"},
    "D02.board":{"state":"pending","authority":"authorized","basis":"实际看板更新授权"},
    "D02.review":{"state":"pending","authority":"authorized","basis":"实际审阅请求"},
    "D02.exit":{"state":"pending","authority":"authorized","basis":"完整阶段目标"}
  }
}
```

not-applicable 只表示该目标不需要，不能绕开实际必要依赖；退出前对照原始目标核实。若已经存在有效业务理解且本轮实际依赖它，标 done 及证据，不以 not-applicable 抹掉依赖。

## 3. 产物纪律：D02 真实问题回归

需求规范化职责是 Markdown、来源索引及必要 AGENTS 背景入口；写入是 Skill 内部操作，不单设“落盘”阶段/审批。已有有效授权时，规范化完成后直接接续适用的 review-project-requirements。该 Skill 负责唯一正式三列看板，使用其 build_board.py、现有模板、数据及原入口；草案如需页面也用同一生成方式，在获准隔离位置复用，不默认新建手写临时 HTML、另一套视觉或双重审阅。用户明确要求独立探索/详细审阅才允许相应隔离产物，不能冒充正式成果。

看板展示/审阅前使用实际标准生成器生成、校验，再按授权做必要视觉验看。现有看板路径优先；默认 artifact root/docs/02_requirement-playground/{board-data.json,index.html}。可用只读实物检查（从实际 Git 根指定产物根；必要时显式现有入口）：

    fde-skills guide --project <Git根> verify-normalization --artifact-root <相对产物根>
    fde-skills guide --project <Git根> verify-board --artifact-root <相对产物根>
    fde-skills guide --project <Git根> verify-d02 --artifact-root <相对产物根> --base <完整基线SHA>

规范化写入后先回读实际文件逐项对照原始来源及确认状态；`verify-normalization` 独立检查实际索引、适用类别及每份 Markdown 的正文（不需要已有看板），`verify-d02` 和 `route` 的 D02.normalize=done 复用同一检查。识别稳定编号标题内仅有编号、来源、纯链接、空白或明确占位的条目；合法短规则与具体未决问题不按字数拒绝。实际看板生成器使用同一结构检查核实可识别的稳定编号引用，未识别的自由文本/非 Markdown 定位仍须实读。`--expected-category` 可重复指定实际必需类别；route 投影可用 `expected_categories`。机器不证明语义覆盖、来源真实性或业务批准，不能以 MATCH 跳过原退出复核。

verify-board 在临时目录运行可信已安装的专业生成器，以实际 source SHA-256 检查和重生成内容一致性检测手写/过期页面；不写业务文件。route 中 D02.board=done 自动执行该检查；失败不得继续要求正式看板审阅。verify-d02 另检查现有需求索引、实际来源适用类别的 Markdown，以及显式基线到实际工作区的 D02-only 变更范围；依 normalize-project-requirements 的 material-format.md，没有来源的类别不创建空目录，不要求三类齐全。至少存在一类非空正文，索引中可识别的普通相对 Markdown 文档链接必须指向实际非空文件；从选定来源清单核对类别，可重复传入 `--expected-category 客户需求`（仅实际有来源的类别，其他类别同理）检查真实遗漏。返回 present、expected_from_index_or_inventory、unrepresented，未出现类别不等于机器证明无来源。自由文本索引、非常规链接及完整来源/语义覆盖仍按专业规则实审，不得以结构 MATCH 冒充阶段 PASS，不补造占位资料。额外 HTML、业务代码或无关写入报告阻塞，不将此范围审计用于混合合法工作区。源资料须在实际 Git 根内，超出根需专业人工核对/合法环境，不绕开。非标准产物路径显式指定并核实权威入口（已有标准看板不能被另一路径替换；非标准规范化索引在 route 投影中使用 normalization_index）。验看、稳定 ID 的实际语义覆盖、业务确认及 Guard 不由字节一致性替代。单独要求看板且已有充分来源无需强制补造规范化文件，用 verify-board 而非完整 verify-d02。

## 4. 存量项目入口与宿主

[guided-entry.md](guided-entry.md) 是唯一公共 AGENTS 引导块。新项目模板内置；存量项目从真实开发根选择有效 AGENTS.md 或 AGENTS.override.md，先预演再经项目授权更新：

    fde-skills guide --project <Git根> migrate-agents --agents <相对有效指令文件>
    fde-skills guide --project <Git根> migrate-agents --agents <相对有效指令文件> --apply
    fde-skills guide --project <Git根> check-agents --agents <相对有效指令文件>

只增量插入公共块及替换已知会误导全局停止的单一旧句；其余项目内容逐字保留，不覆盖未知改动的已有块，不新增虚构路径、提交或推送。缺文件需依据真实项目规范创建/选择入口，不自动猜。迁移不是普通 pull 的附带写入，业务仓库 PR 合并仍单独授权。严格无范围客户端 `fde-skills run --path <实际开发根> -- codex` 在版本准入后、启动前核对该目录的有效指令公共块，旧入口提示迁移；2.2 普通范围任务使用 `run --task <节点>` 读取真实有效指令，不因公共块尚未迁移而自动阻断；从实际 Git 根启动须有实际根入口，内层项目指定真实路径。该变更是 2.0 的兼容迁移边界。ensure/verify 保留版本检查语义，历史命令不移除。宿主自己的覆盖指令/缓存和实际加载还需真实验证，其他未接入宿主不能宣称不可绕过。

## 5. 回归与证据

中央 CI 验证九阶段节点完整性、自然语言意图归一后的路由、无新授权时只读/核查、依赖、环境缺口、真实 board 生成和比对、额外 HTML/无关改动、旧 AGENTS 增量迁移、真实子进程启动前检查；这不是对自然语言模型的实际理解或宿主自动接续证明。真实 Agent 试运行必须记录用户原始简短指令、实际 Skill 加载/工具调用、产物差异、真实审批及连续执行轨迹（包括失败替代和停止依据）；优先选取需求规范化→正式看板的存量项目案例，按项目授权运行，不复制客户数据到中央。无法取得真实宿主时报告未验证和具体接续入口。未改变正式 Guard、信任根、阶段独立审核或业务仓库自动合并授权。

## 6. Task admission and isolated draft routing (2.2)

Use the existing execution contract and continuity projection; no new stage or task store. `host_context` replaces generic read/write/runtime flags for task-aware routes. The original schema-1 checkout projection remains compatible and advisory. Verify current protected policy and approved project-compatible snapshot once per routing pass; deduplicate needed Skill content checks within that pass. Separate full distribution/audit from actual task dependencies. Missing capability only blocks its dependent task; unknown remains a probe. No independent work is removed because another task needs review, upgrade, or a different workspace. `remote-route` without local checkout uses the same router, authenticates observable authority facts via existing gh API; other connectors can make the equivalent actual reads. It does not sign, merge or attest model attention.

Host context (observations, not authority):
- schema:1, session_ref, loading:active-read; locations central_local/project_local/central_remote/project_remote as CURRENT/STALE/UNKNOWN (audit only).
- central: commit, current_commit, root_tree, skills_tree, source_ref, ci {head_sha,event:push,conclusion:success,source_ref}, trees as observed Git tree OID -> direct {name:{mode,sha}}. Current main execution-contract.json supplies the compatibility/revocation policy via actual provider read, never from task JSON.
- project: project_id, base, head, current_base, base_root_tree, root_tree, ruleset, artifact_root, source_ref, trees, agents (effective AGENTS/override paths -> {sha,content_b64,read_ref}). Include all actual tree entries traversed for artifact root, Skills, and each affected output. A planned new directory inherits real ancestors; links or candidate instruction changes cannot establish authority. Independent extra Skill assets are not required for unrelated tasks.
- loads: required Skill -> {commit,session_ref,usage_ref,files}; each relative regular/executable file -> {mode,sha,content_b64,read_ref}. Actual Git bytes and complete tree match required; consume needed professional references. Additional skill_dependencies are additive, not substitutes.
- capabilities: actual task probes with {state:verified/unavailable/unknown,source_ref}. Contract host_routes are alternatives of required capability sets, not fixed host names. Distinguish workspace_read/write, github_read/write, git_objects, isolated_write, artifact_materialize, script_execute, generator, build_test, browser_visual, database, trusted_check_read, authority_read and dispatch. No global client requirement for remote tasks. Never invent tool or launch receipts.
- Formal/ordinary protected work keeps stage_access {project_id,base,head,ruleset,status,source_ref}, applicable Guard and exact admission_observations. Actual allowed output_paths must match protected base policy; the advisory result does not replace the independent gate. Candidate changes or revoked evidence require targeted revalidation.
- For existing D04 document preparation, set mode:draft, with complete node inventory, actual authorization and explicit per-node output_paths in an independently authorized isolated route. The same formal stage_access may be denied/waiting: draft routes use actual protected base policy rather than require formal approval or trusted-check capability. An isolated scratch copy needs isolated_write, not project Git write. Only regular Markdown preparation under the approved isolated route; no state/AGENTS/control/frozen paths, symlink ancestors, unauthorized candidate changes or formal promotion. D04.psc preparation may record shared-contract questions and traceability from draft inputs; formal PSC still requires confirmed PRD and the professional validator/Guard. CHECK_DRAFT is not CHECK_EXIT, formal PASS or stage completion. The continuity objective is namespaced [DRAFT] so draft completion cannot replace the formal baseline. Preserve the original formal tasks and independent approval blocker separately using the existing continuity model; no new approvals for draft work. Formal promotion requires actual complete inputs and current authorized candidate.
- D02 done still requires actual materialized generator/normalization evidence; no hand-written board substitutes. Across runs reuse independent receipts only if their existing signed scope and inputs remain valid; do not re-run unchanged unrelated checks, but never skip necessary real build, generator or semantic verification.

Run trusted code: `python3 <SKILLS>/workflow-governance/scripts/guided_workflow.py remote-route --artifact-root <actual relative root> < projection.json`. The live authority collector checks current/pinned central commits and push CI, actual protected project base/head and rule fingerprint, and candidate diff. It is read-only and scoped to the existing hosted-state/main path; unsupported project adapters require equivalent authenticated verification, not fabricated observations. Tool capability and actual session consumption are still caller observations, not independent proof. No universal host-proof service, background dispatch or automatic business deployment is required. When CLI cannot run, report actual equivalent evidence and distinguish partial verification from real route execution.


## 7. 主动阻塞解除与正式目标恢复（2.2.1）

`interventions` 与 `next_ai` 并存：先向用户展示确实必要的人工操作，同时实际推进可自行解决事项。对于受保护 GitHub 原生审批，读取真实 PR base/head、protected main、指定 App 的当前 required check 与指定 workflow 的真实 waiting run；运行 `python3 <workflow-governance>/scripts/blocker_resolution.py --repo <owner/repo> --pr <number> --app-id <可信配置ID> --workflow-id <可信配置ID>`。USER_ACTION 返回实际入口与明确操作；RECHECK/REMEDIATE 是 Agent 的下一任务而非让用户盲批。重复等待 run 不代表多个业务决定。不得从聊天确认、旧 head、候选代码或非可信检查推断审批。批准后重新读取真实决定、required check 与当前保护状态，重新生成原 formal projection（保留原 baseline、已完成证据；仅将真实已解除的 blocker 回到 pending），继续必要任务。没有后台运行不宣称自动接续已启动。

正式阶段的已授权草稿编辑与成果独立确认是两种行为；实际依赖与保护路由已满足时直接在正式路径工作，不能新造审批。若保护路由仍 deny，立即定位必要控制面修复及其独立批准；不擅改 deny、冻结证据或规则集。隔离草案只为并行准备，不是正式目标的替代；保留正式基线与 blocker，CHECK_DRAFT 不得作为正式完成或停止理由。项目级自动准入需要真实受保护路由适配，中央建议不构成放行。

正式节点已定位阻塞控制 PR 时，可在投影传入 `blocking_review_candidates`，键为受阻节点，值为 `{pr, app_id, workflow_id, scope_ref}`（ID 来自可信配置，scope_ref 来自真实控制差异与阻塞关系）。route 在认证 provider 下主动查找该 PR 的审批请求；只在该节点确实被阻塞时输出 `interventions[].provider_review`，真实 USER_ACTION 才提供用户操作入口；不同控制候选不代替专业候选准入。无法取得 provider 时保持阻塞并要求 Agent 修复观察，不生成虚构链接。

原生 control/formal 候选在提示用户审批前，还必须观察精确候选预检、独立代码审查完成和真实 review threads 已解决；不能把 waiting 环境当作可以批准。多个正式节点依赖同一控制候选时复用一次 provider 查询及一个用户操作（affected_tasks）；其他节点引用同一动作，不重复请求。


## 同一次受保护流转自动准备后续准入（2.2.1）

已有独立批准拓扑的项目，在当前目标真实完成证据进入 protected main 后，Agent 使用 `hosted_stage_gate.py --repo <Git根> --project-id <owner/repo> --base <实际main SHA> --prepare-plan <实际stage-plan.json> --complete <完成目标ID>`（多目标重复 --complete）只读生成同一个 state-only 候选：冻结新完成目标，自动开放本次完成使其全部已声明依赖就绪的后续精确路由；不开放没有预声明拓扑、原先已就绪但保持 deny 或不相关路径。复用真实 Git/Guard 结构检查、既有完成证据和原 transition 检查；CANDIDATE 不是 PASS。Agent 核查并按已授权创建精确状态候选/PR，独立批准仍绑定该候选；合入后下一阶段普通 draft 研发不再额外请求启动审批。不存在预声明拓扑（如历史项目仅到 REVIEW）或路由混合无法精确映射时，主动报告一次必要的独立控制面整改及真实入口；不可自动拓展保护策略。该命令不写文件、签名、合并或放行；实际宿主消费及独立批准另验。


## 启动兼容入口（2.2.2）

先核对实际项目保护状态、中央 main 与可信 push CI，再读取中央任务兼容策略、实际选定的项目 Skill 字节和有效 AGENTS。旧客户端规则仅支配实际调用该客户端的严格启动/审计；远端文档研发在当前任务政策允许且项目真实权限满足时无需本机或全量同步。不得将旧阶段说明当作当前保护状态，不得把未确认草案当正式完成。若旧项目有效 AGENTS 仍硬性锁定宿主或阶段，主动准备最窄独立修复，不擅改保护规则或冻结证据。引导式操作说明放在本文件；Guard 指纹包含 stage-admission.md，非语义变更不得改写其已批准字节。正式规则/校验器变更须独立迁移并核验历史项目，不通过兼容版本标签替换规则指纹。


## 默认技术交付授权（2.2.3）

所有者已授权普通发布、同步、合并自动推进：真实机器检查通过即执行正常合并/发布；不因独立 AI 审查额度、重复人工按钮、无关版本同步或历史讨论阻断已授权技术工作。实际业务确认、语义证明、保护状态与真实测试分开；禁止虚构独立审批或把失败当 PASS。若存量仓库仍实际要求原生人工批准，先用合法一次性迁移消除冗余技术审批，核验实际策略后才宣称自动化。技术交付长期授权不替代产品范围决定，不修改已冻结证据。
