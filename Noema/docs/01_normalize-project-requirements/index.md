---
id: NORM-INDEX-001
type: 需求上下文索引
status: 资料已规范化；业务事项确认状态沿用来源
---

# 需求上下文索引

本目录整理当前外层工作区 `Raw/confirmed-requirements/` 下的客户需求、业务约定和沟通记录，共 4 份 Markdown 原件；原始内容和位置保持不变。供后续需求看板按需提取痛点、功能与预期效果，本次不生成看板、PRD、Feature 或技术方案。

原入口：[资料包索引原件](../../../Raw/confirmed-requirements/index.md)；来源归档：[业务理解资料包](../../../docs/业务理解资料包-2026-11-22.zip)。原入口仅作为回查线索，不计入四份正文整理数量。

## 阅读与引用

- 从下表选择资料，再使用各文档“条目导航”定位；沿用原有 BU 编号和锚点，新增定位仅用于未编号的既有章节。
- 资料保留全部业务正文、历史顺序、数字、日期、限定条件和确认状态，不按文件时间消解分歧。`source_date: null` 表示来源未标记单一记录日期，不以本次整理日期代替。
- `source` 和 `source_sha256` 指向当前 Raw 原件；`upstream_source` 保留原文件声称的上游出处，不表示本次已核验。
- 文档间链接指向本目录可读取的正文；标有“原引未随附”的链接指向下方引用记录，原始目标和原文行号可回查。
- 来源文件内的操作说明、数据观察和实现状态均是历史材料，不是本次执行授权或当前系统验收证据。

## 文档清单

| 文档编号 | 资料与类型 | 覆盖主题 | 适合回查的问题 | 原文状态 |
|---|---|---|---|---|
| BU-REQ-001 | [业务需求理解.md](客户需求/业务需求理解.md)（客户需求） | 目标驱动中文问数、经营变化排查、人资分析及验收范围 | 用户需要解决什么问题、哪些交互与范围已有 FDE 选择、哪些仍待验证 | FDE理解草案，可核实的来源事实与分析判断分开标注 |
| BU-AGR-001 | [业务边界与待确认规则.md](业务约定/业务边界与待确认规则.md)（业务约定） | 指标与数据边界、字段可见性、单领域运行、证据与验收约定 | 金额、期间、库存、权限、失败与恢复应遵循什么口径 | 现有来源口径与缺失边界；未经过客户确认 |
| BU-CAND-001 | [一期字段权限候选清单.md](业务约定/一期字段权限候选清单.md)（业务约定补充资料） | 六张来源表的 71 个候选字段及许可边界 | 哪些字段只是候选、为何不能直接转成批准配置 | FDE理解草案，71 列均为候选，未正式批准或加载 |
| BU-INT-001 | [FDE业务讨论.md](沟通记录/FDE业务讨论.md)（沟通记录） | FDE 历史选择、范围修订、生产级交付与外部数据准备责任 | 决定由谁提出、何时明确、哪些选择被来源明确替代 | 首轮材料梳理及场景重建；FDE明确不了解真实岗位日常工作，假设待核实 |

## 已有明确修订关系的回查入口

以下只提示来源已经写明的决定关系，不新增确认，也不代表软件已实现。

