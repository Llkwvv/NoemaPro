# 独立执行门禁 · Repository Gate

## 保证目标与威胁模型

1.12.0 的 guard 检查真实范围证据，但 Agent 可能不调用、选错目标或修改候选检查器。本协议将保护范围的**写入正式 Git ref**交给独立执行边界；无须相信研发 Agent 的调用轨迹、申报范围或完成标签。控制面由项目权威/独立审核服务持有；研发身份无直接绕过权限。门禁缺失、失败、未知或输入变化均不得当作 PASS。不能保证模型每一句话、未受控本机文件、外部系统或无限管理员权限下的行为；也不以路径/签名检查证明业务语义正确。承诺仅适用于真实接入且验证过的受保护 ref 和策略覆盖范围。

## 受保护控制面

- 可信执行器从独立安装的固定中央 Commit 加载完整 workflow-governance 及其依赖；不执行候选代码、候选工作流或候选配置。策略、阶段范围投影、受信签名配置、凭证和执行权限由受保护 runner/服务端管理员控制，存于被检查仓库之外；不可由候选分支或研发 Agent 选择/改写。可信 Git 仓库及其配置由同一边界管理。
- 项目权威根据当前实际范围、必要依赖和权威记录确定覆盖路径。不是另一套业务状态库；策略仅定义受保护 ref、写入授权及实际路径到既有阶段目标的路由。路由必须完整，未知默认拒绝；路径不代表语义完成。对控制面、原件、既有正式合同等不应由当前 Agent 改写的路径明确保护。默认拒绝 AGENTS/override、CLAUDE、CODEOWNERS、.agents/.codex/.github、guard 本体、链接/子模块等变更。控制面更新由独立有权主体受审执行，不能同一个候选自解锁。
- **authorized-current** 仅用于已实际获准、必要依赖已满足或无必要依赖的当前工作，独立合法工作亦可。它不是阶段完成证明，也不能替代正式 guard、业务授权或质量验收。**stage-required** 由可信执行器根据实际变更路径选择一个或多个既有阶段目标，对已受信基线执行 stage-check enter；全部 PASS 才允许写入。**deny** 或未映射路径不允许自动推进。正式 PRD/PSC/Feature/交付如适用，必须保留原有可信正式 guard/验收作为额外必要门禁；此检查不自动认证正式合同/实现完成。
- 任何证明必须绑定真实项目身份、受信规则版本和实际证据。可复用已存在且仍有效的决定与签名证明，不重复确认。候选中的上游完成宣称、证据替换、范围缩小不解锁下游；同一候选改动本次准入引用的来源，拒绝并先独立核对/合并上游，再按新基线检查下游。

## 执行接口与配置

`repository_gate.py` 为 workflow-governance 的独立 Git 执行适配器，复用同目录 guard.py；不新增业务状态。命令由可信调用者执行（非候选 checkout）：

    python3 <TRUSTED_SKILLS>/workflow-governance/scripts/repository_gate.py check \
      --repo <受信Git仓库> --policy <外部绝对路径/policy.json> \
      --project-id <owner/repo> --base <当前保护ref完整SHA> --head <候选完整SHA> \
      --stage-plan <外部绝对路径/scope.json> --receipt-dir <外部绝对路径/receipts> \
      --allowed-signers <外部绝对路径/allowed_signers>

policy 示例（synthetic，仅说明格式，禁止直接作为业务项目授权）：

```json
{
  "schema": 1,
  "project_id": "example/project",
  "protected_ref": "refs/heads/main",
  "protected_paths": ["docs/authority.md", "Raw"],
  "routes": [
    {"id": "current", "roots": ["docs/business"], "kind": "authorized-current",
     "basis": "实际授权及现有范围的定位", "objectives": []},
    {"id": "next", "roots": ["docs/design"], "kind": "stage-required",
     "basis": "实际必要依赖的定位", "objectives": ["O02"]},
    {"id": "independent", "roots": ["experiments/independent"], "kind": "authorized-current",
     "basis": "实际独立探索授权的定位", "objectives": []},
    {"id": "formal", "roots": ["frontend", "backend"], "kind": "deny",
     "basis": "正式实现尚未准入", "objectives": []}
  ]
}
```

