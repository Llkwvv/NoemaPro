# Read-only guard · 使用与信任边界

在标准项目根运行：

    python3 <SKILLS>/workflow-governance/scripts/guard.py check --project <ROOT> --action start-feature --feature F001
    python3 <SKILLS>/workflow-governance/scripts/guard.py impact --project <ROOT> --feature F001

动作：explore/draft、confirm-prd、confirm-product-spec、confirm-architecture、confirm-feature-map、prepare-feature、start-feature、accept-feature、deliver。正式确认检查目标候选状态（先在独立草案/审核分支检查拟提交的 confirmed 内容；不得因候选字段即宣布确认）。Feature 准入使用实际 PRD/PSC/Architecture/Map、必要上游、选中 Feature 三件套及适用 Evals；prepare 不要求尚未产生的 Plan/Tasks，Map-only 不要求尚未产生的 Feature 文档。accept/deliver 检查拟提交的完成状态、实际绑定和必要独立/组合验收证明。deliver 明确重复 --feature 指定本期范围，不自动要求所有长期 Feature 完成。已有项目非标准布局按其权威入口人工核对；本版 guard 仅支持标准路径，不隐式猜测或迁移。
退出码 0 PASS；1 BLOCKED；2 REVIEW_REQUIRED。Explore/Draft 的 PASS 只表示不需要正式产品门槛，不授予费用、外部写入、隐私或执行授权。Formal PASS 必须结构成立且具有受信范围证明。REVIEW_REQUIRED 不代表产品失败或需要重新审批；先复用实际授权及证据，完成独立语义审查。不能把它当自动门禁通过；没有受信签名基础设施时由有真实权限的负责人按项目流程审查并记录，不虚构机器 PASS。

## 早期阶段与接续检查

见 [阶段准入协议](stage-admission.md)：新增 resume、stage-check（enter/complete）、stage-impact；复用现有证据签名和退出码。阶段输入为从现有权威记录导出的可选只读 scope/objectives/criteria 适配器，必要依赖图可跨阶段而非固定瀑布。没有适配器时为 REVIEW_REQUIRED；正式 check/status/impact/coverage 原有接口不变。采用早期阶段机制的项目应在受保护调用环境固定适用目标及必要检查，不用候选输入选择跳过。

## 外部受信证明（可选自动门禁接入）

可信审核者或项目已授权、受保护的审核服务，在核对真实确认原文、业务权限、必要实际测试和工件版本后，生成 JSON 审核证明；不能由被检查的 Agent 自签，也不能仅由项目同分支代码生成可信输入。配置和密钥由项目权威控制，不能存入被审项目或交给研发 Agent。脚本通过 OpenSSH ssh-keygen -Y verify 校验原始 JSON 字节的签名，namespace 固定 fde-workflow-v1、principal 固定 fde-governance-reviewer。受信 allowed_signers 文件必须由外部权威配置，位于项目外；不要从 PR 或未经授权的本地路径读取。项目身份（如 owner/repo）同样由可信调用环境固定，而非取自候选文件。示例测试签名身份只用于合成测试，不能作为生产信任根。
先运行 check，取 inputs、action、features、review_required。JSON 格式：
    {"schema":1,"project_id":"owner/repo","ruleset":"<guard 实际输出>","action":"start-feature",
     "features":["F001"],"map_scope":["F001"],"artifact_kind":"formal","inputs":{"docs/PRD.md":"<实际 SHA256>"},
     "evidence":{"authority":{"actor":"实际授权主体","path":"docs/verification/decision.md",
       "anchor":"真实记录锚点","sha256":"<实际 SHA256>","result":"pass"}}}
