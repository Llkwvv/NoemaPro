---
document: architecture
status: draft
updated: "2026-12-02"
---

# Noema 技术架构 · 当前本地实验事实

> 本文仅记录已实际运行的本地实验拓扑和限制，不是正式发布架构的技术选型批准。

## 技术选择

| 层级 | 已运行方案 | 用途 | 限制 |
| --- | --- | --- | --- |
| 前端 | 单页 HTML/CSS/Vanilla JS | v0.7 问数入口、工作区、专题与报告操作 | 缺正式设计系统、构建与多浏览器验收 |
| 后端 | Python 3.10+ 标准库 `ThreadingHTTPServer` | 本机 HTTP/JSON 服务、有限规则解析、执行状态、访问检查 | 不是生产 API 服务或 LLM/Agent |
| 数据 | SQLite `source.sqlite`（URI `mode=ro`）与 `state.sqlite` | 合成零售源计算与持久化结果/版本 | 不是业务数据库，也不代表生产迁移或并发方案 |
| 报告 | 标准库 DOCX/HTML；可选 ReportLab PDF | 快照报告的离线导出 | 仅样例版式及代表性数据验证 |

## 工程边界

- `frontend/index.html`：入口和分析工作区，所有结果通过同源 API 请求获取；不伪装为 LLM。
- `backend/server.py`：回环监听、demo 身份、范围校验、只读数据查询、结果版本及导出。
- `backend/features.py`：专题、依赖失效、报告快照、DOCX/PDF 渲染。
- `backend/tests/*.py`：真实 API、授权负例、对账、历史重启、报告和数据库迁移回归。
- `frontend/tests/ui_check.py`：在测试桥接模式下模拟浏览器交互，验证真实本地 API 响应后的 DOM 与操作。
- `.gitignore` 排除 `runtime/`、Python 缓存和浏览器截图。

## 请求、数据与安全边界

```text
本地 Chromium/浏览器 (127.0.0.1:5199)
  └── HTTP/JSON
      ├── 演示身份 Cookie / 固定门店白名单（不是生产认证）
      ├── 有限中文解析或显式分析条件
      ├── SQLite source.sqlite [readonly]
      ├── SQLite state.sqlite [sessions/results/executions/analyses/reports]
      └── 完整 CSV、HTML、DOCX、可选 PDF
```

每个查询、历史、证据和导出均受实验身份及归属限制；来源库只读。查询结果金额按整数分计算，历史执行与报告快照不可静默覆盖。跨域联算、字段/行授权继承、派生结果披露、刷新身份、Agent 运行风险分级和生产审计目前**均未实现**。

## 运行与验证

从 `Noema` 执行 `python backend/server.py --port 5199`，并依 `README.md` 执行三组 Python 回归；浏览器检查还需 Playwright/Chromium。详见 `docs/verification/2026-12-02-v0.8-integration.md`。当前原生浏览器到隔离服务的网络路径受测试环境限制，因此使用桥接验证；生产部署、TLS、身份、性能、浏览器实际联机尚未验收。