每个 roots 为真实 repo 根相对路径，大小写精确且边界匹配，不允许重叠；项目已有非标准布局通过实际路径映射适配。stage-plan 使用 [阶段准入协议](stage-admission.md) schema，所有证据路径相对实际 repo 根（包括嵌套开发目录）。由可信调用者在仓库外提供，不采用候选版本。脚本从已确认基线 Git blob 恢复实际引用的普通文件，不 checkout 候选、不运行候选脚本。阶段计划在私有只读检查目录中固定映射为 __fde_trusted_stage_plan.json；签名审核者从 check 报告中取 stage_checks[objective] 的 inputs、ruleset、action、features、map_scope、review_required，遵循 [原签名协议](guard.md)。证明命名 stage-enter-O02.json 和 .sig；由实际有权外部主体生成，不能由被检查 Agent 自签。只有既有受信证明和实际证据匹配才解锁。

实际 Git 变更而非 Agent 申报范围决定路由；基线必须是保护 ref 当前完整 SHA，候选为基线的线性后继，逐个新提交检查（防止改下游再撤销、重命名隐藏），非线性/陈旧候选先 rebase 或在独立草稿分支 squash 后重新检查。限制是强制模式的明确安全取舍；非保护分支可保留正常探索历史，不自动视为正式成果。Git 对象替换被禁用，保护 ref 禁止删除/非快进，控制/非分支 ref 更新在服务端模式单独拒绝。不存在签名、策略或检查器时不得降级为可提交。

## 部署 A：自管 Git 服务端（强制模式）

由服务器管理员在受保护的 bare repository 的实际 hooks 路径安装 pre-receive（保留并组合已有拒绝型门禁）；部署目录、hook 和外部策略不得由研发身份写入。示意 shell（替换并正确引用实际绝对路径）：

    #!/bin/sh
    exec /usr/bin/python3 /trusted/fde/skills/workflow-governance/scripts/repository_gate.py \
      pre-receive --repo /srv/git/project.git --policy /trusted/project/policy.json \
      --project-id owner/repo --stage-plan /trusted/project/scope.json \
      --receipt-dir /trusted/project/receipts --allowed-signers /trusted/project/allowed_signers

从 Git 自身接收 stdin 中 old/new/ref，不采信客户端参数。只对明确保护 ref 执行准入，其他 heads 可作为非权威草稿。所有实际写保护 ref 的通道必须经过该 hook（含服务 API、管理员工具等；禁用旁路 ref 直接写权限）。已有 hook 失败仍拒绝。可复用同一 check 接口做本地预演，但客户端 hook、--no-verify 和 Agent 是否调用预演不影响服务器决定。生产生效前使用独立测试分支/仓库实际验证错误 push 被服务器拒绝、保护 ref SHA 不变，合法当前和独立工作可通过；同时验证无控制面权限的真实研发身份。

## 部署 B：GitHub 等托管 Git

托管平台通常不允许安装自定义服务端 pre-receive。由项目权威接入**独立可信的必需检查**：从受保护的独立执行源运行上述 check，获取平台事件的实际候选 SHA 与当时保护 ref，更新受信 Git 仓库的对应 ref、拉取候选对象但不 checkout/执行；策略与证明从独立受保护配置取得。检查结论必须由独立可信应用/组织级受保护工作流关联到精确候选、基线及实际拟合并结果；分支/ruleset 要求该可信来源的检查通过、保护基线更新后重新检查、禁止直接推送/强推/删除及研发身份绕过。优先使用受保护的外部检查应用、组织必需工作流及实际支持的合并策略；不可只要求一个任何候选工作流都能伪造的同名 status。不可只配置 pull_request_target 绿色结果（该事件的 ref/SHA 和实际 PR head 可能不同）；必须验证状态确实绑定待合并对象及最新基线。合并结果应满足线性检查与已核验内容；合并队列的实际 merge group 同样需受信检查，否则禁用该入口。

实际平台设置、权限、检查来源、事件触发和拒绝行为必须逐项实测；无法配置或没有受信外部应用、可绕过直推、不能绑定精确候选或未执行反例时，报告 NOT_ENFORCED/未接入，不宣称托管项目已强制。安装 Skill、生成 workflow、打开 PR、中央 CI 通过均不是部署证据。不自动修改所有项目设置、同步或发布。

## 执行可靠性验收

