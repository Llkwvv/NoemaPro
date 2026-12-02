---
id: BU-INDEX-002
type: 需求上下文索引
origin_kind: analysis
source: "../01_business-understanding/index.md"
source_sha256: "342b927774160b0bce3edbdeb317256c9df7cae727dec9cd6b52efc4fbfa79e6"
source_date: null
participants: [FDE, ChatGPT]
topics: [统一业务理解, 资料路由, 来源追溯, 待核实]
status: FDE 新旧合并业务理解稿；合并与文档检查完成后待 FDE 校验
source_commit: "277d4138436f7d1056ff5317738abbdf1375374b"
upstream_source: "NoemaPro 项目 FDE 对话 Q01～Q13、M00～M10；旧版规范化归档正文、Raw 索引、看板和原型决定（逐条来源见正文）"
upstream_source_sha256: null
---

# NoemaPro 规范化需求上下文索引

## 本次规范化输入与使用方式

- 唯一直接来源：[独立化后的业务理解索引](../01_business-understanding/index.md)，目录 `Noema/docs/01_business-understanding/`；用户明确选择该来源并授权原位更新现有规范化产物。读取三份 Markdown 正文，保留全部 73 条新版稳定编号；来源索引用于路由，不重复算作第四份业务正文。
- Raw 目录存在历史原件，本次没有选作直接来源；历史归档、旧看板、原型和外部数据准备材料不纳入重新整理。它们仅作为上游证据或旧路径兼容的定位依据。未重新读取原始业务数据或缺失附件，未进行客户访谈、业务确认或软件验收。
- 来源固定提交：`277d4138436f7d1056ff5317738abbdf1375374b`。下表 SHA-256 取自实际源文件字节；每个规范化条目含对应源文件行号及稳定锚点。正文保留原意与确认状态，来源元数据移至 `upstream_source` 等字段。
- 本索引是后续需求看板的规范化资料入口。按主题定位正文，必要时回查独立业务理解或其历史证据；不将规范化等同客户批准、产品规格、正式分期或功能验收。

| 直接来源 | 输出 | 源文件 SHA-256 |
| --- | --- | --- |
| [客户需求/业务需求理解.md](../01_business-understanding/客户需求/业务需求理解.md) | [规范化正文](客户需求/业务需求理解.md) | `2ac8e5af00db6852b662031a19cb6fffabae8133d6cae447282b60bb5fbe8a28` |
| [业务约定/业务边界与待确认规则.md](../01_business-understanding/业务约定/业务边界与待确认规则.md) | [规范化正文](业务约定/业务边界与待确认规则.md) | `97e7b8b84d58d595a02326cefba44f7240f8031db219afc510d95b4683882913` |
| [沟通记录/FDE业务讨论.md](../01_business-understanding/沟通记录/FDE业务讨论.md) | [规范化正文](沟通记录/FDE业务讨论.md) | `dc5384c006b82750e186fad397e0cc9e719954b5f4508c9eac7d41a34eb907eb` |
| [源索引](../01_business-understanding/index.md) | 本索引（路由，不计为正文） | `342b927774160b0bce3edbdeb317256c9df7cae727dec9cd6b52efc4fbfa79e6` |

## 当前背景与成熟度

本资料包以 FDE 与 ChatGPT 的 Q01～Q13、M00～M10 以及旧版有效资料合并而成。产品方向：自助式智能数据分析平台，核心价值为自主探索与发现数据价值，主要服务业务人员和数据分析人员。支持双分析起点、人机协同、数据接入准备及数据集生命周期、八类专业分析、获准跨域联合分析、多级 AI 执行、默认拒绝与多层级授权继承、自由与项目化分析、资产协作、行业分析方案及业务验证体系。保留生产级质量目标，完整规划并重新确定阶段交付。

**状态：新旧业务理解合并稿，M00～M10 总体原则已确认，待 FDE 校验。** 用于后续 Playground 的规范化需求上下文入口，非客户已批准需求、PRD、产品规格、一期承诺或实际验收。原件、旧规范化资料、看板、原型决定及代码保留；历史适用条件与明确替代关系见正文。