这里 inputs 及 evidence 为示意，必须逐项包含 guard 实际输出的完整文件哈希与所有 review_required 主题，不得补造原始证据。每主题引用项目内可回查文本及锚点，签名者核对语义和适用性；必要依赖、实际验收 EV 等分别有审查主题，不能由结构检查代替。来自外部的授权原文应保存获准的最小引用/记录；不可复制私密全文或密钥。签名命令由外部权威在自己的安全环境执行，示例：
    ssh-keygen -Y sign -f <reviewer-key> -n fde-workflow-v1 <receipt.json>
    python3 <SKILLS>/workflow-governance/scripts/guard.py check --project <ROOT> --action start-feature --feature F001 --project-id owner/repo --receipt <receipt.json> --signature <receipt.json.sig> --allowed-signers <trusted-path>
签名只证明指定受信审核者对所列范围和证据作了见证，程序不能判断业务陈述是否正确。授权范围/有效证据变化必须重新核对，签名不能被解释为未来所有操作权限。精确文件哈希保守失效；Feature 级 Map 摘要只归一化无关 Feature 的状态单元格，保留其他内容，并同时完整校验全局 Map。map_scope 与 ruleset（共享规则、guard 及复用验证器指纹）一并签名。源文件内其他无关变化可由可信审核者复用未受影响证据，签发新范围证明，而不重新完成原业务工作。必要输入全部列明，不可仅检查标签。检查器不执行项目命令，不自动批准、写入、合并或发布。Evals 的项目内目录输入按相对名称及文件内容计算确定性树摘要，拒绝链接和越界路径。

## 需求追溯适配器（按需）

优先现有权威来源索引；可从既有记录导出只读 JSON，使用 --trace <项目内相对路径> 核对明确纳入范围的 inventory。格式：
    {"schema":1,"inventory":[{"id":"S1","source":{"path":"docs/source.md","anchor":"S1","sha256":"..."}}],
     "relations":[{"id":"S1","disposition":"inherit","basis":{"path":"docs/decisions.md","anchor":"D1","sha256":"..."},
       "targets":[{"path":"docs/PRD.md","anchor":"REQ-001","sha256":"..."}]}]}
disposition 允许 inherit/modify/supersede/merge/exclude/defer/non_requirement/unresolved；supersede/merge 同时提供 replacement_ids 指向明确 inventory ID，必须存在有效目标、真实依据，不可自指或成环。unresolved 阻塞本次正式检查，非本期不相关事项应按实际范围从 inventory 中分离并保留出处。原始资料如位于项目外，不移动原件；由可信审核者核查原件，在项目内使用获准的索引及指纹/锚点。脚本检查明确输入的覆盖、重复、断链、哈希和替代关系；不自动理解语义或证明 inventory 未遗漏。

## 接续与升级预演

    python3 <SKILLS>/workflow-governance/scripts/guard.py status --project <ROOT>

可重复 --feature 局部核对；提供由权威控制的 --receipt-dir、--project-id、--allowed-signers 时读取 <action>-<FNNN>.json 与 .json.sig（产品级无 Feature 后缀），不自动生成审批。报告实际 Git HEAD、分支、工作树是否修改、已知安装提交及逐门禁缺口。status 本身退出 0 表示报告已生成，不表示正式准入；正式自动门禁必须使用 check 退出码。若不具备签名基础设施，依现有原文审查并记录，未获证据前不升级状态。

## 范围覆盖报告

    python3 <SKILLS>/workflow-governance/scripts/guard.py coverage --project <ROOT> --feature F001

明确选定本期适用 Feature（可重复），根据实际 Map、PRD/PSC、Feature AC 与现有 Evals 定义计算不同 ID 集合，按多对多映射去重。分别报告需求→Feature AC、AC→用例、AC→可绑定检查、已定义用例绑定、独立受信通过的用例/需求；同时列全局未映射、范围外、缺规格、缺/无效套件及执行未知。缺规格时 AC 分母未知，缺套件时全量用例分母未知；未获可信执行证明不等于失败或真实未执行。提供与 status 相同的受信 receipt-dir 后可识别已有正式 Feature 验收证据。报告不执行测试、不评价语义或自动计算审美分数，也不证明跨 Feature 组合通过；关键路径及部分失败/阻塞结果继续由现有验证记录和专业验收依据报告。