中央自动化实际调用 Git 向隔离 bare server 推送合成仓库：当前阶段允许、独立工作允许、旧下游已存在仍阻塞、无 Agent 预检仍阻塞、--no-verify 无法绕过、篡改控制面、混合上游下游、自称完成、改后撤销、未知路径/重命名/链接、缺策略、旧基线/强推/删除、未签名依赖及有效独立签名解锁。服务器拒绝时验证正式 ref 没有改变。此类真实 Git 交互是强制边界回归，不是实际客户项目或真实模型执行轨迹。中央版本、合成服务端验证、业务项目接入、真实身份拒绝验证、实际 Agent Evals 分别报告；只有后四项适用真实证据成立才能宣称对应项目的保证生效。项目每次接续仍执行 resume/stage-check，只有受信证据才能宣布正式完成；仓库门禁用于兜底，不替代业务判断或会话内说明。


## 托管阶段流转：固定主分支状态（1.14.0）

可选 `scripts/hosted_stage_gate.py` 将阶段计划、准入策略、路径到目标/依赖的映射及已经独立核查的完成证据固化为受保护基线的 `.github/fde-stage-state.json`。这只是治理投影，不是第二业务事实源。初始 schema 1 包含 project_id、原 schema 1 policy、topology（每个可流转的精确 root → id/stage/depends_on）、plan=null、completed=[]、ruleset=null（兼容原授权当前路由）；如项目已独立批准无必要前提的当前目标，也可在初始状态直接用 stage-required 指向该目标，plan 提供真实 scope/source，completed=[]、ruleset 为当前实际指纹，普通工作即会执行 Guard enter，但绝不宣告 complete。初始文件及可信运行器需独立控制面审查；正式合同路径继续 deny，直到正式门禁实际接入。

普通候选从 base 读取该文件并调用原 repository_gate；不读取候选的策略，不依赖可变外部策略决定普通写入。已完成路径和完成证据冻结；进入下一目标使用真实 Git 基线文件和原 Guard stage-check enter。已独立批准状态中的计划固定，规则指纹或证据变化默认拒绝。可信 runner 仅为已经独立批准且重新通过结构/指纹核对的状态生成短寿命 SSH 传输证明，复用原 Guard 验签；不是让研发 Agent 签名、也不是将结构核验冒充语义审查。

阶段流转单独提交：从最新 main 直接产生一个只修改 STATE 的 commit，保留 topology、根清单及保护路径，只能将实际活跃且有完整完成证据的目标冻结，并把具有全部必要依赖的 deny 路由转为 stage-required；最后一个映射目标完成可不打开新路由，保持全部映射目标关闭。所有已完成目标使用真实 base 运行 stage-check complete，新进入目标运行 enter；缺失/失败/陈旧证据不能取得批准摘要。外部独立权威审核具体证据和范围，向受保护部署配置提供唯一的 FDE_TRANSITION_APPROVAL（report.approval_digest，绑定项目、base、head、当前 Guard 规则指纹）。同名 PR 评论、Agent 提交的 approval 或候选 workflow 不被接受。部署身份必须确实与研发身份隔离；若研发身份可编辑该变量则 NOT_ENFORCED。无批准或摘要不匹配时 REVIEW_REQUIRED，不允许合并；实际合并后新的主分支提交使旧候选失效，后续常规 PR 无须重复审批。撤销已发布的成功 check 需在合并前关闭候选并使其失效；仅删除变量不会撤销既有平台 check。拓扑、完成证据修订、规则升级、正式门禁接入仍需要独立控制面更新，不能借普通 stage transition 自解锁。

GitHub 集成继续要求精确候选检查名与专用 App 来源、strict up-to-date、无研发绕过。环境变量只由可信 owner 管理，传入 evaluate 步骤；App key 仅 publish 步骤使用。运行前读取真实 base 工作树并执行适用诊断，执行 hosted gate 得到实际 Git 路由及 stage-check 证据。首次将控制代码接入已受保护项目时，旧门禁本来应阻止控制变更；独立 owner 需要按实际受控升级通道批准精确控制面候选，禁止全局关闭规则或放开任意路径。中央测试不替代真实宿主验收。


## GitHub 原生阶段审批（1.14.1，可选宿主适配）