## 资料独立性与历史证据边界

本资料包的三份规范化正文直接保留当前 FDE 业务理解，业务规则、行业口径、验证场景和确认状态均在本目录内陈述。阅读当前业务不要求回查历史资料。历史来源链接仅用于查证原文、数据观察、决策演变及替代关系，不作为补全当前规则的隐含前提。

旧版规范化资料已完整归档至 [历史资料索引](../archive/legacy-requirements/index.md)（4份正文及1份索引），原 Raw 文件保留；归档前固定提交为 `1aab7ccd4ce6d679abe2f419f7c909605e6f4f64`。本目录历史旧条目链接指向归档，旧看板及原型决定的引用固定到归档前 Git 版本，不依赖后续重生成文件。本次已按独立化业务理解更新规范化目录；旧规则只在历史归档及旧锚点兼容入口回查，不替代新版规则。未取得的原始数据、附件及真实业务事实仍待核实。

## 正文清单及阅读路由

| 编号 | 文档及类型 | 来源与状态 | 主题及适合回查的问题 |
| --- | --- | --- | --- |
| BU-REQ-002 | [业务需求理解.md](客户需求/业务需求理解.md)（客户需求） | FDE 方向及有效旧规则；合并稿 | 产品定位、两类用户、分析全过程、候选工作场景、痛点与预期 |
| BU-AGR-002 | [业务边界与待确认规则.md](业务约定/业务边界与待确认规则.md)（业务约定） | FDE 确认方向、历史规则和待核实细则 | 权限、AI 自主度、数据与资产、产品职责、交付边界、旧版冲突线索 |
| BU-INT-002 | [FDE业务讨论.md](沟通记录/FDE业务讨论.md)（沟通记录） | 真实 FDE—ChatGPT 讨论摘要 | Q01～Q13、M00～M10、授权、189条来源逐项映射、71候选字段 |

根据问题先读下表的对应主题，再按稳定条目锚点定位；不必通读全部正文。引用时保留性质、适用条件及确认状态。

