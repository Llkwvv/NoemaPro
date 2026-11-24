# 参考方法与融合取舍

以下是本次已核对的开源方法，用于说明设计依据。它们不是运行时依赖；本技能不要求安装或调用这些外部 Skills。

| 参考 | 吸收的做法 | 本技能的取舍 |
| --- | --- | --- |
| [Superpowers / brainstorming](https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md) | 具体情境、逐步提问、复述理解 | 对话用于帮助 FDE 理解业务，交付停在资料包 |
| [Matt Pocock / grilling](https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md) | 问题依赖、先查可获得的事实 | 优先解决上游缺口，不要求穷尽所有分支 |
| [Matt Pocock / domain-modeling](https://github.com/mattpocock/skills/blob/main/skills/engineering/domain-modeling/SKILL.md) | 澄清术语与关系 | 术语进入业务正文，不默认新建架构决策文档 |
| [Dean Peters / problem-framing-canvas](https://github.com/deanpeters/Product-Manager-Skills/blob/main/skills/problem-framing-canvas/SKILL.md) | 检查假设、参与角色与问题后果 | FDE 初步分析不冒充客户验证 |
| [Dean Peters / workshop-facilitation](https://github.com/deanpeters/Product-Manager-Skills/blob/main/skills/workshop-facilitation/SKILL.md) | 利用已有上下文、引导及中断恢复 | 不强制选模式或固定数量的问题 |
| [PM Skills / interview-script](https://github.com/phuryn/pm-skills/blob/main/pm-product-discovery/skills/interview-script/SKILL.md) | 关注实际工作、避免诱导 | 用于辅导 FDE 和发现资料缺口，不模拟真实客户回答 |
| [BMad / advanced-elicitation](https://github.com/bmad-code-org/BMAD-METHOD/blob/main/skills/bmad-advanced-elicitation/SKILL.md) | 换角度检查草案的假设与遗漏 | 按需复盘，不带入整套方法菜单或开发流程 |
| [Oh My Codex / deep-interview](https://github.com/Yeachan-Heo/oh-my-codex/blob/main/plugins/oh-my-codex/skills/deep-interview/SKILL.md) | 优先处理关键未知、适时收敛 | 以业务内容与证据判断，不引入模型评分门槛 |
| [GitHub Spec Kit / clarify](https://github.com/github/spec-kit/blob/main/templates/commands/clarify.md) | 按影响选择问题、说明追问意义 | 适配业务摸底，不要求预先存在软件规格 |

输出结构依据本项目已经存在的“资料索引 → 客户需求／业务约定／沟通记录 → 来源与条目”的读取约定独立整理，已内置于 `output-contract.md`。没有复制 Playground 模板、渲染器或它的运行流程。

上游主分支会变化。以后迭代围绕实际偏差核对必要原文，不能仅因上游变化而自动替换本地已经适配的工作流。
