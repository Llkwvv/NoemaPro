# 项目接续与早期阶段准入协议

## 强制触发与实际依赖

完成真实状态与准入核对后，按 [关键节点通知与执行透明度协议](execution-transparency.md) 主动告知当前阶段及下一关键环节；实际切换/重要决定继承前通知真实依据和范围，未准入仅报告待准入。已有授权直接继续，不等用户重复确认；必要独立审批保持不变。

每次恢复项目、新会话、用户说“继续”、阶段/目标/授权变更、正式写入或宣告完成前，读取实际 Git 根/分支/HEAD/工作树、有效 AGENTS（含覆盖）、开发与产物根、实际 Skill 版本、当前权威索引/决定及必要证据。不得从聊天摘要、下游产物存在、状态标签或 Agent 自述推定完成。先列本轮授权目标、每个目标未完成的必要事项、实际依赖和下一项；多个目标分别核验。继续 = 在当前授权内解决尚未闭环的必要事项；不是自动阶段切换。

复用已有业务理解索引、规范化来源索引、看板数据、设计/验看记录、正式 PRD/Spec/Map/Evals 等权威事实源。核对语义和实际证据（包括真实运行结果）；无固定人工审批或新业务状态库。确认或阶段闭环必须有实际依据；普通客观整改自主完成，只把重大未决取舍交有权主体。既有授权及证据在原范围有效，不重复索要。证据不足或检查器不可用，明确阻塞/未知，不能自动放行。

阶段依赖由当前目标、选择的来源及必要前提决定，不以目录序号强排：直接从充分 Raw/明确资料开始的规范化/看板无需虚构业务理解阶段；PRD 可直接来自已确认需求，不强制制作原型。合法且独立的探索、草案、维护和非相关功能工作按实际授权、隔离及真实依赖继续，不将试验提升为正式结果。未完成的必要依赖不得用“独立探索”绕开。合理延期记依据、影响、承接位置及必要前提；不能延期真正阻塞本目标的条件以取得 PASS。若范围重划使某依赖不再必要，需实际有权决定与语义核对，不能由候选标签自解锁。

## 最低充分退出条件

准入后按 [阶段持续执行协议](execution-continuity.md) 执行：完成一项即更新现有证据及剩余依赖，继续其他就绪项；缺证据或单项失败不得宣布全部完成或全局停工。只有整个授权目标满足专业退出条件，或合法暂停、不可解阻塞、真实宿主限制才结束当前执行。退出复核不替代独立审批；受保护策略优先，不提前写未解锁验收或正式工程路径。

| 阶段 | 必要完成证据（按实际范围） |
|---|---|
| business-understanding | 角色/任务/实际流程、痛点/系统职责、范围与边界、来源/新旧规则核对、未决事项处置；事实、FDE 决定、假设分开 |
| normalize-requirements | 明确选定的有效来源、语义/身份/确认状态不变、稳定 ID/来源追溯与覆盖、缺口处置 |
| requirement-playground | 痛点—功能—效果对应、纳入范围及来源完整、生成与必要实际验看、未决事项明确；阅读顺序不等于依赖 |
| prototype-design | 需求与页面/对象归属、关键任务旅程及共享状态、必要业务/体验决定、未决事项处置 |
| prototype-implementation | 已选设计覆盖、模拟隔离、真实操作检查、剩余限制 |
| prototype-review | 适用需求与验收、实际检查及缺陷修复/回归、必要人工决定的真实证据、未决事项处置 |
| product-prd | 本轮正式范围交接、有效来源与规则、未决事项处置；此早期交接绝不代替正式 confirm-prd |

“必要”指本次目标、专业完成标准和实际依赖需要的内容；未核实事实如实标明，非阻塞细节有依据延后。阶段完成与成果的正式批准/生产验收分别核对。对正式合同、Feature、交付继续运行既有 guard check；早期检查不能替代正式校验器、已有项目门禁及授权。

## 只读执行接口

从现有权威记录按本次实际目标导出可选 JSON（可临时保存于项目内获准的非跟踪路径，不强制持久化，不是第二事实源）。使用实际项目/产物归属根，路径相对该根，不能跨路径或读取链接；外部资料以已获准的现有项目内权威引用/指纹承接。无需为每次小变更补造全链路；如果已采用阶段机制或必要依赖存在，不能省略适用审查以绕开门禁。没有适配器时 resume/stage-check 返回 REVIEW_REQUIRED；按真实原文进行人工/语义审查并记录，不宣称机器 PASS。

    python3 <SKILLS>/workflow-governance/scripts/guard.py resume --project <ROOT> --stage-plan <relative.json>
    python3 <SKILLS>/workflow-governance/scripts/guard.py stage-check --project <ROOT> --stage-plan <relative.json> --objective O01 --operation enter
    python3 <SKILLS>/workflow-governance/scripts/guard.py stage-check --project <ROOT> --stage-plan <relative.json> --objective O01 --operation complete
    python3 <SKILLS>/workflow-governance/scripts/guard.py stage-impact --project <ROOT> --stage-plan <relative.json> --objective O01