| 讨论 | 确认方向 | 需求 | 边界 | 原讨论 |
| --- | --- | --- | --- | --- |
| Q01 分析起点 | 两种分析起点并存 | [REQ-01](客户需求/业务需求理解.md#bu-req-002-01) | [AGR-01](业务约定/业务边界与待确认规则.md#bu-agr-002-01) | [Q01](沟通记录/FDE业务讨论.md#bu-int-002-01) |
| Q02 用户与 AI 的分工 | 人机协同分析 | [REQ-02](客户需求/业务需求理解.md#bu-req-002-02) | [AGR-02](业务约定/业务边界与待确认规则.md#bu-agr-002-02) | [Q02](沟通记录/FDE业务讨论.md#bu-int-002-02) |
| Q03 核心服务对象 | 业务人员与数据分析人员并重（讨论按 C 收敛） | [REQ-03](客户需求/业务需求理解.md#bu-req-002-03) | [AGR-03](业务约定/业务边界与待确认规则.md#bu-agr-002-03) | [Q03](沟通记录/FDE业务讨论.md#bu-int-002-03) |
| Q04 排查深度 | 业务分析与深度数据问题排查 | [REQ-04](客户需求/业务需求理解.md#bu-req-002-04) | [AGR-04](业务约定/业务边界与待确认规则.md#bu-agr-002-04) | [Q04](沟通记录/FDE业务讨论.md#bu-int-002-04) |
| Q05 数据获取与准备 | 自助数据接入与分析性数据准备 | [REQ-05](客户需求/业务需求理解.md#bu-req-002-05) | [AGR-05](业务约定/业务边界与待确认规则.md#bu-agr-002-05) | [Q05](沟通记录/FDE业务讨论.md#bu-int-002-05) |
| Q06 数据集生命周期 | 完整的分析数据集生命周期 | [REQ-06](客户需求/业务需求理解.md#bu-req-002-06) | [AGR-06](业务约定/业务边界与待确认规则.md#bu-agr-002-06) | [Q06](沟通记录/FDE业务讨论.md#bu-int-002-06) |
| Q07 长期分析能力 | 综合专业数据分析平台 | [REQ-07](客户需求/业务需求理解.md#bu-req-002-07) | [AGR-07](业务约定/业务边界与待确认规则.md#bu-agr-002-07) | [Q07](沟通记录/FDE业务讨论.md#bu-int-002-07) |
| Q08 分析成果与复用 | 完整的可复用分析体系 | [REQ-08](客户需求/业务需求理解.md#bu-req-002-08) | [AGR-08](业务约定/业务边界与待确认规则.md#bu-agr-002-08) | [Q08](沟通记录/FDE业务讨论.md#bu-int-002-08) |
| Q09 AI 执行边界 | 多级自主执行与用户灵活控制 | [REQ-02](客户需求/业务需求理解.md#bu-req-002-02) | [AGR-09](业务约定/业务边界与待确认规则.md#bu-agr-002-09) | [Q09](沟通记录/FDE业务讨论.md#bu-int-002-09) |
| Q10 权限与共享 | 完整的精细化权限体系 | [REQ-09](客户需求/业务需求理解.md#bu-req-002-09) | [AGR-10](业务约定/业务边界与待确认规则.md#bu-agr-002-10) | [Q10](沟通记录/FDE业务讨论.md#bu-int-002-10) |
| Q11 分析工作的组织 | 自由分析与项目化分析并存 | [REQ-10](客户需求/业务需求理解.md#bu-req-002-10) | [AGR-11](业务约定/业务边界与待确认规则.md#bu-agr-002-11) | [Q11](沟通记录/FDE业务讨论.md#bu-int-002-11) |
| Q12 建设策略 | 完整规划，分阶段交付 | [REQ-11](客户需求/业务需求理解.md#bu-req-002-11) | [AGR-12](业务约定/业务边界与待确认规则.md#bu-agr-002-12) | [Q12](沟通记录/FDE业务讨论.md#bu-int-002-12) |
| Q13 行业定位 | 通用分析平台与行业分析方案 | [REQ-12](客户需求/业务需求理解.md#bu-req-002-12) | [AGR-13](业务约定/业务边界与待确认规则.md#bu-agr-002-13) | [Q13](沟通记录/FDE业务讨论.md#bu-int-002-13) |

Q03 是 FDE 自由陈述并在后续按两类核心用户收敛，不记录成用户实际点击 C 的独立答复。Q12 分阶段交付不等于确认候选四阶段顺序。其他选项已确认的是长期方向，而不是后续细则。

## 合并后的主题路由

| 需要理解的问题 | 正文定位 |
| --- | --- |
| 产品定位、角色、双起点、AI、专业分析能力、资产、阶段 | [需求01～13](客户需求/业务需求理解.md#bu-req-002-01)、[约定01～16](业务约定/业务边界与待确认规则.md#bu-agr-002-01) |
| 生产级目标、原必需场景和实际验证边界 | [REQ14](客户需求/业务需求理解.md#bu-req-002-14)、[AGR23](业务约定/业务边界与待确认规则.md#bu-agr-002-23) |
| 门店零售业务场景及历史样本口径 | [REQ15](客户需求/业务需求理解.md#bu-req-002-15)、[AGR24](业务约定/业务边界与待确认规则.md#bu-agr-002-24) |
| 电商两层验证及历史支付退款口径 | [REQ16](客户需求/业务需求理解.md#bu-req-002-16)、[AGR25](业务约定/业务边界与待确认规则.md#bu-agr-002-25) |
| 人资月度成本、组织配置、绩效及历史归属 | [REQ17](客户需求/业务需求理解.md#bu-req-002-17)、[AGR26](业务约定/业务边界与待确认规则.md#bu-agr-002-26) |
| 跨域、行业方案及未来行业验证 | [REQ18](客户需求/业务需求理解.md#bu-req-002-18)、[AGR21](业务约定/业务边界与待确认规则.md#bu-agr-002-21) |
| 中文问数、条件推荐、自适应解释、AI确认 | [AGR17](业务约定/业务边界与待确认规则.md#bu-agr-002-17)、[AGR09](业务约定/业务边界与待确认规则.md#bu-agr-002-09) |
| 统一上下文、多目标、进度 | [AGR18](业务约定/业务边界与待确认规则.md#bu-agr-002-18) |
| 历史归并、版本、有效结果、依赖及异常 | [AGR19](业务约定/业务边界与待确认规则.md#bu-agr-002-19) |
| 正确计算、证据、CSV、PDF、Word、小结 | [AGR20](业务约定/业务边界与待确认规则.md#bu-agr-002-20) |
| 默认拒绝、有效授权、资产协作、历史候选 | [AGR10](业务约定/业务边界与待确认规则.md#bu-agr-002-10)、[AGR22](业务约定/业务边界与待确认规则.md#bu-agr-002-22)、[AGR27](业务约定/业务边界与待确认规则.md#bu-agr-002-27) |
| 新旧冲突替代关系与待确认事项 | [AGR15](业务约定/业务边界与待确认规则.md#bu-agr-002-15)、[AGR16](业务约定/业务边界与待确认规则.md#bu-agr-002-16) |
| M00～M10 决定、第三步授权、逐条覆盖追溯 | [INT16～26](沟通记录/FDE业务讨论.md#bu-int-002-16)、[INT27](沟通记录/FDE业务讨论.md#bu-int-002-27)、[INT28](沟通记录/FDE业务讨论.md#bu-int-002-28) |

## 合并原则与来源覆盖

| 决定 | 内容 | 讨论 |
| --- | --- | --- |
| M00 | 独立数据准备排除：BU-INT-001-69～94 不迁入产品业务需求、不作为产品遗漏或待确认需求；保留历史原件。INT68 的责任边界仍有效：外部准备与产品自助准备不同。原详细记录及 ZIP 不在当前 Git 树，未重新取得；仅按需回查相关数据和行业知识。 | [INT16](沟通记录/FDE业务讨论.md#bu-int-002-16) |
| M01 | 双分析起点：旧仅目标驱动替代；目标路径保留，用户主动选择获准数据探索，不恢复无授权全域扫描。 | [INT17](沟通记录/FDE业务讨论.md#bu-int-002-17) |
| M02 | 人机协同：不再限制只能通过聊天改条件；共用上下文与结果，直接操作仍须明确新增／更新和目标，证据、版本保护继续有效。 | [INT18](沟通记录/FDE业务讨论.md#bu-int-002-18) |
| M03 | AI 执行：逐步确认保留为一种模式；计划确认、风险动态确认和目标授权允许在授权内连续执行；具体风险细则待定。 | [INT19](沟通记录/FDE业务讨论.md#bu-int-002-19) |
| M04 | 自助数据接入：结构化接入及分析性准备替代仅预备数据限制，不自动批准非结构化 RAG 或生产写回。 | [INT20](沟通记录/FDE业务讨论.md#bu-int-002-20) |
| M05 | 跨业务域分析：允许有可靠关系、可比粒度期间口径及有效联合计算／披露授权的跨域分析；不强拼、保留独立验证。 | [INT21](沟通记录/FDE业务讨论.md#bu-int-002-21) |
| M06 | 默认授权：没有有效授权默认拒绝；支持多层级授权、批量配置和继承；原型全字段可见是历史模拟范围，候选字段未审批。具体冲突规则等待定。 | [INT22](沟通记录/FDE业务讨论.md#bu-int-002-22) |
| M07 | 资产协作：只读、复制和明确授权编辑并存，个人与团队资产、操作独立授权、版本及历史保护。具体默认角色、并发等细则待定。 | [INT23](沟通记录/FDE业务讨论.md#bu-int-002-23) |
| M08 | 生产级与分期：继承生产级目标和有效能力、验证场景，不直接沿用原一期范围；分期与实际生产验收标准待定。 | [INT24](沟通记录/FDE业务讨论.md#bu-int-002-24) |
| M09 | 继承规则：完整继承仍有效的业务意图、具体行为与约束，去重并适配新版；原型具体布局、视觉、位置保留历史，不固定新设计。 | [INT25](沟通记录/FDE业务讨论.md#bu-int-002-25) |
| M10 | 行业与验证：保留有效行业口径和验证场景，通用能力与行业知识分离，逐步沉淀可配置可复用行业方案；跨域候选及阶段待定。 | [INT26](沟通记录/FDE业务讨论.md#bu-int-002-26) |

覆盖范围：旧版43需求、34业务约定、94沟通、6候选条目、14看板、24原型决定，共215条来源记录；其中189条逐条映射到合并、历史保留或待核实落点，26条外部数据准备记录按M00明确排除。71个字段为历史候选，不自动授权，逐列定位附在[覆盖追溯](沟通记录/FDE业务讨论.md#bu-int-002-28)。这是文档来源覆盖，不是215项独立功能、客户确认或产品运行通过；不宣称原引未随附的文件已核验。

## 主要待核实事项

[AGR16 待确认事项](业务约定/业务边界与待确认规则.md#bu-agr-002-16) 与 [REQ13 候选工作场景](客户需求/业务需求理解.md#bu-req-002-13)：实际岗位职责、痛点频次、指标定义、真实授权及派生披露、具体AI执行风险、资产生命周期、专业分析方法深度、跨域案例、行业方案维护、具体分期和生产验收标准仍待确定。原始数据库、上游作业和数据字典、历史研究快照、实际软件运行未重新核验；外部数据准备记录不再是产品需求缺口。历史样本数值与原型模拟数据及新运行数据必须区分。

## 保留的旧版资料及追溯依据

- [旧版规范化历史归档索引](../archive/legacy-requirements/index.md)：旧正文、字段候选、历史沟通、缺失原引；原始依据见该索引及 [Raw 原始索引](../../../Raw/confirmed-requirements/index.md)。
- [旧版看板数据](https://github.com/Llkwvv/NoemaPro/blob/1aab7ccd4ce6d679abe2f419f7c909605e6f4f64/Noema/docs/02_requirement-playground/board-data.json)：14组历史梳理，链接固定至旧版本，不是新版看板。
- [原型设计及24项决定](https://github.com/Llkwvv/NoemaPro/blob/1aab7ccd4ce6d679abe2f419f7c909605e6f4f64/Noema/docs/03_prototype-design/design.md#current-decisions)、[原型入口](https://github.com/Llkwvv/NoemaPro/blob/1aab7ccd4ce6d679abe2f419f7c909605e6f4f64/Noema/docs/04_frontend-prototype/README.md)：固定历史版本，仅供回查；具体布局视觉留后续设计，原型不等于新版实现。
- [独立数据准备工程说明](../../../data-prep/README.md)：与产品内自助准备分开，按需回查验证环境，不纳入产品功能直接合并。

## 后续使用

先由 FDE 校验本合并稿的角色、任务、痛点与辅助对应、有效规则、行业知识、替代关系及待确认事项。后续制作需求 Playground 时以本规范化索引为资料入口，按问题读取对应正文及其直接来源，不要求反复通读历史。当前明确替代关系用于新版业务讨论，旧版原件和历史决定不删除；正式实现仍按后续确认的 PRD、Spec、Feature Map 与授权执行。本轮仅执行需求规范化，不运行 Playground、不生成页面、PRD、Spec、原型或代码。

## 旧版引用兼容与后续看板边界

原规范化文件路径继续存在，旧 BU-001 编号、旧缺失引用 REF-001～037 等锚点均保留为历史跳转入口，直接指向[独立历史归档索引](../archive/legacy-requirements/index.md)及对应原条目。旧[字段候选路径](业务约定/一期字段权限候选清单.md)仅为兼容页，不计入当前三份正文。归档保留旧文件原 blob SHA 和归档前固定版本，Raw 原件及业务理解来源原件未修改。

已核对旧看板的四个来源 SHA-256 均与本次更新前的旧规范化文件完全一致。旧看板仍引用旧文件路径和旧来源 SHA-256；本次不修改或重建旧看板、原型及其哈希。旧哈希不是当前规范化正文的哈希，不能声称旧看板通过新版来源指纹校验或已基于新版生成。需要复核旧看板时按历史归档及[归档前固定 Git 版本](https://github.com/Llkwvv/NoemaPro/tree/277d4138436f7d1056ff5317738abbdf1375374b/Noema/docs/01_normalize-project-requirements)查证；新版看板另行执行 `review-project-requirements`。

本次没有直接来源正文读取失败；源材料原有的待确认事项、37条原引未随附登记、两份未入库 ZIP 和数据/业务核验限制仍按来源与归档说明保留。旧 26 条外部数据准备记录不进入当前业务需求；71 列仍为历史候选。

## 历史引用兼容入口（不是当前需求正文）

下列旧锚点仅供未更新的旧看板、旧原型及历史链接定位。旧版原文与原确认状态见独立历史归档；这些入口不是本次新增业务条目、当前权限配置或仍有效的旧规则。当前需求以[当前索引](index.md)为准。

<a id="missing-references"></a>
- [MISSING-REFERENCES · 回查历史原条目](../archive/legacy-requirements/index.md#missing-references)
<a id="ref-001"></a>
- [REF-001 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-001)
<a id="ref-002"></a>
- [REF-002 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-002)
<a id="ref-003"></a>
- [REF-003 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-003)
<a id="ref-004"></a>
- [REF-004 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-004)
<a id="ref-005"></a>
- [REF-005 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-005)
<a id="ref-006"></a>
- [REF-006 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-006)
<a id="ref-007"></a>
- [REF-007 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-007)
<a id="ref-008"></a>
- [REF-008 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-008)
<a id="ref-009"></a>
- [REF-009 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-009)
<a id="ref-010"></a>
- [REF-010 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-010)
<a id="ref-011"></a>
- [REF-011 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-011)
<a id="ref-012"></a>
- [REF-012 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-012)
<a id="ref-013"></a>
- [REF-013 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-013)
<a id="ref-014"></a>
- [REF-014 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-014)
<a id="ref-015"></a>
- [REF-015 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-015)
<a id="ref-016"></a>
- [REF-016 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-016)
<a id="ref-017"></a>
- [REF-017 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-017)
<a id="ref-018"></a>
- [REF-018 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-018)
<a id="ref-019"></a>
- [REF-019 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-019)
<a id="ref-020"></a>
- [REF-020 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-020)
<a id="ref-021"></a>
- [REF-021 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-021)
<a id="ref-022"></a>
- [REF-022 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-022)
<a id="ref-023"></a>
- [REF-023 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-023)
<a id="ref-024"></a>
- [REF-024 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-024)
<a id="ref-025"></a>
- [REF-025 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-025)
<a id="ref-026"></a>
- [REF-026 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-026)
<a id="ref-027"></a>
- [REF-027 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-027)
<a id="ref-028"></a>
- [REF-028 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-028)
<a id="ref-029"></a>
- [REF-029 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-029)
<a id="ref-030"></a>
- [REF-030 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-030)
<a id="ref-031"></a>
- [REF-031 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-031)
<a id="ref-032"></a>
- [REF-032 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-032)
<a id="ref-033"></a>
- [REF-033 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-033)
<a id="ref-034"></a>
- [REF-034 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-034)
<a id="ref-035"></a>
- [REF-035 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-035)
<a id="ref-036"></a>
- [REF-036 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-036)
<a id="ref-037"></a>
- [REF-037 · 回查历史原条目](../archive/legacy-requirements/index.md#ref-037)

## 原作业原件恢复（2026-12-02）

见 [业务理解索引的原作业覆盖核查](../01_business-understanding/index.md#2026-12-02-原作业原件恢复与覆盖核查) 及 [教师原始资料归档](../../../Raw/assignment-B/README.md)。本轮补充原作业细则的权威来源及覆盖映射，未重跑或改写 73 条既有规范化正文；新版看板与正式验收须同时继承上述补充细则，不把原作业必做能力延期为无交付承诺的可选项。尚未完成正式规格及运行验收。
