# Noema

企业智能问数与经营分析。当前分支包含**v0.7 界面基线 + 可运行的本地合成数据实验闭环**，用于持续工程迭代及独立回归测试；不是已确认的生产 Feature、真实 LLM 或企业权限系统。正式范围见 `docs/PRD.md`、`docs/specs/product-spec.md` 与 `docs/specs/feature-map.md`，三份文件的确认状态目前仍为 draft。

## 当前实验功能

- 中文有限规则问数和获准数据探索两种入口；直接选条件或输入有范围的中文问题。
- 真实本地 SQLite 只读计算：门店、指标、期间；金额内部按整数分计算，展示样本对比。
- 体验身份及门店白名单、服务端结果归属校验（**不是生产身份和授权**）。
- 查询历史、执行版本、完整 CSV、专题分析、依赖版本状态以及不可变报告快照；支持 HTML、Word（DOCX）及可选 PDF。
- v0.7 内容优先、减少装饰图标与卡片堆叠的阶段性 UI 方向。

## 启动本地实验

环境：Python 3.10+。核心查询、DOCX 和 HTML 无外部 Python 依赖。报告 PDF 需要可选依赖：

```sh
python -m pip install -r backend/requirements-reports.txt
```

从 `Noema/` 目录执行：

```sh
python backend/server.py --port 5199
```

浏览器打开 `http://127.0.0.1:5199/`。默认数据保存在 `Noema/runtime/`（由 `.gitignore` 排除），只监听本机 127.0.0.1。可以通过 `NOEMA_DATA` 设置另一个本地目录；**不要把演示身份或开放 API 部署到公网**。

## 回归测试

从 `Noema/` 目录执行（Python 标准库，测试自行创建隔离数据目录）：

```sh
python backend/tests/check.py
python backend/tests/workflow_check.py
python backend/tests/migration_check.py
```

若要检查浏览器交互，在测试机自行安装 Playwright、Chromium，然后执行：

```sh
python frontend/tests/ui_check.py
```

该浏览器用例在受限环境通过测试桥接调用**实际本地后端**，不代表浏览器原生 HTTP 导航和生产登录已验收。可用 `NOEMA_CHROME` 指定 Chromium 可执行路径；`NOEMA_CAPTURE_DIR` 指定截图目录。

## 项目约定及现有资料

- [项目开发规则](AGENTS.md)、[需求与来源索引](docs/01_normalize-project-requirements/index.md)、[新版需求看板](docs/02_requirement-playground/index.html)
- [旧阶段独立体验原型](docs/04_frontend-prototype/README.md)：保留历史，不与本实验工程混同。
- [v0.7 阶段性设计基线](docs/design/v0.7-interface-reset.md)及[本地实验架构](docs/architecture/architecture.md)
- [集成验证记录](docs/verification/2026-12-02-v0.8-integration.md)

## 尚未满足的正式发布条件

真实身份与精细化授权规则、真实业务数据字典与口径、实际模型接入、权限继承与派生披露、全量 37 组需求的阶段分配、生产可靠性/安全性及容量验收，均未完成。当前实验通过不代表产品总体验收通过。
