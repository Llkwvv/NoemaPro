# Noema 持续协同原型

唯一用户入口：http://127.0.0.1:5198/ 。沿用现有HTML/CSS/JS与浏览器v3合成状态。

获准协同根为本目录，普通反馈直接修改、局部验证、刷新复看，不逐次冻结或要求合并main。仅在本兼容候选获得独立批准并实际合入后此规则生效；审批前只使用明确授权的隔离探索源，不写冻结04。

从Noema项目根运行 `python3 docs/04_frontend-prototype/serve.py --port 5198 --mode collaborative`。若已有本项目预览，请先确认进程归属后接续，不重复开服务。仅绑定127.0.0.1，不对外部署。

普通刷新获取新代码，无HMR。缓存禁用；页签标题含协同预览内容指纹，`/__preview`可读出实际源码位置和指纹。同源localStorage/sessionStorage保持，不清空或迁移用户模拟记录；保留同一浏览器地址和端口。刷新按已有逻辑恢复分析、草稿、问题和页码；跨页可从最近分析或历史返回。浏览器私有模式、清理存储及换源不承诺恢复。

用户手册：`Noema/docs/03_prototype-design/verification.md`；技术记录：同目录technical-verification.md。历史只读基线：`Noema/docs/archive/prototype-ed6a417/`。当前PR43三项修复仍待用户复看；A的R01/R02认可只覆盖已体验内容，B-F未体验。v0.7方向保留。

用户明确整体体验收敛后，固定精确候选，完成完整适用客观回归、需求符合性、独立REVIEW及业务/体验确认；取得必要独立批准后再正式冻结REVIEW。正式PRD/Spec/工程仍保持锁定。

本机已有Python Playwright和独立Chromium时，从外层仓库执行 `NOEMA_PREVIEW_URL=http://127.0.0.1:5198 NOEMA_BROWSER=/path/to/isolated/chromium NOEMA_CAPTURE_DIR=/tmp/noema-check python3 Noema/docs/04_frontend-prototype/tests/interaction_check.py`。CJS逻辑检查和截图/文件产物与用户认可分别记录，不使用Cloud结果冒充本机实测。

## 当前最终验收候选

整体认可对象2206989dd8，最新源码已从实际协同源归并，独立REVIEW及正式冻结尚未完成。唯一入口http://127.0.0.1:5198/；启动 `python3 Noema/docs/04_frontend-prototype/serve.py --port 5198 --mode collaborative`。保持同一origin、端口和v3存储键，普通刷新，不清数据。治理批准不代替最终验收。
