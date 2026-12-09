# 可视化工具适配与最小验证

本文件是可选接入说明，不强制安装全部工具；以实际可用接口和本地版本帮助为准。

## 默认工具链与能力检查

需要独立可编辑画布时，默认由具备实际能力的本地 Codex 使用 OpenPencil MCP 制作或复用少量真实业务代表页；ChatGPT 可交互首版不以该画布为前置，用户查看实际效果、反馈与集中确认风格，不要求全部页面出稿。后续复杂设计讨论按需使用；普通精细化直接代码修改并在浏览器验证，不要求重建或回写画布。首次或环境变更时检查正确文档、节点读写与保存权限；无需每轮重复安装或破坏性测试。MCP 失败先诊断、CLI 实时操作回退；headless 仅操作磁盘文件，不冒充实时画布。明确要求的首版画布或明确实时协作不可用时如实报告阻塞及可行替代，须用户明确同意才跳过或降级；不影响未绑定视觉的功能工作，不降低基础质量。无需 GrapesJS，不强制云画布或安装 BMad。

| 能力 | 必要证据 |
| --- | --- |
| 连接 | 注册 MCP 或回退 CLI 读取正确的当前文档和页面 |
| 创建 | 可编辑页面、真实文本、图层和组件 |
| 增量修改 | Codex 定位目标节点、读写并回读真实属性，检查无关节点 |
| 共享规则 | 组件及变量实际绑定；共享改动检查关联实例 |
| 持久化 | 保存并回读；重新打开的恢复能力单独验证 |
| 导出 | 实际可用预览、token 或结构/代码；分别记录已生成格式 |
| 交接 | 目标视口的实现对照、关键样式和操作语义；仅在原型阶段检查真实业务交互 |

未经实测的项目标未验证。记录工具连接、反馈轮次、增量操作、导出失真和实际返工成本，不凭理论宣称节省时间。

## OpenPencil（需要独立可编辑画布时的默认工具）

官方仓库：https://github.com/open-pencil/open-pencil
官方 CLI：https://openpencil.dev/reference/cli
官方 MCP：https://openpencil.dev/programmable/mcp-server

官方 README 说明本地桌面编辑器、CLI 与 MCP 可以分别使用；CLI 操作打开的文档或指定设计文件。桌面端可接本地编码 Agent。优先下载安装官方桌面版本，再由用户在本地终端执行（不要自动安装到用户机器）：

```sh
npm install -g @open-pencil/cli @open-pencil/mcp
openpencil --help
openpencil formats
```

### 本地 Codex 接入与故障处理

一次已报告的 Linux 试验使用 Ubuntu、OpenPencil 桌面端/CLI/MCP 0.17.0、Codex 0.172.0。以安装版本实际帮助与项目权限为准。桌面端必须运行且有目标设计文档；Home 不是文档。Ubuntu 该发行包启动入口为 `OpenPencil`（区分大小写），其他版本或平台查实际入口。

```sh
# 仅 Linux 桌面会话的首次安装/注册，或配置确有缺失时执行。
# 先确认目录是当前桌面会话的实际运行目录，存在且属于当前用户。
codex mcp add open-pencil --env XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" -- "$(command -v openpencil-mcp)"
codex mcp get open-pencil
# 桌面端运行后检查当前文档
openpencil documents list --json
openpencil tree
```

非 Linux 平台按实际工具文档配置，不硬套 Linux 变量或路径。已注册的服务需要修改时先查看现有配置，必要时经授权移除同名条目再注册；保留其他设置。重启 Codex 后直接使用注册 MCP 实际读写确认，`enabled` 仅说明注册成功。首次测试写入应使用独立试验文档，不修改确认的正式设计。`XDG_RUNTIME_DIR` 必须来自当前桌面会话，不硬编码试验用户 UID。实际试验发现 MCP 进程缺少此变量时无法发现当前用户运行目录下的 openpencil 服务，显式配置后新会话读写通过。若已打开桌面端但文档列表为空，先检查是否为 Home 或错误文档；若无法发现 MCP discovery 文件，检查桌面进程、版本、运行目录、PATH 与权限。不要直接执行面向源码开发的 `bun run tauri dev` 或重新安装全部组件。若 CLI 在用户终端成功而 Codex 失败，检查执行身份和环境、MCP 重启与沙箱差异；仅请求必要的受审查权限，不关闭沙箱，不更改无关系统文件或符号链接。若注册 MCP 仍不可用，直接尝试 CLI 实时操作并记录实际接口；不能读取正确实时文档则停止写入。

以下是官方文档支持的示例命令，执行前以当前安装版本帮助为准：

```sh
# 打开的编辑器文档：读取结构和选择
openpencil tree
openpencil selection --json

# 文件模式：查看结构、导入、导出
openpencil info design.fig
openpencil import page.html --css styles.css -o page.fig
openpencil export page.fig -o preview.png
openpencil tokens page.fig --format dtcg --out tokens
openpencil export page.fig -f html --html standalone -o page-export.html
openpencil lint page.fig
```

首次试验可用同一项目的一个代表性页面，直接创建原生设计或从少量 HTML/CSS 导入；不要求先写完整业务原型。保留可编辑源文件，明确当前版本。Codex 负责保存、回读和精确节点修改，保留无关内容；用户只负责反馈和确认。中文字体、自动布局、组件实例、复杂 CSS 和导出表现须实测。缺失字体时注明替代，若影响已确认设计须取得必要确认。不要把导出的 HTML/JSX 当完整业务应用；业务脚本、路由、跨页状态和正式前端适配由 Codex 实现。单页的实际画布读写已报告验证；跨模块一致性、跨会话持续稳定性、无损代码往返及性能仍需按实际任务验证。

## UI UX Pro Max（默认专业知识辅助，可缺省运行）

官方：https://github.com/nextlevelbuilder/ui-ux-pro-max-skill

按官方 README 可使用 `npm install -g ui-ux-pro-max-cli` 后在项目根目录 `uipro init --ai codex`；实际安装须经用户授权。也可按仓库当时说明选择 skills 安装方法。读取实际安装的 SKILL.md（Codex 项目通常在 .agents/skills/ 下），按其中当前用法调用 Python 搜索脚本查询布局、字体、配色、可访问性或特定技术栈；不在每一页重复生成全套系统。若已存在确认的全局设计，只查询差异或质量问题；不将自动生成的 MASTER/页面文件直接当成本项目唯一事实源，不默认落盘平行设计规范。未安装时仍按项目已有设计参考工作，无需强依赖。该第三方 Skill 不属于中央分发树；若安装在受中央同步管理的目录，先协调项目独立扩展与同步策略，不直接覆盖或删除独立资产。

## 其他画布

仅在用户明确要求替换 OpenPencil 时考虑其他画布；检查实际权限、配额及节点级读写和保存能力。不得强制双工具、自动购买、用静态图冒充画布或引入已排除的 GrapesJS。
