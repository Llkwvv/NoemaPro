# 37 项需求实施差距映射（原型候选，非验收）

权威来源：`../03_prototype-design/design.md` 的 37 项映射及对应 Requirement Playground 稳定 ID。代码基线 `c5c7e87c15c6c20fdb78ead9ddeb4010fcd698ce`，原型实现候选；下表是接续任务投影，不改变已确认需求或阶段。所有条目仍须专业完成条件及真实浏览器证据；“已实现片段”仅表示已有代码/逻辑，不能把 37 个条目或 98 项测试视为全部验收通过。正式生产能力单独锁定。

| ID / 需求 | 已实现片段（需继续核实） | 剩余必要工作/验证 |
|---|---|---|
| [business-question](../02_requirement-playground/index.html#business-question) · 中文自由问数与任务引导 | 自然语言入口、来源选择、明确单步查询 | 复杂任务推荐及真实交互回归 |
| [confirm-scope](../02_requirement-playground/index.html#confirm-scope) · 分析条件推荐与确认 | 单步月份/范围澄清、查询条件修改 | 条件来源显式区分及多条件场景 |
| [data-exploration](../02_requirement-playground/index.html#data-exploration) · 自主数据探索 | 来源预览、字段画像、固定版本字段分布预览及带入分析 | 真实浏览器核对完整接续路径 |
| [data-access](../02_requirement-playground/index.html#data-access) · 自助结构化数据接入 | 获准目录、版本、范围；文件/连接器接入演示、重复复用、失败保持 | 真实交互验证；明确仅内置合成源，不是上传 |
| [data-preparation](../02_requirement-playground/index.html#data-preparation) · 分析性数据准备 | 范围筛选、计算字段、显式严格整数转换及失败保留、同源互斥范围纵向合并、按范围聚合预览及关系校验 | 更多类型、通用合并/物化聚合及关联准备规则；真实交互验证 |
| [dataset-lifecycle](../02_requirement-playground/index.html#dataset-lifecycle) · 分析数据集生命周期 | 私有保存、版本固定、刷新成功/失败；定期刷新候选、现有分析/资产固定版本引用影响 | 实际后台刷新另正式工程验证；原型真实交互回归 |
| [ad-hoc-query](../02_requirement-playground/index.html#ad-hoc-query) · 即席查询 | 来源明确查询、固定数据集分组/切片及排序 | 任意获准字段组合和真实交互 |
| [comparison-ranking](../02_requirement-playground/index.html#comparison-ranking) · 对比、趋势与排名分析 | 可比期间、差额、分组及 Top N | 完整趋势、部分月份与贡献路径 |
| [multidimensional-analysis](../02_requirement-playground/index.html#multidimensional-analysis) · 多维分析（OLAP） | 固定数据集二维分组、切片及透视 | 显式上卷下钻已在 Cloud 实测；更多维度适用边界继续复核 |
| [business-analysis-methods](../02_requirement-playground/index.html#business-analysis-methods) · 业务分析方法 | 部分统计、比较、分组及趋势 | 构成贡献与缺依据方法选择 |
| [deep-investigation](../02_requirement-playground/index.html#deep-investigation) · 业务异常与深度数据排查 | 实际样例质量扫描、异常定位、独立异常演示、可下载技术交接摘要；同源固定版本按唯一行号核查差异 | 业务异常综合定位、跨源差异及真实浏览器/文件验证 |
| [statistical-analysis](../02_requirement-playground/index.html#statistical-analysis) · 统计分析 | 描述统计、字段选择、样本不足 | Pearson 相关已实际运行及浏览器核验；缺前提的方法适配继续核查 |
| [analytical-modeling](../02_requirement-playground/index.html#analytical-modeling) · 分析建模 | 独立合成一元线性回归 | 完整参数评估与可见限制 |
| [time-series-forecast](../02_requirement-playground/index.html#time-series-forecast) · 时间序列与预测 | 独立六期预测、滚动误差和不足拒绝 | 观察/预测斜纹区分及真实交互通过；其余输入不足路径继续回归 |
| [human-ai-collaboration](../02_requirement-playground/index.html#human-ai-collaboration) · 人机双向协同分析 | 会话、条件直接编辑、执行版本 | 多模式与直接操作双向完整回归 |
| [guided-investigation](../02_requirement-playground/index.html#guided-investigation) · 多级 AI 执行与用户接管 | 四模式、有限批次、暂停/恢复/停止 | 推荐、复杂歧义及单步接管 |
| [multiple-goals](../02_requirement-playground/index.html#multiple-goals) · 统一上下文与多目标进度 | 目标授权生成三任务及净额依赖/重试；待确认或暂停时独立任务重排、单项取消与依赖隔离 | 单项目标结束恢复已真实验证；更多复杂依赖继续回归 |
| [evidence-view](../02_requirement-playground/index.html#evidence-view) · 计算口径、来源证据与结果呈现 | 执行版本、条件、来源及行号 | 跨视图、图表、报告出口逐项核对 |
| [failure-gaps](../02_requirement-playground/index.html#failure-gaps) · 差异化失败及缺口反馈 | 无记录/未覆盖/缺依据/拒绝/失败及旧结果保留 | 全部异常恢复与联动 |
| [stage-summary](../02_requirement-playground/index.html#stage-summary) · 阶段小结与专题分析报告 | 有效结果报告快照、PDF/DOCX 生成代码 | CSV/PDF/DOCX/TXT 实际下载已通过；复杂未解决项继续核对 |
| [history-csv](../02_requirement-playground/index.html#history-csv) · 分析历史、执行版本与完整导出 | 会话历史、版本、CSV 导出代码 | 持久化/恢复/导出全量权限 |
| [project-analysis](../02_requirement-playground/index.html#project-analysis) · 自由分析与项目化分析 | 自由分析与同源私有组件专题组合、组合成员版本化编辑 | 专题引用分析及固定数据集版本已真实验证；跨身份出口继续核查 |
| [analysis-components](../02_requirement-playground/index.html#analysis-components) · 独立分析组件 | 保存结果、组件版本、非数据集汇总重算；固定数据集分布、分组与专业方法组件参数重算 | 数据集跨版本显式迁移及团队协作、真实交互 |
| [bi-dashboard](../02_requirement-playground/index.html#bi-dashboard) · 自助 BI 报表与交互式仪表板 | 同源组件组合、显式刷新、历史快照、显式编辑组合成员并生成新版本 | 更完整筛选联动、真实交互 |
| [reusable-analysis-plan](../02_requirement-playground/index.html#reusable-analysis-plan) · 可复用分析方案 | 方案保存/重跑、部分参数替换 | 输入替换、准备规则/方法全链 |
| [field-visibility](../02_requirement-playground/index.html#field-visibility) · 精细化数据与操作授权 | 来源有效许可、个人字段拒绝、独立部分、模拟撤销恢复 | 全出口、不可拆分条件、真实浏览器验证 |
| [cross-domain-analysis](../02_requirement-playground/index.html#cross-domain-analysis) · 授权域内多源与跨域联合分析 | 维表关联、缺关系拒绝、独立 j1 联合披露正反例 | 更广联合数据集及资产权限 |
| [result-protection](../02_requirement-playground/index.html#result-protection) · 有效结果与依赖保护 | 失败刷新保持版本、批次依赖、旧报告保留 | 过期响应、复杂依赖失效回归 |
| [asset-collaboration](../02_requirement-playground/index.html#asset-collaboration) · 个人／团队资产协作与版本 | 显式只读/复制/编辑权限和版本 | 团队数据集、联合资产及权限出口 |
| [industry-knowledge](../02_requirement-playground/index.html#industry-knowledge) · 行业分析知识与可复用方案 | 三类行业样例及来源语义 | 行业方案抽象和真实可复用入口 |
| [sales-returns](../02_requirement-playground/index.html#sales-returns) · 门店销售、退货及贡献分析验证 | 整数分销售/退货/净额计算、独立目标对账 | 贡献对账及真实浏览器通过；其余单位和边界继续核查 |
| [inventory-history](../02_requirement-playground/index.html#inventory-history) · 历史库存核查 | 商品门店历史库存路径 | 独立日期范围、负值、开放结束的真实回归 |
| [ecommerce-change](../02_requirement-playground/index.html#ecommerce-change) · 订单型电商变化排查与两层验证 | 支付退款独立发生日期、跨月对账 | 渠道商品多期组合与两层展示 |
| [hr-cost-structure](../02_requirement-playground/index.html#hr-cost-structure) · 人资月度成本复盘 | 部门成本组成、月度金额及人数 | 完整差额对账和避免因果误读 |
| [hr-organization-allocation](../02_requirement-playground/index.html#hr-organization-allocation) · 组织调整复盘与人员配置评估 | 组织流动/配置代表性路径 | 历史归属及可编辑标准完整核查 |
| [hr-performance](../02_requirement-playground/index.html#hr-performance) · 独立绩效分布验证 | 绩效代表性路径、个人字段拒绝 | 分组粒度、来源关系与授权回归 |
| [production-validation](../02_requirement-playground/index.html#production-validation) · 生产级分阶段交付与业务验证体系 | 仅合成原型，逻辑与门禁检查独立 | 正式模型/查询/持久化/安全/交付另阶段验收，禁止在此实现 |

## 接续原则

37 项为原始稳定 ID，后续按证据更新，不以合并、删除或缩减条目获得退出。所有浏览器、实际视觉基线与阶段退出仍未完成。独立可行的实现/逻辑整改先行；实际视觉/浏览器能力的缺失仅隔离相应验证，不放宽门禁。生产验证仅复核原型表达和正式验收边界。
