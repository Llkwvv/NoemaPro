# 调研取舍与集成说明（2026-11-29）

## 来源及采用范围

- BMad WDS：[Phase 4 Workflow](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow.md)、[Discuss](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-conceptualize.md)、[Suggest](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-suggest.md)、[Sketch](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-sketch.md)、[Design System](https://github.com/bmad-code-org/bmad-method-wds-expansion/blob/main/src/workflows/wds-4-ux-design/workflow-design-system.md)。借鉴逐页上下文、协作/自主/草图模式、状态恢复、重复组件识别。不照搬固定八问、逐步骤强制确认、每个场景独立文件夹、重复的设计日志和规格。官方仓库已标记弃用并归档，相关能力并入 BMad Method v7 UX Agent；本次未完整取得新版 bmad-ux SKILL.md，不声称完整评审该版本。
- [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)：借鉴搜索/设计系统生成、全局与页面覆盖机制；作为可选知识库，不让自动生成主题覆盖用户确认，不另设审批或重复文档。依实际安装版本调用。
- [OpenPencil Skill](https://github.com/open-pencil/open-pencil/blob/master/skills/open-pencil/SKILL.md)、[官方 CLI](https://openpencil.dev/reference/cli)、[MCP](https://openpencil.dev/programmable/mcp-server)：核查本地编辑、App/headless 模式、MCP、CLI、选择回读、变量与导出。
- 同级 [build-frontend-prototype](../../build-frontend-prototype/SKILL.md)：继承整体设计、页面设计、实现、全量客观审核和人工业务判断分工。保留原有职责、路径及审批原则。本 Skill 为原创整合，不打包上述项目代码或技能原文。

## 接入与兼容性

中央源为 skills/page-design-workshop/；按中央发布规则分发到 .agents/skills/。v0.4 在原型 Skill 第三步默认调用首版视觉基线，集中确认 OpenPencil 代表页体现的整体方向后交接，不再划分三种模式；已有原型按需精细化。保留首次交付与后续精细化解耦、唯一工程、实际浏览器审核和明确停止条件。已有确认与画布直接继承；局部修复不重做基线；首版只有用户明确授权才可跳过或降级。只做设计时不建完整原型和验收手册；授权制作时回到原型 Skill 完成实现和真实浏览器审核。后续正式 UI/UX 合同提取不属于本次新增；不创建拟议的 product-ui-ux、不改 PRD、Architecture 或 Feature 规划流程。用户要求重新设计时不继承被排除的旧视觉，否则保留已有有效确认。

## 验证证据与限制

依据一次本地用户提供的实际终端与 Codex 报告（非本发布会话直接操作）：Ubuntu 上 OpenPencil 0.17.0 桌面端及 CLI/MCP 已完成程序化创建、文档读取、单页设计、组件复用、变量绑定、局部迭代、保存、静态 HTML 导出。注册 MCP 原先缺失 XDG_RUNTIME_DIR；显式传入实际运行目录并重启 Codex 后，直接通过注册接口修改一个文本节点的图层名、回读确认，文字内容保持不变，未调用 CLI。选择 MCP 默认、CLI 回退。此验证不等于所有系统、版本或跨会话稳定性保证。仅保留通用技术证据，不分发业务资料或试验设计。

字体缺失时使用可用替代，不等于产品字体决定。HTML 为静态设计预览，不代表筛选、跳转或业务交互已通过。PNG、JSX、tokens 独立导出结果、重新打开文件恢复、跨模块共享、长期连接稳定性、完整原型转换未有充分实测证据。沙箱故障独立排查，不关闭安全机制。发布审查不声称本轮重新运行桌面画布。设计源必须保存在项目允许的位置，试验临时文件不作为正式确认源。

## 语义回归案例（审查输入，非实际工作流通过记录）

| 场景 | 应有行为 |
| --- | --- |
| 首次完整原型 | 默认 OpenPencil 真实业务代表页与集中风格确认；其余由 Codex 自主完成，不新增逐模块审批 |
| 明确逐模块协作 | 先继承整体设计，Codex 操作画布，用户看效果及确认；非关键问题自主解决 |
| 单个节点的反馈 | 定位 ID、最小修改、回读目标与必要无关节点；不默认重建整页或全局修改 |
| MCP 已注册但找不到画布 | 核对运行目录、文档、身份与权限，尝试 CLI 实时回退；两者都不通才请求降级，不把截图当可编辑画布 |
| 用户确认后进入下一模块 | 保存有效源与版本，更新同一 design.md，继承规则；不重复问已决事项 |
| 静态设计导出 | 不冒充完整交互；只设计不提前写验收手册，完整原型回到原 Skill 实测 |
| 第三方知识库未安装或建议冲突 | 继续项目已有设计方法；不擅自安装、不覆盖用户认可规则 |
| 既有项目自有路径 | 继承实际目录，不建立同用途第二套当前产物 |

## 两阶段交付语义回归（v0.4 生效规则）

下列是规则审查输入，未实际运行跨页面原型或测量耗时，不宣称提速已证实；沿用 v0.2 本地画布能力证据。

| 场景 | 应有行为 |
| --- | --- |
| 首次完整原型方向未确认 | 先展示 OpenPencil 实际业务代表页并集中确认风格，可多轮反馈；足够即交接，不等全模块确认 |
| 用户要求简单但与最终风格一致 | 不输出粗糙线框或默认控件拼凑；简化细节不简化核心行为或基本审美 |
| 视觉基线与功能并行 | 未确认方向时仅先做导航、数据状态、业务行为与独立结构；确认后明确变量/组件/布局/状态到代码映射，最终同一工程 |
| 常规重复页与核心复杂页 | 继承公共规则，深度设计投入按影响分配；不平均制作每页画布 |
| 画布正常但浏览器有视觉缺陷 | 实际检查并修复复验，不能凭设计稿通过或留作后续 |
| 已运行原型按钮圆角调整 | 直接修改共享样式/局部实例，检查影响，不强制同步回画布 |
| 完整可用且基本美观，但未精修高级动效 | 按本轮范围交付并停止，除非明确要求精细化 |
| 明确要求逐模块协作 | 后续按授权范围使用实际画布讨论与确认，不要求选择模式 |
| 首版画布不可用 | 实际诊断 MCP/CLI，用户明确同意才降级；可继续视觉无关功能工作，不虚构确认 |
| 已有适用方向和画布 | 直接继承，不重复确认、不重做；已有方向缺画布则按原方向制作必要代表页 |
| 运行页面美观但偏离确认的风格 | 对照基线和实际映射修复核心风格/信息层级/组件语言，非像素级追求 |
| 单页反馈涉及共享组件 | 判断局部/全局/核心流程，检查关联页面；重大风格变化人工确认，普通细节自主修复 |
