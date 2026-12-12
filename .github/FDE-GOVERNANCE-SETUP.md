## 2026-12-12 默认技术交付授权（候选）

所有者长期授权已准入技术发布、同步及合并自动执行。可信 main 仅对现有精确控制候选分类、实际已完成阶段检查、同仓库 owner 创建的精确 PR、当前基线以及两个真实候选机器检查通过后发布专用 App 成功；记录 standing_owner_technical_authorization，不伪造 native/独立审查。候选 CI 无 App 密钥；不新增权限或绕过 strict required check。正式业务确认和阶段语义证明不由技术授权自动生成，保留原独立业务决定路径。旧审批流程仅用于本次可信策略迁移及真正业务语义决定，不再用于普通 Skill 同步或技术 AGENTS 修复。历史说明保留。

## 2.2.1 接续说明（候选：D04 已通过，宿主解耦与旧指令修复）

#58、#60 已正常独立审查、原生批准和合并；实际准入以受保护 state 为准。旧部署历史中的 BU 锁不再代表当前状态。本次同步精确中央 2.2.1 树，保留原项目路径与六阶段冻结证据。允许一次后续 AGENTS-only 候选（两个固定旧 blob 到两个固定新 blob、直接单父提交、真实 D04 enter PASS、无混合业务或控制变更、历史归档及状态不变），仍要求现有独立代码审查、候选预检和原生批准。此候选不直接修改 AGENTS 或授予额外路径。后续实际正式 draft 可在合法远端宿主读取校验并提交，独立确认保留。禁止凭候选代码、聊天或历史审批自行放行。中央版本同步与 AGENTS 更新不重写业务事实。

# 2.1.2 试点：冻结指令迁移与 D04 正式合同通道（控制面候选）

此候选仅安装可信 main 的验证和原生审批路由，不修改 AGENTS、state、完成状态或正式文档；合并本控制面代码也不等于迁移完成或 D04 获准。后续迁移与正式确认仍须对应精确候选的独立原生审批，研发 Agent 不代批、不读取 App 私钥。

## 限定迁移

后续必须从当时 main 直接生成单提交，且只包含 `AGENTS.md`、`Noema/AGENTS.md`、`.github/fde-stage-state.json` 和 `Noema/docs/archive/governance-ab228e2/scope.md`。归档必须逐字节等于旧外层 AGENTS；两处新 AGENTS 必须精确等于可信 2.1.2 `plan_agents` 的增量变换。候选不得提供迁移函数或任意授权清单。

state 只允许可信代码定义的变换：将 plan 中旧 AGENTS 引用定位到同字节归档，保留其所有哈希/锚点、六个 completed、既有目标/依赖/标准及规则指纹；新增不可改的归档保护；将 PRD、UI/UX、Product Spec 三个精确文档路径映射至依赖 REVIEW 的 D04 入口。原 architecture、frontend、backend、evals 继续 deny，Feature Map 等其他 specs 路径没有路由仍拒绝。D04 的 `product-prd` stage 只核对既有 Guard 支持的产品范围交接，不冒充 UI/UX 或 PSC 正式确认。

验证迁移候选时，从实际 base 和 head Git 对象分别校验旧完整证明和新入口；只有当前独立原生审批真实成立且精确摘要、审查、预检重新核对通过后，可信 runner 才传输该次批准并执行原阶段验签。新增空中间提交、修改归档字节、夹带业务代码、改已完成证据或更改可信迁移之外的 state 均拒绝。

## D04 文档和正式 Guard

未合并迁移前，D04 仍为 deny。迁移独立批准并合入后，PRD/UIUX 草案编辑复用普通已授权路由；任何 `confirmed` 文档候选转入独立 `formal` 审查，绑定实际 project/base/head/PR、完整 Guard 输入及审核主题。PRD 使用现有 `confirm-prd`，PSC 使用 `confirm-product-spec`；结构失败保持阻塞，不能请求人工把失败结构直接放行。UI/UX 保留原专业 Skill 的独立设计质量与实际原型审核，不虚构不存在的 Guard action。

PSC 草案也要求先前 main 已真实合入 confirmed PRD 和 UI/UX；不能在同一候选自称前置完成。正式合同候选不得混入其他路径。独立批准后，可信 main 生成短寿命、仅传输当前原生权威的证明，执行原 Guard 真正 SSH 验签；临时身份不是新独立服务或语义权威，未获原生批准不得生成批准证明。App 发布前再次核对原生回执、精确审查及候选；不改 App、ruleset、environment 或普通研发授权。