schema 1：scope 是本次真实授权/目标及必要依赖的权威记录引用；objectives 是选定目标的完整清单（同阶段可多目标），每项 id、stage、depends_on（必要依赖 ID 列表）、sources（实际证据来源）、criteria（该阶段键到证据结果记录）。引用为 {"path":"docs/actual.md","anchor":"真实锚点","sha256":"文件实际字节哈希"}。例如：

```json
{
  "schema": 1,
  "scope": {"path":"docs/index.md","anchor":"实际范围决定","sha256":"<sha256>"},
  "objectives": [
    {"id":"O01","stage":"business-understanding","depends_on":[],
     "sources":[{"path":"docs/index.md","anchor":"实际目标","sha256":"<sha256>"}],
     "criteria":{}},
    {"id":"O02","stage":"requirement-playground","depends_on":["O01"],
     "sources":[{"path":"docs/index.md","anchor":"看板目标","sha256":"<sha256>"}],
     "criteria":{}}
  ]
}
```

criteria 的全部允许键见 guard.py 的 STAGE_CRITERIA；每个键对应 {"result":"pass" 或 "failed"/"blocked"/"not-run","evidence":<引用>}，记录实际检查结果，不是批准或自报完成。缺失、非 pass 或无效证据均阻塞依赖/完成；现阶段 enter 可修复自身缺口。当前目标 enter 不要求自身完成证据，但所有必要直接/传递依赖必须具备各自完整且有效的候选完成证据；complete 还需本目标所有 criteria。引用只证明内容可回查及字节一致，不证明语义、执行、批准或完成。多个目标仅部分闭环时分开处理。可选 disposition = {"kind":"deferred" 或 "not-applicable","basis":<引用>,"impact":"实际影响","destination":"承接位置或不适用理由"}；非执行、非完成，若仍为必要依赖则阻塞；独立工作可继续。不存在 status: complete 自报字段。候选输入须由实际范围与权威原文核验，不能缩减 inventory、伪造 evidence 或依赖来骗过门禁。

stage-check 缺必要证据或结构不合法 -> BLOCKED(1)；结构满足但无独立受信审查 -> REVIEW_REQUIRED(2)；真实有权外部审核者见证当前范围、依赖及逐个证据主题且签名验证 -> PASS(0)。复用 guard.md 的签名协议（action 为 stage-enter:O01 或 stage-complete:O01，features、map_scope 为空，artifact_kind 固定 formal 指受信审查性质，不升级原型性质）。inputs 绑定当前目标及必要上游的适配器投影和实际文件指纹；其他目标无关变化不自动失效，范围与共享来源变化重新核对。独立受信证明文件可由 resume --receipt-dir 读取 stage-enter-O01.json / stage-complete-O01.json 及 .sig，信任根与项目身份由可信调用环境提供。resume 报告实际 Git 根/HEAD/分支/工作区/已知 Skill 安装提交、已受信完成、可执行候选、需审查候选和阻塞；退出 0 不表示所有目标通过，也不授予新的实施权限，实施前必须对实际目标单独 stage-check。stage-impact 仅报告图可达范围，不自动判定语义失效。

## 独立的执行边界

Agent 自主调用无法保证实际写入不绕过，要求强制约束时按 [仓库执行门禁](repository-enforcement.md) 在可信控制面从真实 Git 变更决定必要目标；不接受候选自行选择、改变控制面或以同提交新证据解锁下游。原有独立工作与正式准入规则不变。尚无服务端/受保护必需检查时明确未强制。

## 自动执行与兼容

AGENTS 负责强制触发，专业 Skill 负责自身最低完成和真实验收，治理协议负责判断，guard 负责可执行证据约束。已接入的 CI/Hook 必须调用受保护的固定版本和可信范围/信任根，非 PASS 不放行；不能执行候选分支代码取得信任。缺少实际宿主安装、受信审查、分支保护时如实区分配置、脚本验证和真实拦截，不声称已强制生效。无受信签名设施时复用有权主体的实际原文及语义审核，不增加固定审批。现有项目、非标准路径、直接从 Raw/PRD 开始、独立探索及正式 guard 原有命令兼容；不自动迁移、重跑、同步或改写既有事实。