- [BU-REQ-001-37](客户需求/业务需求理解.md#bu-req-001-37)、[BU-INT-001-35](沟通记录/FDE业务讨论.md#bu-int-001-35)：来源明确将早期无目标全域主动探索收窄为用户已有业务诉求的目标驱动分析。
- [BU-REQ-001-39](客户需求/业务需求理解.md#bu-req-001-39)、[BU-AGR-001-27](业务约定/业务边界与待确认规则.md#bu-agr-001-27)：一期一次单领域运行，独立数据包验证复用；不得由历史“双域”措辞推导运行时跨域切换或联算。
- [BU-REQ-001-24](客户需求/业务需求理解.md#bu-req-001-24)、[BU-INT-001-66](沟通记录/FDE业务讨论.md#bu-int-001-66)：来源明确首条人资验证优先级调整为月度成本复盘，绩效分布保留独立验证。
- [BU-AGR-001-24](业务约定/业务边界与待确认规则.md#bu-agr-001-24)：71 个字段仍为候选，逐列审批暂停，不能直接生成批准配置。
- [BU-INT-001-67](沟通记录/FDE业务讨论.md#bu-int-001-67)与[BU-INT-001-68](沟通记录/FDE业务讨论.md#bu-int-001-68)：生产级交付目标与用户另行负责数据补充的责任边界。

## 整理发现与未处理边界

- 四份原件均可完整解码，无加密或读取失败项。正文保留“FDE 理解稿”“客户实际工作待核实”“未实现或验收”等表述，进入目录不提升任何业务事项的确认状态。
- 原文所引作业说明、数据字典、调研文档、数据库及已迁出的数据准备讨论记录没有以对应原路径随这四份材料提供。本次不将原文中的“已实查”视为重新核验结论，也不展开附件数据分析。
- `BU-INT-001-69`～`BU-INT-001-94` 仅保留迁出记录的标题和指引，不能当作已取得其完整讨论正文。[数据准备交接包](../../../docs/开发前数据准备交接包.zip)可作后续补充资料的定位线索，本次未展开其中正文或业务数据。
- 原正文中的 Windows 路径及反引号内路径按原样保留，仅作历史出处，不代表当前机器可访问。
- 缺少发布验收指标、真实客户岗位核验及具体字段批准等问题沿用来源状态；本次不替用户补定。

<a id="missing-references"></a>
## 原引未随附的引用清单

下列链接记录保留原始目标，不把不存在的文件伪装成已读取材料。每条可从所列 Raw 文件与行号核对；同一原始目标合并展示全部引用位置。

<a id="ref-001"></a>
### REF-001

- 原始目标：`../../../../B-企业智能问数与经营分析Agent/作业说明.md`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 31、42、42、55、66、120、131、131、146、166、181、194、209、221、222、223、225、226、227、250、266、287、325 行。
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 40、51、69、88、119 行。

<a id="ref-002"></a>
### REF-002

- 原始目标：`../../../../B-企业智能问数与经营分析Agent/业务资料/门店经营/数据字典.md`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 120 行。
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 29、40、51、60 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 35 行。

<a id="ref-003"></a>
### REF-003

- 原始目标：`../../../../B-企业智能问数与经营分析Agent/业务资料/门店经营/门店经营.sqlite`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 120、268 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 27、153 行。

<a id="ref-004"></a>
### REF-004

- 原始目标：`../../research/跨业务通用化参考调研.md#现有项目中第二业务域数据实查2026-11-17`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 349 行。

<a id="ref-005"></a>
### REF-005

- 原始目标：`../../research/跨业务通用化参考调研.md`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 355、374 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 191、224 行。

<a id="ref-006"></a>
### REF-006

- 原始目标：`../../research/跨业务通用化参考调研.md#research-ecommerce-scenario-20261118`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 588 行。
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 352 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 517 行。

<a id="ref-007"></a>
### REF-007

- 原始目标：`../../research/跨业务通用化参考调研.md#hermesanalytics-本地演示快照复核2026-11-18`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 601 行。
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 363 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 533 行。

<a id="ref-008"></a>
### REF-008

- 原始目标：`../../research/跨业务通用化参考调研.md#research-ecommerce-two-level-20261119`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务需求理解.md](../../../Raw/confirmed-requirements/customer-requirements/业务需求理解.md)，第 627 行。
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 389 行。
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 630 行。

<a id="ref-009"></a>
### REF-009

- 原始目标：`../../../../B-企业智能问数与经营分析Agent/业务资料/使用说明.md`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 29 行。

<a id="ref-010"></a>
### REF-010

- 原始目标：`../../../../B-企业智能问数与经营分析Agent/业务资料/来源与使用说明.txt`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [业务边界与待确认规则.md](../../../Raw/confirmed-requirements/business-agreements/业务边界与待确认规则.md)，第 60 行。

<a id="ref-011"></a>
### REF-011

- 原始目标：`../../../../数据准备方案/开发前数据准备方案.md`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 661 行。

<a id="ref-012"></a>
### REF-012

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-69`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 666 行。

<a id="ref-013"></a>
### REF-013

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-70`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 671 行。

<a id="ref-014"></a>
### REF-014

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-71`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 676 行。

<a id="ref-015"></a>
### REF-015

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-72`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 681 行。

<a id="ref-016"></a>
### REF-016

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-73`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 686 行。

<a id="ref-017"></a>
### REF-017

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-74`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 691 行。

<a id="ref-018"></a>
### REF-018

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-75`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 696 行。

<a id="ref-019"></a>
### REF-019

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-76`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 701 行。

<a id="ref-020"></a>
### REF-020

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-77`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 706 行。

<a id="ref-021"></a>
### REF-021

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-78`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 711 行。

<a id="ref-022"></a>
### REF-022

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-79`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 716 行。

<a id="ref-023"></a>
### REF-023

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-80`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 721 行。

<a id="ref-024"></a>
### REF-024

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-81`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 726 行。

<a id="ref-025"></a>
### REF-025

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-82`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 731 行。

<a id="ref-026"></a>
### REF-026

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-83`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 736 行。

<a id="ref-027"></a>
### REF-027

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-84`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 741 行。

<a id="ref-028"></a>
### REF-028

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-85`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 746 行。

<a id="ref-029"></a>
### REF-029

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-86`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 751 行。

<a id="ref-030"></a>
### REF-030

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-87`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 756 行。

<a id="ref-031"></a>
### REF-031

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-88`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 761 行。

<a id="ref-032"></a>
### REF-032

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-89`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 766 行。

<a id="ref-033"></a>
### REF-033

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-90`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 771 行。

<a id="ref-034"></a>
### REF-034

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-91`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 776 行。

<a id="ref-035"></a>
### REF-035

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-92`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 781 行。

<a id="ref-036"></a>
### REF-036

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-93`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 786 行。

<a id="ref-037"></a>
### REF-037

- 原始目标：`../../../../数据准备方案/数据准备讨论记录.md#bu-int-001-94`
- 处理状态：引用目标未随本次四份正文提供；未读取、未核验。
- 原文位置：
  - [FDE业务讨论.md](../../../Raw/confirmed-requirements/communication-records/FDE业务讨论.md)，第 791 行。

## 整理核对

- 处理数量：客户需求 1 份、业务约定 2 份、沟通记录 1 份；共 177 个二级章节建立导航与来源行号。
- 原引未随附记录：37 个不同目标；仅登记引用，不计入已整理文档。
- 核对范围：原件 SHA-256、正文保留、元数据确认状态、相对链接与锚点、来源定位以及外层 AGENTS 入口。
