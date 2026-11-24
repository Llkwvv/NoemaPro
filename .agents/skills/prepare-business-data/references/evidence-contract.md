# EvidenceItem 与统一交付契约

## 定位

这是本 Skill 的默认技术封装，承接项目已有的“身份、来源、位置、内容类型、原值、解析过程、质量状态”语义。优先映射已有项目合同；不凭此文件变更产品范围、医学规则或建模模式。

机器结构见 [evidence-item.schema.json](evidence-item.schema.json)，使用 JSON Schema 2020-12；[evidence-examples.jsonl](evidence-examples.jsonl)是合成的契约示例，不是实际数据解析成果。结构示例不能替代真实来源验证。

## 对象与字段

| 字段 | 约定 |
| --- | --- |
| schema_version | 当前 1.0；不兼容语义变化须明示，不能只改版本号迁移旧对象 |
| id / kind | 稳定对象身份；schema、record、table、text、image、waveform 六种内容分型 |
| source | 来源身份、URI、版本、格式、data_role、data_kind 与授权用途；文件宜记录内容 SHA-256，数据库另保留实际快照/一致性条件 |
| locator | 按原格式定位，不将所有格式都表示成“第几页”；见下表 |
| content | 文本用 text；记录保留原 JSON 值 value；结构用 columns；表格用 rows 或 payload_ref；图像/波形用 metadata。允许保留原生特有字段，规范化值放 normalized 并说明转换 |
| native_refs | 原始或原生解析结果关联；图像/波形必需，WFDB 须能回到头与信号两部分 |
| provenance | 工具、版本、运行身份、必要配置与实际变换；配置必须去除凭据 |
| quality | success / partial / failed / blocked，问题代码，建模访问边界；partial 明确 usable_scope |

成功只说明当前声明的解析/读取范围成立，不证明临床正确性。规则文件的读取成功不代表规则已通过专业审核。只读头元数据的波形对象需显式记录 values_decoded=false，不能把元数据成功当作信号解码完成。

## 位置语义

| locator.type | 必需表达 |
| --- | --- |
| database | 表；记录/字段使用已声明非空 row_key + declared_key，或快照内 row_ordinal + query_id + snapshot。不同快照的序号不能用于身份合并 |
| csv | record_number 从 1 开始，指源文件逻辑记录（包含首行）；表头身份另行说明。带换行字段不能用物理行号代替 |
| json | RFC 6901 风格 pointer；JSONL/GZ 另保留解压后的逻辑 record_number，原压缩来源版本不丢失 |
| xml | 带位置的 XPath 与需要的命名空间映射；mixed content 与段落属性保留 |
| text | 从 1 开始的包含式行范围；可选字符范围按左闭右开、从 0 开始，且绑定该文字版本 |
| pdf | 页码从 1 开始；bbox 若有，按 [x_min,y_min,x_max,y_max] 并声明单位、原点与页面尺寸。从不同解析器适配时显式转化原生坐标，不猜坐标 |
| spreadsheet | 工作表名及 A1 单元格范围；公式、缓存、合并关系和原单元格类型保持可查 |
| image | 原图帧号，从 0 开始；尺寸/位深/色彩在 metadata；如经旋转缩放需保留回投变换 |
| waveform | 记录、通道、采样率及左闭右开的采样区间；单位、增益/基线、数字/物理模式在 metadata |
| unavailable | 不能可靠定位时写原因；不得标 success 或直接进入可用建模输入 |

PDF 原生 y 轴方向、页号起点各不相同。只有实际得到坐标才填 bbox；页级定位可以保留，但不得冒充行级精确定位。清洗后文字偏移和原文偏移需要转换映射。

## 来源角色与建模访问

source.data_role 区分 business_evidence、schema_reference、rule_reference、terminology、reference_label、validation、heldout。source.data_kind 区分公开、公开脱敏、文献、合成、生产和未知来源；不能因为标准化改变性质。

quality.modeling_access 为 allowed、evaluator_only 或 restricted：
- 参考标注、验证/留出数据只能为 evaluator_only 或 restricted，不能进入建模构造输入。
- failed、blocked 及 unavailable 定位为 restricted。
- partial 除问题原因外还要说明哪些部分可用；即便 allowed，也只能消费已声明可用范围。
- allowed 是在已有授权和数据分工下的交接标记，不授予新的访问、外发、临床使用或跨患者关联权限。

## 文件组织与大数据

实际处理时可在来源之外维护一份运行交付：
- 来源清单：各来源版本/用途/授权、输入范围、成功/失败/未读覆盖和重建依据。
- evidence.jsonl 或按来源分片：共同封装；数据库大表/数值数组通过 payload_ref 指向类型化产物，避免逐行都变成长篇自然语言。
- native/ 与 assets/：确实需要的解析器结构结果和派生资源；原始来源优先引用，不再复制一套大库。
- 未通过项与路线评测结果：不能混在可用结果中不加标记。
- 建模交接说明：见 [modeling-handoff.md](modeling-handoff.md)。

这是产物职责，不要求选型任务预先创建全部目录。派生大文件、模型、缓存和运行快照先加入忽略规则；清理前确认仍有来源、版本和重建路径。保留跨文件引用和分片范围，不把部分分片的成功称为全库成功。

## 校验与质量的关系

validate_evidence.py 校验对象结构、单项位置语义、评测隔离及本次受限批次内 ID 重复。它不读取引用、不证明 source.version 对应实际内容，也不检查关键字/图文/通道是否被正确识别。多分片需另核对跨片身份及 manifest 覆盖；来源定位重放与内容对照是 [quality-gates.md](quality-gates.md)的独立职责。
