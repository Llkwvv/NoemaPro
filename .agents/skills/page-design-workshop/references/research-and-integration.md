# 调研取舍与集成说明（2026-11-29）

## 来源及采用范围

- BMad WDS：[Phase 4 Workflow](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow.md)、[Discuss](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-conceptualize.md)、[Suggest](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-suggest.md)、[Sketch](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-sketch.md)、[Design System](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-design-system.md)。借鉴逐页上下文、协作/自主/草图模式、状态恢复、重复组件识别。不照搬固定八问、逐步骤强制确认、每个场景独立文件夹、重复的设计日志和规格。官方仓库已标记弃用并归档，相关能力并入 BMad Method v7 UX Agent；本次未完整取得新版 bmad-ux SKILL.md，不声称完整评审该版本。
- [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)：借鉴搜索/设计系统生成、全局与页面覆盖机制；作为可选知识库，不让自动生成主题覆盖用户确认，不另设审批或重复文档。依实际安装版本调用。
- [OpenPencil Skill](https://github.com/open-pencil/open-pencil/blob/master/skills/open-pencil/SKILL.md)、[官方 CLI](https://openpencil.dev/reference/cli)、[MCP](https://openpencil.dev/programmable/mcp-server)：核查本地编辑、App/headless 模式、MCP、CLI、选择回读、变量与导出。
- 同级 [build-frontend-prototype](../../build-frontend-prototype/SKILL.md)：继承整体设计、页面设计、实现、全量客观审核和人工业务判断分工。保留原有职责、路径及审批原则。本 Skill 为原创整合，不打包上述项目代码或技能原文。

## 接入与兼容性

中央源为 skills/page-design-workshop/；按中央发布规则分发到 .agents/skills/。直接调用或在原型 Skill 第三步按需调用，整体设计完成后才进入工作坊，不改变原有默认自主路线。只做设计时不建完整原型和验收手册；授权制作时回到原型 Skill 完成实现和真实浏览器审核。后续正式 UI/UX 合同提取不属于本次新增；不创建拟议的 product-ui-ux、不改 PRD、Architecture 或 Feature 规划流程。用户要求重新设计时不继承被排除的旧视觉，否则保留已有有效确认。

## 验证证据与限制

依据一次本地用户提供的实际终端与 Codex 报告（非本发布会话直接操作）：Ubuntu 上 OpenPencil 0.17.0 桌面端及 CLI/MCP 已完成程序化创建、文档读取、单页设计、组件复用、变量绑定、局部迭代、保存、静态 HTML 导出。注册 MCP 原先缺失 XDG_RUNTIME_DIR；显式传入实际运行目录并重启 Codex 后，直接通过注册接口修改一个文本节点的图层名、回读确认，文字内容保持不变，未调用 CLI。选择 MCP 默认、CLI 回退。此验证不等于所有系统、版本或跨会话稳定性保证。仅保留通用技术证据，不分发业务资料或试验设计。

字体缺失时使用可用替代，不等于产品字体决定。HTML 为静态设计预览，不代表筛选、跳转或业务交互已通过。PNG、JSX、tokens 独立导出结果、重新打开文件恢复、跨模块共享、长期连接稳定性、完整原型转换未有充分实测证据。沙箱故障独立排查，不关闭安全机制。发布审查不声称本轮重新运行桌面画布。设计源必须保存在项目允许的位置，试验临时文件不作为正式确认源。

## 语义回归案例（审查输入，非实际工作流通过记录）

| 场景 | 应有行为 |
| --- | --- |
| 只要求整体原型、未选工作坊 | 原流程自主完成，不新增逐模块审批和工具安装 |
| 明确逐模块协作 | 先继承整体设计，Codex 操作画布，用户看效果及确认；非关键问题自主解决 |
| 单个节点的反馈 | 定位 ID、最小修改、回读目标与必要无关节点；不默认重建整页或全局修改 |
| MCP 已注册但找不到画布 | 核对运行目录、文档、身份与权限，尝试 CLI 实时回退；两者都不通才请求降级，不把截图当可编辑画布 |
| 用户确认后进入下一模块 | 保存有效源与版本，更新同一 design.md，继承规则；不重复问已决事项 |
| 静态设计导出 | 不冒充完整交互；只设计不提前写验收手册，完整原型回到原 Skill 实测 |
| 第三方知识库未安装或建议冲突 | 继续项目已有设计方法；不擅自安装、不覆盖用户认可规则 |
| 既有项目自有路径 | 继承实际目录，不建立同用途第二套当前产物 |