不要要求 FDE 每轮复制 approval_digest 或改 environment variable。保留精确摘要作为机器内部绑定。常规 trusted preflight 从受保护 base 执行 hosted gate（显式清空外部摘要），普通 PASS 直接发布 App check；结构合法且需要独立 review 的单文件阶段候选才产生 REVIEW_REQUIRED，发布失败检查并触发专用 fde-stage-review environment 的 required reviewer 审批。owner 在 Actions Review deployments 审查同一 PR 的完成证据及下一目标范围，一次批准；不在 PR 评论或普通 chat 中伪造 approval。拒绝/无审批保持门禁阻塞。

独立审批任务不接触 App 私钥、无写权限、不执行候选；后续可信发布任务在原 fde-governance 环境从同一 base 再执行结构核验，绑定同一 event base/head/PR、重新核对当前实际 main/PR head，使用 Actions read-only token 获取 GitHub 本次 workflow run、环境配置和 /actions/runs/{run_id}/approvals。调用 native_stage_review.validate_review 验证精确 run/workflow/repository/首次 attempt、唯一预期环境 ID 与真实独立 reviewer ID、确切 approved 记录。缺配置、接口失败、未批准、拒绝、其他身份、其他运行或重跑一律拒绝；不以 job success 或预先生成的摘要替代独立审查。经上述验证后才在可信 runner 重新传入本次精确摘要给原 gate 并完成原签名验证。保持检查 App 来源、strict up-to-date、控制面保护、真实阶段依赖不变。设置环境仅一次，required reviewer 必须与研发授权能力分离；若 PR 由 owner 同账号发起，GitHub prevent self-review 会阻止其审批，应采用独立发起身份，或明确仅以独立 UI 操作通道隔离（研发 connector 必须无环境审批权限）；不能宣称独立双人复核。设置 main-only、关闭管理员 bypass，实测配置缺失/拒绝/批准与真实 merge。原 digest 适配仅作其他宿主兼容；采用 native 模式的项目不得回退旧可变变量。静态 AGENTS 中历史阶段描述不是状态权威，读取受保护 state；既有 AGENTS 如已成为冻结证据不能原地修改破坏历史哈希，需独立证据迁移或保持并明确历史语义。阶段报告成功后输出实际签名核验 PASS 子项，不再显示批准前 REVIEW_REQUIRED。

## 风险分级与独立授权复用

L0 普通已授权研发复用原路由；L1 阶段客观验收与可信分发复用既有独立权威；L2 重大业务决定仍交产品权威；L3 权限、拓扑、冻结证据、规则或信任根变更仍走独立控制审批。不得凭候选标签降低风险。

托管门禁新增可选 --transition-receipt-dir 与 --transition-allowed-signers（均由独立部署方配置，仓库外绝对路径）。仅在原有单文件流转、拓扑、范围及冻结证据检查通过，且路由 ID、根、授权依据不变时，逐个核验新计划所有 complete/enter 的真实独立签名；全部 PASS 才复用证据审核；回执不绑定 Git base/head，仍须先验证独立部署方对当前项目、base、head 与规则指纹的精确流转授权，不得用证据回执跳过环境审批。签发者须独立核验语义、业务授权和实际行为，不得由研发 Agent 或结构校验器自动自签。缺失证明保持 REVIEW_REQUIRED，配置错误拒绝。普通已批准状态复用原机制。

可选 --trusted-skill-tree 仅由部署权威从经认证、中央 CI 通过、且项目授权接收的中央固定提交取得完整 skills tree SHA；不是 PR 参数、候选 lock 或候选声明。批准 tree 必须经过治理风险判断，不可仅凭最新版或中央 CI 自动授权控制规则升级。仅接收单次提交的 .agents/skills 完整匹配，拒绝混合修改、链接、冻结来源和显式保护路径。原运行器固定版本、规则指纹及正式门禁不变；新 Skill 的执行器升级/实际宿主加载另行受审验证。未配置时保持原拒绝。任何新拓扑或授权依据改变仍需独立控制审批。本功能不自动部署、发布或授予业务项目合并权限。

### 准入报告与人工干预观测

托管 evaluate 输出 admission.risk、next_action、independent_review_reused、manual_approval_required；仅反映此次机器准入决定，不是业务风险的完整判断。L2 仍需专业业务权威判断，无法分类返回 UNCLASSIFIED；BLOCKED 不等于可请求审批。宿主按实际项目、base、head 去重记录报告，并从可信审批事件计算真实人工审批次数与等待时间；不得将候选报告计为已发生审批或将多次运行计为多个任务。未接入采集器不宣称统计已完成。可信 Skill 同步严格要求直接基线的单提交候选，含空中间提交也拒绝。