## 实测与边界

- Noema #57 已通过 run48727624894 的真实 Owner 原生批准、指定 App6035198 成功并正常合并至 `ab228e215e52239d25c651be0986a44c4ab103bb`。
- 中央 main `9514f4195c17d7aa9a7cd82a51c1f6b0b6233a92`，2.1.2，完整 Skills tree `092d0f2b165642105be46ed6dea8419cc6cbe195`。新全局客户端实际完成 FOUR-LOCATION 严格准入；干净中央 main worktree 与原实验分支分离，保留原用户业务工作区。
- 旧全局客户端首次拉取实际落到历史 Release1.6.2，已用官方 main blob 核验并升级新客户端、完成2.1.2精确更新，无未知冲突；此插曲不作为升级成功证据，最终严格准入才为实际结果。
- 真实 Codex0.172.0 新 app-server 进程本地 `skills/list(forceReload=true)` 发现32个本项目受管理 Skills，零错误、零模型回合；不是当前聊天缓存刷新，也不证明迁移前 `run` 可正式启动。
- 62项本机原生回归通过，包含真实 Git/Guard/OpenSSH 与明确合成权威。测试不是真实 Owner 批准，也不替代新控制面候选的远端预检、独立代码审查或精确原生批准。
- 独立签发服务评估：当前原生人工通道可验证；`prevent_self_review=false` 且研发 CLI 可观测可批准，强权限隔离未成立。没有 provision 独立语义审核/签发服务，不部署、不读密钥、不以代码审查 bot 冒充语义权威。维持原生独立人工回退，不宣称全自动。

以下保留历史部署和验证记录；状态以最新受保护 main 的真实 state 为准。

---

# GitHub 点击式控制审批接入候选（尚未部署）

本轮授权：将项目控制面升级审批从 Owner 本地私钥脚本改为 GitHub 原生点击审批。保留既有 App 6035198、fde-governance 密钥环境及 main-only 规则、fde-stage-review 的唯一 Owner、既有状态和证据，不读取或迁移密钥，不修改 Skill 仓库或平台规则集。

部署后：可信 main runner 对明确控制文件集合的普通 BLOCKED/REVIEW_REQUIRED 变更生成绑定项目/Base/Head/PR/路径的独立摘要；现有完成依据及 REVIEW enter 全部 PASS 才进入控制专用审查。只允许本项目可信适配器、Owner脚本、两个对应测试、两个治理工作流及本说明；state、业务资料、正式工程、Skill及其他路径不得混入此审批，仍走各自准入。候选代码不在密钥环境执行，可信 main 读取候选 Git 对象而不 checkout。

用户在本PR关联的 Trusted FDE admission Actions run 中检查精确差异、预检和审查结果，点击 Review deployments → fde-stage-review → Approve and deploy（或Reject）。finalize验证真实唯一Owner批准历史、首次attempt、固定工作流/环境/main分支，重新核对base/head及摘要、GitHub Actions精确候选预检、自动代码审查完成且问题闭环，才发布原App结果；发布前再次回读审批和审查。拒绝、缺批准、旧基线、混合业务路径、错误摘要或未完成审查均不发布成功。阶段流转原路径保持，控制批准不表示REVIEW完成或正式开发获准。

验证：42项本机原生回归，覆盖普通和阶段旧路径、控制等待/批准、错误摘要、未闭环审查、错误App/陈旧候选/失败预检、混入state/业务/工程/未知路径及不合格基线。模拟批准不是实际GitHub点击验收，真实正反例须在可信安装后执行。

## 首次安装限制（必须明确）

当前受保护 main e8bddb644aca6cf204df643bd9f41eaaf8634e77 的适配器仅支持阶段流转，不能把本控制PR路由至原生审批。候选新增点击分支不能给自身授权，也不能靠重跑旧run改变可信代码。当前仓库没有已经安装的控制面网页bootstrap入口。因此本PR尚不能提供可点击的原生控制审批，不能声称用户此刻点一下即可完成。

