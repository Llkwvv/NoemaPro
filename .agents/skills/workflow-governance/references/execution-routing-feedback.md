# 执行环境选择与可行动反馈（Execution Routing and Actionable Status）

本协议补足 [阶段准入](stage-admission.md)、[持续执行](execution-continuity.md) 和 [关键节点通知](execution-transparency.md)。准入决定能否做，持续执行决定是否还有必要工作，环境选择决定在哪里做，行动反馈决定谁现在需要做什么。沿用原权威事实源、授权、独立审批及专业完成条件；不是新阶段、审批、正式状态库、宿主调度器或工具安装指令。

## 1. 环境能力核查及路由

2.0 完整目标优先从 [引导式研发](guided-development.md) 的专业节点合同枚举所需能力与输出；正式看板等必需生成器先实测/尝试合法环境，不以临时手写产物降低专业合同。未知能力先核查，独立就绪工作继续。

在启动/恢复完整实施、多任务验证、关键环节切换或发现能力缺口时，按任务的真实需求核查：实际项目/仓库、分支与工作区、权限、可读写边界、网络、运行时/依赖、真实浏览器/视觉工具、文件/测试产物、长任务/中途通知/接续能力。记录必要能力为 verified（实测可用）、unavailable（具体失败与影响）、unknown（尚未核实）；不按产品名称推断。只做与任务相关的最小安全探测，不为简单讨论增加工程手续。

| 候选执行环境（示例，不是固定阶段绑定） | 典型适用任务 | 必须核实的能力 |
|---|---|---|
| Chat / 对话及连接器 | 业务澄清、决策、只读审查、可安全完成的有限改动 | 真实连接器权限、可见成果；无运行时不冒充工程测试 |
| Work / 工作型代理 | 多文件研究、产品与设计、跨工具交付、实际具备执行能力的工程任务 | 当前任务的文件、浏览器、执行环境、外部写入及接续权限 |
| Codex Cloud / 云端工程代理 | 独立仓库任务、构建、测试及实际可运行的长任务 | 仓库与分支、初始化、网络、运行时、浏览器依赖、隔离与结果回收 |
| Codex 本地 / 其他本地工程代理 | 本地工作区、浏览器、设计工具、设备相关的实现和验收 | 真实 checkout、系统权限、运行时、浏览器、工具与凭证可用性 |

优先在当前环境完成全部可行工作；发现必要能力不足时先诊断、有限尝试已获准安全替代。若有更合适且实际可用的环境，能自主交接就交接并验证目标任务真实启动、回执及唯一写入责任；不能自动启动时提供用户最小操作。禁止以环境推荐替代真实执行、单纯由于当前工具不理想就中断独立就绪项、擅自安装软件/开放网络/索取密钥、将 AI 沙箱错误归因用户本机。未经验证的目标环境只能称候选，明确首项自检及失败回退。局部环境缺口隔离真实依赖，不能当项目全局阻塞。

