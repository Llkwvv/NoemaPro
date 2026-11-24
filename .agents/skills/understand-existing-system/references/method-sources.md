# 本地方法索引与融合边界

相关上游原文已一次性下载到本项目的 [本地资料目录](../../../vendor/existing-system-methods/README.md)，包括原始 Skill、所选目录的配套文件及许可证。运行时通过下表读取本地原文，不需要访问 GitHub。

原文保持下载时的字节内容。固定提交、来源路径和文件校验值见 [SOURCES.json](../../../vendor/existing-system-methods/SOURCES.json)；更新不会自动发生。上游地址只用于来源追溯，不是运行入口。

| 本地参考 | 吸收的做法 | 本技能的取舍 |
|---|---|---|
| [Matt Pocock / domain-modeling](../../../vendor/existing-system-methods/mattpocock-skills/skills/engineering/domain-modeling/SKILL.md) | 澄清术语，用具体场景检验理解，核对用户陈述与代码 | 产物是现有系统参考资料；沿用已有术语和架构文档，不强制另建 GLOSSARY 或 ADR |
| [Matt Pocock / grilling](../../../vendor/existing-system-methods/mattpocock-skills/skills/productivity/grilling/SKILL.md) | 先查可获取事实，按问题依赖逐步讨论 | 面向 FDE 的知识缺口，不穷尽设计决策树，不代替客户回答，不默认调用子代理 |
| [Matt Pocock / grill-with-docs](../../../vendor/existing-system-methods/mattpocock-skills/skills/engineering/grill-with-docs/SKILL.md) | 将追问与业务概念澄清组合 | 用本入口组织两种方法，不自动执行上游的技能调用指令 |
| [Matt Pocock / to-spec](../../../vendor/existing-system-methods/mattpocock-skills/skills/engineering/to-spec/SKILL.md) | 对照讨论如何转成开发依据 | 仅保留原文供参考；新的需求与规格继续按项目已有流程落盘，本技能不触发该步骤 |
| [GitHub Spec Kit / existing projects](../../../vendor/existing-system-methods/spec-kit/docs/guides/existing-projects.md) | 复用现有工程约束，围绕有边界的改动开展工作 | 这是指南文档；不把全量逆向建档设为开始开发的前提，不运行其中的初始化命令 |
| [Superpowers / brainstorming](../../../vendor/existing-system-methods/superpowers/skills/brainstorming/SKILL.md) | 先读相关材料与代码，再问尚未明确的问题 | 本技能终点是现状理解与参考资料，不接管方案设计、实施计划或可视化服务 |

术语与决策格式按需查阅本地 [GLOSSARY-FORMAT.md](../../../vendor/existing-system-methods/mattpocock-skills/skills/engineering/domain-modeling/GLOSSARY-FORMAT.md) 和 [ADR-FORMAT.md](../../../vendor/existing-system-methods/mattpocock-skills/skills/engineering/domain-modeling/ADR-FORMAT.md)。本项目的实际资料结构仍以 [输出约定](output-contract.md) 为准。

资料范围、状态和按需读取方式依据用户于 2026-10-23 确认的分工：现有业务梳理独立于新需求落盘规范，通过项目 AGENTS.md 提供参考入口。

与同项目工作流的关系：

- `understand-business` 用于初步想法、工作资料和业务数据驱动的业务探索，交付后续 Playground 所需资料。
- 本技能以已有源码工程为锚，交付当前业务与实现的独立参考资料；不替换上述业务探索包。
- `product-prd`、`product-spec`、`feature-spec-planning` 继续负责新的需求与规格。它们可按项目 AGENTS 约定读取现状资料，无须改写自身输出结构。
- `maintain-project` 负责实际变更；变更影响现状说明时，沿项目资料入口更新相关内容。单纯回查不重新触发全面梳理。

上游原文中的远程链接、其他技能名和可执行步骤不构成调用授权。需要的方法资料从本地读取；没有收录的外部资料或技能不自动获取。只有用户明确要求更新上游版本时，才单独下载、核对差异并更新来源记录，不自动覆盖已经适配的本地规范。
