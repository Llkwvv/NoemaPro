# 官方能力与版本核对入口

核查基线：2026-10-13。这里只保存改变选型的差异，采用时核对目标版本、语言 SDK、接口/传输和实际环境。不要将“官方有此能力”写成用户项目已验证。

## LangChain / LangGraph

LangChain 提供模型、工具与可配置 agent harness；LangGraph 提供更低层的显式编排，二者可分层使用。现有 Python 函数和模型客户端可以直接成为图节点，不强制把全部业务包装成自由工具循环。[LangChain](https://docs.langchain.com/oss/python/langchain/overview)

LangGraph checkpointer 保存 thread 的执行状态，store 用于跨线程信息；内存 saver 不能提供进程重启后的持久恢复。SQLite saver 用于本地开发验证，正式部署按实际存储与并发条件选择。[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)、[Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)

`interrupt()` 暂停并等待外部输入，恢复依赖 thread 和保存状态；恢复会重跑包含 interrupt 的节点，副作用须可安全重放。即使写操作放在 interrupt 后，也应按实际故障窗口检查幂等，不从一次示例推导所有业务恰好一次执行。[Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

## AgentScope 2.0

当前官方仓库以 2.0 为主，提供 Agent、Toolkit、运行/服务与管线能力。TeamPipeline 的 leader 分配任务，成员在独立上下文中工作，结果回到 leader；能按成员转发工具确认，但应用仍须设计业务授权与责任。[官方仓库](https://github.com/agentscope-ai/agentscope)

本轮 Team 文档解析到 `2.0.10dev`，明确 pipeline 模块为实验接口；正常结束或达到最大迭代次数都可能标为 SUCCESS，不能因此认定任务目标完成。采用前锁定版本，并核对 `reply_id`、暂停/取消、成员上下文保留及真实结果状态。[TeamPipeline](https://docs.agentscope.io/en/versions/2.0.10dev/building-blocks/pipeline/team)

## Pi

Pi 提供 SDK 进程内会话和 RPC 子进程接入；RPC 用标准输入输出上的 JSON 记录，适用于其他语言宿主或自定义客户端。两种方式的默认资源/扩展加载不应假定一致。[SDK](https://pi.dev/docs/latest/sdk)、[RPC](https://pi.dev/docs/latest/rpc)

扩展与 Pi 进程拥有相同 OS 权限，不是自动隔离沙箱。工具、事件、会话与 UI 的具体接口按版本核对；取消与恢复需测试整个业务调用，不能仅看一条 cancel 事件。[Extensions](https://pi.dev/docs/latest/extensions)

## DeepSeek Harness

`deepseek-ai/deepseek-harness` 是基于 Cordis 的插件化 Agent Harness，和 DeepSeek 模型服务、LangChain Deep Agents 分开。官方当前标 developer preview 并提示破坏性兼容变化；适合需要拥有插件/运行生命周期且可承担验证维护的场景，不能写成已稳定的所有业务默认底座。[官方仓库](https://github.com/deepseek-ai/deepseek-harness)

核对具体插件、Profile、工具/策略、会话存储及事件契约。文档网站当次抓取未返回可读正文，因此本 Skill 不凭空列其未核实 API 或性能；实际实施应读对应固定源码/文档后再接入。

## Hermes Agent

Hermes 是具有工具、会话、Skills 与跨会话记忆的现成 Agent。官方说明默认记忆可由工具维护并按 profile 隔离，启动时注入快照；共享一个 home 的多个写入者会产生干扰。[架构](https://hermes-agent.nousresearch.com/docs/developer-guide/architecture)、[记忆](https://hermes-agent.nousresearch.com/docs/user-guide/features/memory)

持续助手可考虑它，但要先确定各用户/客户的记忆边界、过期/纠错和可写内容。自动生成的记忆/Skills 不等于审核过的业务规则；在有责任场景中只允许验证过的变更进入运行路径。

## Codex

区分使用入口：工程交互用 CLI/App/IDE，非交互任务考虑 exec，程序化任务考虑对应语言 SDK，持续会话/事件/审批接入考虑 app-server。它们可在产品中使用，但 harness、模型访问与托管服务是不同边界。[平台概览](https://developers.openai.com/blog/codex-as-a-platform)

SDK 的实现与版本要分别核查；当前官方 Python SDK 通过 app-server 控制本地运行并有其固定运行时依赖，不应把某个 TypeScript SDK 版本的内部机制外推到所有语言。[SDK](https://learn.chatgpt.com/docs/codex-sdk)

app-server 提供会话、事件和审批协议；方法/字段及传输有稳定/实验差别。官方与本机 `codex-cli 0.153.4` 帮助均提示实验边界，WebSocket 不能默认当生产受支持传输；精确语义按该版本生成的 Schema/官方资料验证。公开模型列表或 CLI 已安装也不证明账号有访问权、模型在本地或调用已成功。[App Server](https://learn.chatgpt.com/docs/app-server)

Codex 相关问题优先使用可用的 OpenAI 官方文档能力；只读安装版本/帮助可验证本机入口，不读取凭据测试账户，也不为研究运行实际收费任务。不得把工具调用批准映射为医生/财务/管理人的业务签字。
