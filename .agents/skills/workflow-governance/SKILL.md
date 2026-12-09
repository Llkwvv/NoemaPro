---
name: workflow-governance
description: 在 FDE 项目跨 Skill 接续、确认正式合同、准备/实施/验收 Feature、交付、变更或升级前，统一核对授权、来源、必要依赖、证据及最小影响；允许合法独立探索，复用各专业 Skill 的事实源与校验器。
---

# FDE Workflow Governance v1.0

**关键节点主动通知：**按 [关键节点通知与执行透明度协议](references/execution-transparency.md) 区分 A（必要决定/独立审批）、B（关键环节切换、重要决定继承、真实关键成果）、C（普通实施与整改）。B 在依赖行动前主动告知实际状态、依据、范围及用户是否需操作，成果形成后及时展示实际入口与版本；已准入则通知后直接继续，既有确认不免通知、不重复审批。C 合并进度；A 保留原门禁及独立工作。真实宿主无中途消息能力按协议补报并注明限制，不冒充已通知/已读/已批准。

这是横切治理入口，不是新的研发阶段，不替代专业 Skill，不生成第二套 PRD、Map、状态库或验收标准。先读项目 AGENTS、实际版本与任务相关权威资料；按需读取 [治理合同](references/governance.md)、[检查器与证据边界](references/guard.md) 和 [升级与回归](references/adoption.md)。

**Skill 版本准入：**正式使用通用 Skill 前由独立客户端/真实宿主预加载入口执行 [全局版本治理](references/skill-version-governance.md)。正常启动使用 `fde-skills run -- <Agent>`，先 ensure/verify 真实快照；未通过不得使用受阻通用 Skill。旧会话已发现时须更新后按宿主能力重新加载；不伪称缓存已变更、远端已同步或未接入宿主强制生效。项目正式 Guard 和授权规则不变。

**统一研发流程导航：**在新项目、接手、完整阶段目标、跨 Skill 路由及变更/恢复时，先按 [FDE Standard Development Workflow](references/FDE-DEVELOPMENT-WORKFLOW.md) 定位本轮 D01–D09 目标、实际依赖及下一项，按需读 [全部 Skill 映射](references/skill-mapping.md)、[阶段合同](references/stage-contracts.md) 与 [场景路径](references/workflow-scenarios.md)。这些标识仅供导航，不是新增 Guard 阶段或固定串行审批；专业合同、实际授权及现有准入优先。局部任务按影响定位，不强制重跑全链。

**强制接续与阶段准入：**每次恢复、继续、切换阶段、宣告完成或依赖/授权变化先按 [阶段准入协议](references/stage-admission.md) 核对实际目标、必要依赖、完成证据和未决事项，再调用专业 Skill；存在适用的阶段依赖时使用 guard resume/stage-check/阶段影响。未闭环的当前工作优先；不得因下游文件存在或用户说“继续”自动推进。没有适配器或检查器不能自动放行，合法独立工作照常。

**强制持续执行与停止复核：**凡已授权实施、整改、验证或完整阶段目标，按 [阶段持续执行协议](references/execution-continuity.md) 在当前实际授权内持续完成可行必要事项。Commit、PR、进度汇报、子任务完成和可自行修复的失败均非停止理由；局部阻塞只传播真实依赖，先做其余就绪事项。每次结束前复核剩余任务及合法停止原因；真实宿主限制时保留最小可恢复交接，明确未完成，不承诺后台执行。只读、局部目标、实际权限与独立阶段审批不变。完整阶段或多项必要任务在拟结束前必须按持续执行协议 §5 运行 `execution_continuity.py --exit-check`，以真实目标基线和当前投影检查退出请求；DENIED 时继续，INVALID 时复核修正；无可用执行环境须如实做等价复核。该脚本只检查投影，不控制宿主或放行门禁。

**执行环境选择与行动反馈：**按 [执行环境选择与可行动反馈](references/execution-routing-feedback.md) 在完整目标开始/恢复、关键切换或能力缺口时实际核查所需能力，优先当前可行工作，必要时安全接续；不以产品名称推定能力。状态汇报先明确用户当前操作、AI 下一步与是否已启动，再给证据和限制；真实中断且无接续运行时必须给出可执行恢复入口，不能只说无需审批。可按需运行 `execution_continuity.py --report-check`，不替代退出复核、真实证据或门禁。

**独立执行门禁：**要求可靠强制执行的项目必须按 [仓库执行门禁](references/repository-enforcement.md) 由可信控制面接入 repository_gate.py（服务端拒绝或独立受保护 CI 必需检查）。从真实 Git 变更自动路由至必要 stage-check，不信候选代码/路径声明；未经实际接入与正反例验证不得声称不可绕过。Agent 预检仍须执行，服务端兜底不替代正式 guard 和真实业务验收。

- 识别目标与当前授权；区分 Explore（探索）、Draft（草案）、Formal（正式）。探索/草案仍受隐私、安全、外部写入和费用授权约束，不能当正式成果。项目既有必要门禁始终适用。
- 正式确认、实现方案准备、正式实施、验收与交付时，运行同级 Skill 现有验证器及本 Skill 的 guard；使用真实证据而非状态标签。无本 Skill 或必要验证器时，记录限制并保留原门槛，不能自动放行。
- 对照实际来源、作用域和语义审查；机器结构校验与独立授权/实际行为证据分开。没有独立受信证明时 guard 返回 REVIEW_REQUIRED；按真实原文及权限完成语义/人工审查并留证，不能由 Agent 自签或通过更改标签伪造确认。正式自动门禁不得把 REVIEW_REQUIRED 当 PASS。
- 依赖、范围、授权或输入变化时只回溯受影响权威源；独立且已准入工作继续。已有确认可在其真实适用范围内继承，不增加固定人工审批。
- 在当前授权内实际执行客观验收，主动整改、回归和留证；只读审计不写入。只提交真实业务/体验/审美重大决定和无法自动解决的最小复核。
- 接续时核对当前仓库/分支/实际工作区、有效决定、正式状态和证据；不要从聊天摘要推定完成或继承历史执行授权。

检查器：
    python3 <SKILLS>/workflow-governance/scripts/guard.py check --project <root> --action start-feature --feature F001
使用 status 恢复、impact 核对必要依赖影响、coverage 计算选定范围的结构覆盖与已受信通过证据；实际路径、受信审查证明及退出码见 guard.md。检查器不执行业务测试、不修改项目、不自动授权。CI 及分支保护须在相应仓库实际接入后才能宣称强制执行。


托管项目需要阶段流转时，使用 [受保护主分支状态与独立流转协议](references/repository-enforcement.md#托管阶段流转固定主分支状态1140)；可信 runner 执行实际 Guard 和固定版本路由，独立权威只批准必要的精确流转，不逐次批准普通研发。未实测宿主、未验证独立权限或正式合同门禁未接入，不得宣称全面自动化。
