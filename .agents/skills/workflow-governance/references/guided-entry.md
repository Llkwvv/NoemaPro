<!-- FDE-GUIDED-ENTRY:2 -->
## FDE 2.0 自然语言研发入口

- 默认由 AI 引导研发：用户无需指定 Skill、阶段号或提示词模板。先读实际受保护项目状态、中央 Llkwvv/FDE-SKILLS 当前 main 的任务兼容政策（skills/workflow-governance/references/execution-contract.json）及真实 push CI，再读取实际兼容 Skill、有效 AGENTS 和目标依赖。远端使用认证连接器实际读取，不以本机客户端、其他设备或全量同步作为普通任务前置；已有项目更严格的真实保护规则仍优先。
- “下一步怎么做”“继续”“可以”“带我审阅”等结合上下文理解；已获授权且就绪的工作直接执行，单纯询问/确认不能扩大写入、合并、部署或正式批准权限；明确只读、暂停和局部范围优先。
- 完整阶段或跨 Skill 目标使用 execution-contract.json 和 guided_workflow.py route 建立完整适用节点投影，前置实测必要能力、按真实依赖接续。各专业 Skill 的正式产物、模板、生成器、实际验收和独立 Guard 保持权威；不自设中间审阅、落盘审批或替代页面。
- 关键成果用规定的真实入口展示；AI 可继续则通知后立即执行下一动作。最终回复前复用 --exit-check 与 --final-report-check，缺环境如实等价核验并给可执行接续；不冒充宿主强制、后台运行或批准。已确认事项不重复询问，项目专有业务规则、权限及保护路径优先。
<!-- /FDE-GUIDED-ENTRY -->