本次已停止请求用户下载脚本或使用本地私钥。首次启用需要独立控制面完成精确候选可信安装；在现有保护不变、Agent不代签且用户不运行私钥脚本的条件下，目前缺少该能力。不得关闭必需检查、添加临时全局绕过、把App期望来源换成Actions或让候选自签解决。需要仓库治理维护方提供独立可信部署入口，或另行受审的安装方案；安装前保持BLOCKED，不要求用户重复普通审批。旧私钥命令是历史，当前不执行。

---

# 控制面变更审查闭环补强（PR #51 增量）

真实根因核查：PR #44 的自动审查于 2026-12-09 13:34:30 UTC 提交 P2，PR 于 13:37:43 UTC 合并；不是合并后才出现发现。当前 ruleset 28624648 的 required_review_thread_resolution=false、required_approving_review_count=0；Owner 脚本只等待 CI，不读取审查结论。因此“已运行测试”被误当成“候选可以提交批准”，未解决发现没有阻断控制升级。这是当前控制面变更闭环缺口，不推定所有 Skill 或项目都有此问题。

本轮补强：Owner 读取私钥前及发布批准前均回读自动审查。只接受实际安装的 chatgpt-codex-connector[bot] 对精确 Head 的 completed 且无未解决发现的状态回执；审查缺失、运行中、旧 Head、其他身份、未解决讨论或线程覆盖不完整一律拒绝。讨论超过首100条时保守拒绝，须另行评估分页支持，不默认为通过。此检查不会代替 Owner 的独立语义审查。

新增控制脚本时应覆盖真实操作入口的等待、拒绝和签名前路径；第三方字段语义要用真实 API 样本核对。此原则由本次具体故障的 Base/Head、draft新旧运行、失败预检、陈旧候选和审查反例承接，不要求每次重跑无关原型。控制候选必须先完成精确 Head 测试与审查，发现问题则整改并重审，再提供一次 Owner 入口；Head 变化使旧证据和旧命令失效。

本地34项原生回归通过；使用真实 PR #51 旧 Head 的无发现回执和讨论状态验证读取路径成功。新候选仍需远程预检与重新审查。当前 Agent 没有更改 ruleset、App、environment、stage state 或 Skill 仓库；平台级“所有PR未解决讨论禁止合并”仍未启用，不宣称全面强制执行。签名后至合并间审查发生变化仍需合并者重新回读，精确 Head 校验不能消除此平台窗口。未来如需平台强制，应由独立控制面审查启用 required_review_thread_resolution，并明确自动审查完成的必需检查；不是让用户逐条批准普通反馈。

此前 PR #51 的旧 Head 命令不再使用，最新精确入口以 PR 正文为准。保留原型、正式验收候选、历史证据与决定不变。

---

# Owner 可信运行 SHA 匹配修复（PR #44 后续）

PR #44 已合并为 `e8bddb644aca6cf204df643bd9f41eaaf8634e77`，其 P2 后续单独整改，不改写既有原型、验收证据、已确认决定或阶段状态。Owner 等待逻辑接受精确 Base 或 Head 表示的可信运行，仍同时要求 PR 编号及关联候选 Head 一致；draft 转 ready 前的运行仍排除，运行及所有检查须结束，候选预检须成功，main/PR 变化仍拒绝。

