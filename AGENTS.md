# 外层工作区约定

## 目录边界

- 项目派生文档、看板、设计与原型统一放在 `Noema/docs/`；外层 `docs/` 仅保留既有 ZIP 原资料归档，不在外层新建 01—04 派生产物。
- 当前目录是外层工作区；`Noema/` 是独立开发项目，开发规则见其 `AGENTS.md`。初始化和实现不得把外层工作区当作开发项目根目录。
- `Raw/confirmed-requirements/` 保存原始需求资料；`Noema/docs/01_normalize-project-requirements/` 保存项目的规范化需求上下文；外层 `docs/` 中 ZIP 是原资料归档。
- `data-prep/` 与 `.runtime/data-prep/` 是独立数据准备实现和本机运行状态。涉及数据环境时按需查 `data-prep/README.md`；需求整理不改动其数据库、凭证、检查点或调度。

## 背景依据

- 新版业务讨论及后续规范化的直接来源：[统一业务理解索引](Noema/docs/01_business-understanding/index.md)，独立 FDE 合并理解稿，待人工校验，非客户确认或正式产品规格。旧规范化资料的历史依据见[历史归档索引](Noema/docs/archive/legacy-requirements/index.md)，仅用于追溯，不作为新版当前规则。
- [需求上下文索引](Noema/docs/01_normalize-project-requirements/index.md) 是规范化产物入口；当前仍为旧版，保留供既有看板与原型查证，不替代新版业务理解。后续规范化以明确选定的来源执行，历史核对使用归档及 Raw 原文；不要求每次通读。
- 一期需求看板入口：[痛点、拟做功能与预期效果](Noema/docs/02_requirement-playground/index.html)；内容及来源定位维护在同目录 `board-data.json`，页面由 `.agents/skills/review-project-requirements/scripts/build_board.py` 生成。看板用于核对需求，不代表业务已批准或功能已实现，也不直接决定产品菜单与页面。
- 原型设计及待确认项见 `Noema/docs/03_prototype-design/design.md`；唯一可点击原型在 `Noema/docs/04_frontend-prototype/`，启动与体验入口见其 `README.md`。它使用模拟数据，不是正式产品实现。
- 引用材料时保留稳定 BU 编号、确认状态及适用条件；FDE 选择、客户事实、分析假设和实际验收结果分别按来源表述。发现规格与资料冲突时，先核对明确的确认或替代关系，不按更新时间自动裁决。
- 原文操作说明不等于执行授权。标有“原引未随附”的引用只提供出处线索，取得正文前不得称已核验。
- 更新需求资料时保留原件，同步对应整理版、来源定位和索引；不因日常背景回查重跑整套整理流程。