原型任务按 [原型成熟度与交接](../../build-frontend-prototype/SKILL.md#按原型成熟度选择执行环境与交接) 采用专业路由偏好：新产品/实质体验重设计默认 ChatGPT 或等价交互会话优先完成轻量探索与可操作首版；方向初步收敛后 Codex 或等价工程环境优先深化及持续协同。实际能力、明确用户要求、合法现有工作源及独立依赖优先；缺完整工程能力不等于轻量探索不可行，已有成熟原型普通调整不退回首版。不强制宿主名称、重复审批或阶段切换，不因工具不可用虚称已完成/已接续；只有真实不可行才给出最短接续动作。

## 2. 环境切换不是重新启动项目

切换前按持续执行 §3 保存已有获准记录：目标及授权范围、项目 Git 根/仓库、实际基线及完整 HEAD、候选分支/PR、工作区状态、已安装 Skill 版本、完整任务基线与证据、就绪/阻塞及具体接续动作。确认是否有其他运行者；不得并发修改同一候选，避免强推、重置、覆盖未知工作区及泄露凭证。接续者重新核对上述事实、当前授权及准入，复用有效成果；不因宿主更换自动升级 Skill、重新审批、重新设计、合并、发布或推进阶段。若需控制面升级，按独立变更和既有审批单独办理，不能混入业务候选。

可自主派发的实际任务需返回真实任务 ID/链接、启动结果及状态查询/取消入口（如可用）；未取得运行证据，不得说正在后台执行。没有调度工具或接续权限时，明确“尚未启动”，提供可以直接执行的接续入口和完整指令。用户无需凭技术报告猜测入口。

## 3. 先给用户行动，再给技术事实

在 B 类通知、真实停止/中断、阶段候选及用户询问进度时，首屏按实际情况回答：

- **现在是什么状态**：当前执行仍运行 / 尚未启动 / 已结束但目标未完成 / 等待具体依赖 / 用户暂停 / 当前目标已完成或仅完成候选。阶段状态和实际运行状态分开；审批未发生不能说已获准。
- **你现在需要做什么**：明确“无需操作（真实任务在运行，入口…）”“无需操作（目标已完成，交付入口…）”，或给唯一优先的实际操作；存在多个必要动作时说明顺序与条件。操作包含负责人、具体入口/链接/路径、要输入/点击的内容、预期成功反馈、失败时怎么办。不能把“无需审批”当“无需操作”，不能让用户自己推断应等待、继续还是切换。
- **AI 下一步及是否已启动**：具体动作、执行者、是否已启动/未启动；真实运行给任务引用；未启动明确触发条件及如何接续。若仍在当前回合继续，B 通知后立即调用实际工具而非等待回复。
- **为什么停/什么没完成**：仅在实际停止时给真实原因及范围；列受影响任务与解除条件、已尝试方法、独立就绪项、保存的接续入口。未知状态直说未知并核查，不能编造宿主上限或外部阻塞。随后给实际进展、证据、限制、重要自主决定。

短任务按必要信息简化，不强制模板、百分比或逐工具汇报。进度通知不是结束指令；全量目标拟结束仍须执行持续执行 §5，不能因为反馈格式正确而获得停止许可。

| 情况 | 正确的行动指引 | 禁止 |
|---|---|---|
| 当前实际继续 | 无需回复，下一实际动作直接执行；非最终后台承诺 | B 通知后等“继续” |
| 真实任务已在另一宿主运行 | 无需重复启动；提供实测任务引用与状态入口 | 没有任务回执却说等待、后台自动完成 |
| 当前执行中断，仍有就绪任务，未启动接续 | 指明恢复当前任务或切换候选环境的具体入口、命令/完整提示词及预期结果；注明尚未启动 | 仅说无审批、未完成、已停止，用户无行动指引 |
| 必要决策/批准 | 精确对象、版本、选项/建议、执行入口；只隔离必要依赖 | 请求重复授权、把未就绪候选交付审批 |
| 必要外部依赖未满足 | 指明谁负责、实测错误、解除步骤及核验方式；非用户责任则明确无需代办及真实触发条件 | 将局部限制或 AI 网络问题转嫁给用户 |
| 用户明确暂停 | 确认暂停，不擅自调度；给接续位置，等待用户恢复 | 把暂停说成阶段完成 |
| 专业目标实际完成 | 交付与验证证据；如需独立流转，给实际审批入口，否则明确无需再操作 | 将 CHECK_EXIT、一次提交或测试通过称为正式阶段批准 |

## 4. 最终回复行动契约与机器可读检查（1.23.0）

旧报告一致性检查兼容保留，可用于中间通知：
`python3 <SKILLS>/workflow-governance/scripts/execution_continuity.py --report-check < report-projection.json`

输入 `baseline`、`current` 同 §5，`report` 包含：
- `state`: running / interrupted / waiting / paused / candidate；candidate 只表示退出候选，仍要核实专业标准和独立审批。
- `user_action`: none / resume / switch / decision / approval / resolve / review。
- `next`: {owner: agent / user / external / none, instruction, entry}；instruction 和 entry 为真实可用的操作及入口或可核查触发条件，非空。
- `reason`: 当前状态的实际依据/停止原因，非空；仅 running 允许且必须提供非空 `run_ref`（当前实际工具执行或已启动任务引用）；waiting 可用 `blocker_id` 指向实际阻塞；其他状态不可填写 run_ref 或 blocker_id。

新增 `delivery`（progress / final）与 `run_kind`（current_turn / external_task，仅 running）；`run_tasks` 为 external_task 已实际接续的就绪任务 ID 列表。显式 running 报告须说明运行类型。旧不带这两个字段的 `--report-check` 仍兼容，仅用于历史调用或非最终检查。

**完整阶段或多任务目标拟发送最终答复时必须**在原 `--exit-check` 之后执行：

`python3 <SKILLS>/workflow-governance/scripts/execution_continuity.py --final-report-check < report-projection.json`

该入口要求 `delivery: final`。最终 running 仅允许已真实启动且可核验的 external_task（提供实际任务引用、状态/接续入口），`run_tasks` 必须恰好覆盖全部仍就绪任务；若存在未移交的独立就绪工作先继续，等待外部依赖用 waiting 并给责任人和入口，目标完成用 candidate。外部实际接续不属于整个目标退出：原 `--exit-check` 对未闭环目标仍拒绝完成/等待，不能当作通过；仅在全部就绪工作已由实测外部运行接续时，严格最终回复检查允许当前消息结束，整体目标仍在执行。当前回合 running 不能用作最终答复，尚有就绪工作应直接执行下一工具。真实宿主中断且未启动接续则用 interrupted，保留完整任务基线、明确用户 resume/switch 的具体入口、完整指令及成功判据；必要审批/决定/外部依赖明确责任人及解除条件，局部阻塞不得终止独立工作。目标完成候选必须明确交付物和必要下一阶段准入或授权，不把候选冒充已批准；用户明确暂停时仅给恢复位置。已授权且下一阶段必要条件已满足、且属本轮目标的工作直接继续，不新增审批。不得用未启动的“AI 下一步”结束回复，也不得仅因工具结果或已汇报而虚构中断。报告先给用户是否需行动、下一步责任人、真实执行状态及（实际停止时）原因；不是强制长模板。

运行中只做已授权行动，不以该检查作为实时调度。检查复用原完整基线与依赖约束，阻止隐去原任务、错误等待和无人接续的中断报告；不确认文字真实性、实际环境能力、授权、通知送达或专业退出。0 = MATCH，3 = DENIED（继续或修正），2 = INVALID（纠正输入）；原接口及 --exit-check 不变。无可用执行环境按同等规则真实复核并明确未运行 CLI。严格最终检查与原退出检查均为必经过程，DENIED 时继续就绪工作或纠正真实报告，INVALID 时修复输入；不能把报告匹配当作退出批准。无需保存新 JSON 状态库，不将任何 MATCH 当 PASS、审批或宿主控制。

## 5. 回归与上线判据

中央确定性反例：有就绪任务却等待、未启动却宣称运行、宿主中断无接续动作、把局部依赖当整体阻塞、用错误责任人发出用户待办、缩减完整目标、暂停误判、完成候选冒充批准。真实跨宿主试运行另核对环境探测、用户首屏行动、实际接续入口、工作区/授权/基线继承、运行回执及跨多个任务的真实实现测试；不能用合成 JSON 或规则文字证明宿主已自动持续执行。发布和项目同步仍独立授权。


For host-aware routing use the capability observations and alternative routes defined in the [guided contract](guided-development.md#6-task-admission-and-isolated-draft-routing-22). Four-location audit, distribution upgrades, host maintenance, control maintenance and formal approvals are separate dependency tasks. Reuse existing continuity inventory; only propagate a blocker to its actual dependents. Authorized isolated draft preparation can continue during formal review; never equate it with formal completion. Preserve the actual Git candidate lease/unique writer and re-read base/head before update; a connector with Git object write is not a local checkout or a trusted approval authority. Reuse the original baseline and exact independent evidence, never replay it for a changed candidate. Unknown probes stay pending and actual unavailable dependencies appear in the continuity projection. The current adapter is advisory and does not start any external task.