不能把事件的 `GITHUB_SHA` 和 REST run 的 `head_sha` 当作同一个字段：真实 `pull_request_target` 运行 [48316702832](https://github.com/Llkwvv/NoemaPro/actions/runs/48316702832) 的 REST `head_sha` 是候选 `182fcd2f155355525683e73e89d53d4c9acf4c64`，关联 Base 为 `e8bddb644aca6cf204df643bd9f41eaaf8634e77`。仅替换成 Base 会破坏这条现有路径。

回归：在旧脚本上新增 Base 完成运行、draft 新 Base 运行两项均复现超时；修复后 `python3 -m unittest discover -s .github/scripts -p 'test_native_*.py' -v` 全部通过。覆盖 Base/Head 两种表示、错误 SHA、错误 PR、陈旧候选、未完成运行、失败预检、待完成检查及 draft 旧运行排除。所有 Owner 路径测试在私钥读取前拦截，不读取密钥或发布批准。真实远程候选预检与重新审查见后续修复 PR；候选预检不是独立 Owner 批准，正式验收及冻结仍走精确阶段流转。

本次修复的 Owner 命令与回执只批准这个脚本修复候选，不授权其他控制升级或最终验收。执行入口仍是下述脚本，必须使用修复 PR 的实时精确 Base/Head，不能复用 PR #44 的旧参数；脚本发布回执中的控制变更说明将绑定此 Base/Head，具体范围以该精确 PR 差异为准。

---

# 1.20.0 持续协同验看兼容候选（待独立批准）

现有受保护main ed6a417仍有效，PR43局部整改未获得用户复看。此次不是PROTOTYPE重新完成或REVIEW完成：completed仍为BU/NORM/BOARD/DESIGN/PROTOTYPE，正式工程仍deny。

一次性控制审查将历史原型的22个文件与旧verification原文逐字节封存到 `Noema/docs/archive/prototype-ed6a417/`，完成证据引用只改为同字节的封存路径，历史哈希/锚点保持；旧基线commit与PR43也不改写。原04根改映射到现有REVIEW，和用户手册、technical-verification.md同属stage-required:REVIEW。新Guard规则指纹与中央1.20.0固定提交绑定；无新状态枚举，不撤回completed，不开放PRD/Spec/Architecture/正式源码，不改ruleset/App/environment。

审批前：仅用户明确授权的隔离探索源可以持续修改/预览，不能宣称新策略生效。审批合入后：相同04源码和技术验证路径可在REVIEW内局部改、局部验、同一5198刷新，不需每次改变state或独立批准；普通受保护main集成仍经可信App。体验真正收敛后固定候选、完整客观回归及需求检查、独立审核与实际业务/体验认可，最后单独提出REVIEW完成流转，冻结其全部映射路径。

## 一次性批准入口

本候选改变受保护控制面，旧main runner必须拒绝（正常）。owner应先审查此PR的精确base/head、中央CI、candidate-control-preflight和下述正反例，不用旧PR43批准。

owner在自己持有既有App密钥的环境运行 `.github/scripts/owner-approve-control.py --pr <本PR> --base <精确base> --head <精确head> --key-file <原有App密钥文件> --approve-exact-candidate`。脚本需Python、已登录gh及cryptography；不要求新token。源脚本须先独立阅读确认。它只访问明确提供的既有key文件、对精确head发布既有App 6035198的单次check，不改设置、不合并、不授权其他候选。研发Agent不运行此脚本、不读取key。PR为draft时由owner动作转ready并等待检查结束，再发布精确check；base/head变化拒绝。审批回执后Agent重新回读并通过正常受保护合并继续，不等待第二次普通反馈审批。

## 验证与回退

候选预检不代表实际部署；本地夹具应验证普通协同源码/技术记录改动PASS，历史原型、正式工程、未知路径、完成证据/控制面变化及旧基线复用均拒绝。合入后还需在真实App上做正反例，未实际完成前不标已强制生效。

回退需另一个独立控制面候选恢复旧策略与精确基线，先封存新的协同改动与用户状态，不用reset覆盖；不删除本地模拟数据。停预览仅终止明确归属本项目的进程。历史封存区始终deny。

---

# 历史治理部署记录（保持原文）

# NoemaPro 1.14.1 原生独立阶段审批（接入候选）

## 一次配置，此后只点击批准

现有 1.14.0 已实际完成 BU → NORM 流转，当前状态以受保护 main 的 .github/fde-stage-state.json 为准。旧 AGENTS 中 BU 初始状态是历史启动描述；其实际字节已被 BU 证据冻结，不在本次改写或变更已批准来源指纹。该历史描述不得覆盖实际 state。正式合同及未获准路径保持原有锁。

在 Settings → Environments **新建 fde-stage-review**；Required reviewers 仅选择项目所有者 Llkwvv（ID 59168726），Deployment branches and tags 选择 Selected branches and tags → 添加 branch main（不是 tag），关闭 Allow administrators to bypass configured protection rules。该新环境不设置 App 私钥、token、变量或其他 secret；原 fde-governance 不变。当前单所有者项目由研发 connector 可能以同一账户触发事件，Prevent self-review 不勾选，否则无法由本人审批；真实独立性是所有者独立在 GitHub UI 点击，研发 connector 不具备审批/环境管理能力，非双人独立账户审查。若使用独立研发身份，启用 Prevent self-review。不能以 agent 的普通 PR 写权限作为批准权限。owner 和环境配置必须独立控制，禁止给研发身份 Actions 环境批准写权限。

普通 PR 继续自动通过原专用 App，只有结构及证据完整的 state-only transition 才触发 fde-stage-review。用户打开该 PR 对应的 Actions run，检查实际 evidence/下一目标范围，点击 Review deployments → 勾选 fde-stage-review → Approve and deploy；若不批准选 Reject。无需填写摘要或重复修改环境变量。批准后 finalize-transition 在原 fde-governance 环境使用 Actions read-only token 验证当前实际运行、工作流 ID、首次 attempt、环境 ID、唯一指定 reviewer、真实 approved history 和 main-only 分支规则；再重新检查实际 main/PR head、结构证据及精确摘要，执行原 Guard 签名核验，最后才由独立 App 发布 PASS。审核 job 无任何 App key、权限或候选执行。旧 FDE_TRANSITION_APPROVAL 不读取，即使存在也无效；可部署后删除。不接受缺审批、拒绝、错误环境/身份、其他 run、重复 attempt、陈旧候选或 job success 代替实际批准。需要重新检查时由新的 PR 事件触发 fresh run；不复用旧 approval history。审批前实际专用 App 已发布失败，拒绝或取消保持失败。

## 接入约束

本候选只修改治理实现、文档和预检；保持原 state、所有已冻结资料、AGENTS、原 ruleset、App 及 Actions policy 不变。基于中央 1.14.1 候选 a621a3ff8c9d1ce45d3d024f47ca3bd2ba962a8c；在中央 CI 通过后才允许 owner 控制面批准。现有独立门禁必须拒绝本控制候选；按既有精确 owner bootstrap 程序在本机使用既有 App 凭证单次批准，不绕过规则，不自动批准任何阶段。当前 PR #25 仍为待批准的旧基线阶段候选；新治理合并后须基于实际 main 重建并重新独立核验，不能复用旧摘要或旧 check。

部署后实际验证普通 NORM PASS、未批准阶段 REVIEW_REQUIRED、真实 owner native approval 后签名检查 PASS、拒绝/取消/错误环境不得合并。中央模拟 provider 测试与候选预检不是实际 GitHub 环境验证。需在真实项目审批首次正向切换后才声明该交互生效。已批准的 BU 与 NORM 产物不被本升级修改。报告修复后成功 transition 子项输出真实 PASS，不再停留在批准前状态。

---

## 1.14.0 部署历史（原文，部分状态与操作已被本节替代）

# NoemaPro 1.14.0 阶段流转接入（候选）

本次保留 DEC-NOEMA-GATE-001，当前目标仍 BU。FDE-SKILLS 固定中央提交 `51ff34ecc780eff013e774366e2cef413b38d588`，中央真实 CI 47248698281 已通过。原专用 App 6035198、environment fde-governance、main-only、Actions policies、active ruleset 28624648、strict up-to-date 与无绕过列表均保持。初始 state 含 BU 的真实 Guard enter；其他目标未完成、未获授权。未部署前不声称新检查生效。

## 信任边界与运行

受保护 main 的 `.github/fde-stage-state.json` 是固定策略/计划投影，不是业务事实源。当前 policy 从固定 state 读取，原 environment 的 FDE_GATE_POLICY 保留兼容但新版不读取，不再通过修改可变变量开放路径。App key 只在 publish 步骤，FDE_TRANSITION_APPROVAL 仅 evaluate 步骤。普通 PR 无须审批摘要；可信 runner 从实际 Git base 执行阶段 Guard、真实变更路由、证据指纹、有效签名传输与必需检查。候选代码不执行。普通 candidate preflight 无 environment/secret，不能当作受信准入或独立审批。旧静态诊断脚本保留历史回归，新 diagnostic 只读核对实际受保护基线，不再用硬编码 BU 锁决定阶段。

阶段流转先提交并合并当前业务成果（不是自动完成），再单独提交一个只变更 state 的 PR；计划使用真实已合并业务资料及独立审查证据，保留实际 topology，冻结已完成依据，不能同时修改下游。现有明确计划映射 BU→NORM→BOARD→DESIGN→PROTOTYPE→REVIEW，最后一项的验看记录映射 verification.md；设计路径仅 design.md，其他未知路径默认拒绝。此为当前已知早期任务链的最小映射，不是未来产品统一固定瀑布；真实依赖变化、上游整改或拓扑调整另行受审，不能自动重开。正式 PRD/Spec/Architecture/前后端/Evals 保持 deny，尚未部署正式合同级 Guard 适配。

可信运行器先核查当前目标完整证据及下一目标 enter，若结构充分但无独立批准，输出 REVIEW_REQUIRED 及唯一 approval_digest。仓库所有者对实际内容与范围独立审查后，在 environment fde-governance 的 variable FDE_TRANSITION_APPROVAL 保存该摘要（不得由研发 Agent 管理）。基于同一精确 head 触发 ready_for_review 或重跑失败检查，旧头/基线/规则指纹不同不能复用。只有真正 PASS 才按正常 PR 合并。单文件 state 更新的新 main 使旧候选失效。普通后续 PR 无需重复人工确认。删除变量并不能撤销已经发布的成功 check；如需撤销，在合并前关闭候选并使其失效。阶段通过不代表产品运行验收或真实客户事实；重要语义授权仍需有权主体。

## 安全升级与验收

现有 1.13.0 门禁拒绝所有控制面候选（预期），不能靠修改候选 CI 或放宽 ruleset 让自己通过。旧版没有精确控制升级入口，因此本次独立 owner 需在真实候选预检完成、明确审查全部控制变更后，以独立持有的专用 App 凭证在本机发布精确 base/head 的一次性控制批准；不得分享 PEM 或 token 给 Agent，不关闭规则集、不设全局绕过、不授权阶段解锁。先核验正常 ready_for_review 事件及全部旧检查已结束，再发布专用 App 精确候选 check；合并时保护继续生效。首次及未来规则/控制面升级必须以实际独立 authority 审查，不能由普通状态流转 self-unlock。候选 preflight 不等于独立批准。

新 main 合并后需实测：BU 合法 PR 实际 Guard enter PASS；下游候选 BLOCKED、同名非 App 检查不能替代；缺证明/错误摘要/混合流转/旧基线拒绝，真正独立批准的精确流转、后续目标可进入、已完成证据变更及进一步下游仍拒绝。实际业务阶段不为测试而虚假宣布完成；如真实阶段尚未通过审查，阶段转换正例仅合成仓库验证。保留 PR #16，不随控制面 PR 合并。GitHub connector 无 environment/ruleset 管理能力及独立 App 凭证，不能代表所有者执行独立授权。中央 CI 不代表项目已部署。

---

## 1.13.0 初始部署历史（原文保留，旧静态策略不再适用于新版）

# NoemaPro 独立准入接入（候选，未部署）

本次是 DEC-NOEMA-GATE-001 的控制面接入，不解除业务理解锁。专用 App 检查名 `fde-governance/admission`；旧 `noema-phase-gate` 仍为诊断。无需常驻服务器，但必须由仓库所有者管理独立 App 与 environment。

## 一次性受信配置

1. 所有者创建仅自身账户可安装的 GitHub App，名可用 Noema FDE Governance（全球唯一名称如冲突自行调整）。关闭 Webhook；Repository permissions: Checks Read & write、Contents Read-only、Pull requests Read-only（供发布前读取 PR）；Metadata 默认 read。不要赋予 Administration、Actions、Contents write、Secrets 写等权限。安装仅 NoemaPro。生成私钥，绝不提交仓库或发送至聊天。
2. 仓库 Settings > Environments 创建 `fde-governance`，Deployment branches and tags 选 Selected branches and tags，只添加 Branch `main`，不要添加 tag、PR merge ref 或通配符，不设置每次人工审核。Environment secret `FDE_APP_PRIVATE_KEY` 为 App PEM 原文，environment variable `FDE_APP_ID` 为数字 App ID，`FDE_GATE_POLICY` 为下列 JSON。不要使用普通 repository secret 保存该 App key。确保普通研发身份无法编辑 environment、App 或规则集。
3. 独立审查 PR #13：当前旧检查对控制面返回 REVIEW_REQUIRED 属预期；确认只有固定中央 Skill 和本接入控制面，未放行下游。所有者通过正常 PR squash/rebase 合并该一次性控制面变更（无需关闭现有规则集，不设绕过）。不要把控制面 PR 当普通业务通过。检查 main 文件及 tree；在启用必需检查前不合并其他 PR。
4. 在新 main 基线上重建隔离正反例（原 #11 / #12 为历史用例，不直接使用旧基线），触发新 PR 的 opened/synchronize 事件。核验专用 App 实际在各自精确 head SHA 发布 failure/success，核对 base、App id、check 名；候选不得 checkout。只有通过此验证才在 Active FDE Governance 规则集增加 Require status checks to pass，选择 `fde-governance/admission` 且指定专用 App 为 expected source，勾选 Require branches to be up to date before merging。不接受任意来源或普通 Actions 名称。检查分支保护、空绕过列表、线性历史继续生效，禁止非受信身份修改规则集和 environment。
5. 使用普通研发身份和隔离反例验证未通过无法合并且 main SHA 不变；正例核验通过，测试文件不得作为业务成果合并。检查 app 来源、检查重放、最新 base 变化与伪造同名检查。外部策略变更不得沿用旧成功检查：需要由可信控制面协调使旧候选失效（重新基线/新 SHA 并复查所有未合并候选），并核验没有旧通过可被重放；当前策略保持固定，动态更新机制未实现。失败或缺证据均标记 NOT_ENFORCED。现有用户要求只在实际生效后恢复下游推进；本阶段业务理解在授权内继续。

当前外部策略模板（仅用于实际授权边界，所有者独立核对后复制到 environment variable；不是候选自动授权）：

```json
{
  "schema": 1,
  "project_id": "Llkwvv/NoemaPro",
  "protected_ref": "refs/heads/main",
  "protected_paths": [
    "Raw",
    "docs"
  ],
  "routes": [
    {
      "id": "current-business",
      "roots": [
        "Noema/docs/01_business-understanding"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 current business understanding; no phase closure",
      "objectives": []
    },
    {
      "id": "isolated-exploration",
      "roots": [
        "Noema/docs/exploration"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 only separately authorized isolated exploration",
      "objectives": []
    },
    {
      "id": "independent-data-prep",
      "roots": [
        "data-prep"
      ],
      "kind": "authorized-current",
      "basis": "DEC-NOEMA-GATE-001 independent data preparation only within actual authorization",
      "objectives": []
    },
    {
      "id": "locked-downstream",
      "roots": [
        "Noema/docs/01_normalize-project-requirements",
        "Noema/docs/02_requirement-playground",
        "Noema/docs/03_prototype-design",
        "Noema/docs/04_frontend-prototype",
        "Noema/docs/PRD.md",
        "Noema/docs/specs",
        "Noema/docs/architecture",
        "Noema/frontend",
        "Noema/backend",
        "Noema/evals"
      ],
      "kind": "deny",
      "basis": "DEC-NOEMA-GATE-001 business understanding incomplete",
      "objectives": []
    }
  ]
}
```

当前 deny 路由锁住全部依赖下游；不通过修改候选文件自动解除。阶段闭环后独立受信主体依据实际证据维护外部策略，按中央 1.13.0 repository-enforcement.md 配置 stage-required 及受信证明（本适配器当前未接入签名计划/证明的传输，不能宣称动态 stage-required 已部署；无证明时默认拒绝）。项目普通 AGENTS、Skill、工作流修改仍为独立受审控制面；未来需由所有者建立受控更新通道，不可由候选自解锁。不要把普通 PR 审批作为每次开发的必要操作。

## 限制

仓库公开，不能公开 PEM/私有资料/凭证。使用受保护 main 的 pull_request_target，仅读取候选 Git 对象；独立 App 检查绑定实际 PR head。GitHub 环境的 main 限制与预期 App 来源必须真实配置；普通 Actions 成功不能替代。当前连接器无法设置 App、environment、规则集，亦无法代表独立所有者审核。未真实运行 App 集成；中央 Git 回归与原项目诊断成功不等于生产强制生效。保留现有阶段锁。


## 2026-12-11 Skill 同步审批兼容候选

原生独立控制审批范围增加 `.agents/skills/`，候选预检覆盖全部 Skill。
这只将同步请求送交现有环境审批，不自动通过 required check；精确 base/head/PR/路径摘要、全部已完成阶段 PASS、精确候选预检和独立代码审阅仍为必要条件。
不修改规则集、bypass、阶段状态、已完成阶段或冻结证据；D04 仍 deny。
必须先通过现有所有者精确控制升级入口合并此适配器，随后 #54 才能进入原生环境审批。
#54 合并及真实宿主验证后，再以新版检查器支持的阶段合同提交独立 D04 拓扑候选；不得借 Skill 同步解锁正式工程。