### 引导式路由和观测数据

`governance_observation.py action` 从 stdin 读取 {"report":真实门禁报告,"expected":独立核对的 project_id/base/head}，只输出建议；不验证来源或授予权限。Guided route 可选 admission_observations，按适用节点 ID 提供同样的对象。只有已授权的就绪节点进入判断；BLOCKED 指向整改，REVIEW_REQUIRED 指向真实独立审核，PASS 不授予权限或替代专业检查。未知/错候选拒绝；其他就绪节点继续。候选投影不是可信控制面，实际写入仍由原必需检查约束。

`governance_observation.py metrics` 从 stdin 读取可信宿主采集的列表，每项 project_id/base/head/run_id/status，可选 review（environment_id/reviewer_id/state=approved 或 rejected/requested_at/decided_at，时间带时区）。候选与实际 review 事件去重、冲突拒绝；仅有 REVIEW_REQUIRED 不计作已发生人工审批。输出仅为观察样本，未验证采集完整性，不把无记录视为无人工。实际 API 采集、独立签发主体与部署权限必须在宿主受信边界建立。额外签名证据引用必须属于受检查计划输入，避免批准后丢失证据来源；签发者仍需核验真实语义。

### 独立签发接续

普通已授权阶段流转的 REVIEW_REQUIRED 报告包含 review_requests（精确 Guard action/ruleset/inputs/subjects）及 route_authority_unchanged。独立审核者在受信环境核验实际语义、权威及行为后可用 governance_observation.py review-packet 生成未签名原 Guard 证明：stdin 为 report、expected、action、evidence，逐项真实审核记录。由独立部署主体用已 provision 的 SSH 签名身份按原 guard.md 签发，不能用研发身份、自动结构 PASS 或该工具输出替代真实审核。工具不持密钥、不签名，生成的 JSON 未验签不能放行。新授权/拓扑仍按控制面审批；缺真实签发者时原生审核仍必要。

Guided admission_observations 必须提供真实 source_ref。REVIEW_REQUIRED 生成连续性 approval blocker，其他合法独立工作继续；BLOCKED 保持就绪整改建议（next_remediation），不得直接实施受阻目标或把本地整改当用户审批。机器风险 L1 可因缺有效证明暂需独立审核，不把风险级别当作授权。L2 产品取舍仍通过专业节点用户决定。

原生 GitHub 审批观测可使用 governance_observation.py native-record：stdin 提供 report、expected、run、history、configuration（可信实际 run_id/workflow_id/environment_id/environment_name/reviewer_id）。只读核对 run 归属、精确候选 head、首次运行、可见 PR base 及唯一环境审核身份；空历史不计人工，审批 API 无准确时间时返回 null 并统计未知事件。report 与 expected 必须来自受保护宿主已核对的真实 base/head，工具不认证调用者输入、不替代 native_stage_review 的授权验证。可信 Skill 同步同时重新验签既有完成/准入基线，禁止改动其引用证据。

### 预授权的中央日常分发

`trusted_skill_distribution.py` 在独立受保护宿主运行，读取外部 policy/run JSON 和已认证中央 clone（主分支必须是实时可信 fetch），核对项目 main、已安装完整树、中央历史及精确成功的中央 push CI。策略 schema 1 包含 project_id、central_repository、workflow_id、anchor_commit、allowed_files（明确授权的既有普通 Markdown 文件精确路径）。只有从独立批准 anchor 到目标的变更全部属于这些普通文件及无模式变化的 VERSION/CHANGELOG 时返回 ELIGIBLE 及完整 tree；治理/初始化 Skill、脚本、CI、其他控制或未知路径均不自动授权。策略文件和 provider 数据必须位于两个仓库外、由部署方控制；工具不自行认证 API 数据。ELIGIBLE 仅供可信宿主传给 hosted gate --trusted-skill-tree；仍需候选实际完整树匹配、原有冻结证据与合并门禁。既有项目独立资产、无法识别安装来源或控制面升级走原审批，不自动替换。真实宿主接入需独立授权和测试。
