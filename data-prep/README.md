# Noema 开发前数据准备

权威范围是项目根目录的 `开发前数据准备交接包.zip`。本目录实现隔离三库、固定种子分块生成、事务装载、Hive 五层转换、日增量、历史回补、对账、权限验证和独立恢复交付。应用开发必须等 `.runtime/data-prep/delivery/status.json` 为 READY。

当前机器为 Ubuntu 24.04.5 LTS，采用现有 Docker/Compose，PostgreSQL 17.7、MySQL 8.4.13、Hive 4.2.1；实际镜像摘要见运行目录 `reports/full/images.json`。默认 Conda Python 时区路径不可用，本流程使用 Ubuntu Python 3.12 的专用虚拟环境及 `requirements.lock`。

## 执行入口

在外层工作区 `NoemaPro/` 根目录执行（不是内部应用 `Noema/`），默认工作目录为 `.runtime/data-prep`，均不进 Git：

```bash
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py preflight
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py inventory
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py deps
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py env --profile smoke
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py up --profile smoke
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py verify --profile smoke --check environment
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py model --profile smoke
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py generate --profile smoke
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py load --profile smoke
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py sync --profile smoke --batch smoke-base --through 2026-06-03
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py verify --profile smoke --check access
```

full 使用相同入口，配置改为 full，初装批次 full-base、截止日 2026-10-31。先通过 smoke 并根据容量报告核对空间。初装 sync 自带独立源检查和跨层对账；通过后可复用报告，无需重复运行等价检查。`model --offline` 仅输出草案，不代表实际建表通过。`--work-dir` 可指定经过容量核验的新位置；已有运行中路径不能直接移动。工作区改名后，须同步用户 systemd 服务的工作目录和执行路径、`.run/*/compose.env` 中的 `PROFILE_DIR` / `DEPS_DIR`，并重新创建同名 Compose 容器以更新绑定挂载；保留原数据库卷与 warehouse，不重新运行 `env` 生成凭证。仅删除旧目录不能修复容器保存的绝对路径。

装载按外键拓扑先完成父表；full 在同一表内并行处理最多4个独立月块，smoke 为单路。每个块独立连接、事务及检查点，外键始终启用。全量装载后可先用 `verify --profile full --check source` 检查业务库，随后 sync 复用同一源版本已经通过的检查，只新增跨层核对。

`env` 仅可在取得新凭据的创建和本任务用途批准后运行；本次会话已批准 smoke/full 全流程。密码存于 `profiles/<配置>/secrets`，其他项目凭据不读取。禁止回显、提交或把私密配置打包。

## 增量、回补与恢复

日批入口 `daily --profile full` 默认取上海前一业务日，同时补齐全部已提交未消费源批次。源业务修改与变更事件必须在同一事务提交，包含完整前后值、业务日期、递增源版本及封存批次；不能直接修改业务表后期待自动发现变化。`sync --mode backfill --batch <批次>` 重建前后影响分区，空分区也清除。相同批次重跑校验封存文件，返回 ALREADY_SYNCED，不回退最新维度。

smoke fixture 验收新增/状态修改、迟到退款、人事生效日期更正和显式删除。故障入口 `sync --profile smoke --mode backfill --batch <更正批次> --fail-after-ods` 预期返回非零；随后去掉故障参数续跑同批。`verify --check replay` 核对真实失败记录、无关分区、删除后空分区和重复执行前后 SQL 快照；快照由 `replay.snapshot` 在操作前后保存。

用户 systemd 模板见 `systemd/`；`install-systemd` 安装后，在初装成功时从独立进程调用 `schedule.activate(work)`，实际启动 full 服务并启用每日上海02:00的 timer。不要持有 prep 配置锁启动同一服务。需开启本用户 linger 才能在退出会话后继续运行。smoke 的日期覆盖 drop-in 仅用于验收，smoke timer 不启用。

所有检查通过后运行：

```bash
.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py pack --profile full --version v1
```

pack 检查输入、结构、业务、跨层、权限、smoke 增量回补和 full 实际调度证据，备份三库及 Hive 文件，在独立 Compose 项目恢复并抽查指标，最后发布不可改写版本及 READY 清单。凭据不进入交付包。恢复顺序、接入方法和清理条件见交付目录 `接入与恢复.md`；实际大小见 `reports/full/storage.json`。

## 数据与存储边界

新企业主体为 24 个完整月、30 家门店、3 个电商渠道、4,000 SKU、600 人基准和 4,745,000 笔主体订单，另有期初未结订单。旧来源只作独立结构与业务参考，新企业事实全部为合成数据；不得把原未知币种、单位、薪资周期强行补成新企业事实。

业务数据库权威状态在 `noema-prep-full_*` Docker 卷；Hive 在 `profiles/full/warehouse`。运行中必须保留私密配置、检查点、驱动/认证 JAR 和 `.venv`。生成月块及临时恢复实例可重建；删除生成月块前必须完成交付和恢复验收。不要删除其他项目卷或清理共享镜像。停用环境时先停 timer，再停止对应 Compose；删除数据库前另存有效交付包和私密配置。

每次命令的退出状态、参数、脚本散列和时间保存在 `reports/runs/`；已提交 SQL 块是装载检查点，封存月块是生成检查点。失败记录不覆盖，未完成不标 READY。

本次 full 的原始生成版本在源端对账中发现240处瞬时负库存，根因为239张调拨依赖09点退货，却记录08点发出。已经用 `repair --profile full --batch full-transfer-time-fix-v1` 在同一源事务修正关联单据和流水，共1655个有前后值的CDC事件，数量、金额及原始封存生成文件保持不变。失败报告、修复批次和原生成脚本分别保留于 `reports/full/runs/source-before-time-repair.json`、`reports/full/inventory-time-repair.json` 和 `reports/full/original-generator.tar.gz`。当前生成脚本已修正时序；旧封存块应使用归档的同版本生成器复现，不能与当前生成指纹混用。初次ODS快照同时保留更正前v1与全部更正版本，明细取最新版，日批从该初次快照源批次边界继续。

共享提取函数拆分后的针对性回归使用 `verify --profile smoke --check extraction`。在smoke服务运行时执行；它直接对照源端退款行数、金额、受影响键与日期范围，只生成未登记的临时快照，检查后清理，不修改业务记录。结果为 `reports/smoke/extraction-regression.json`，交付门槛要求PASS。

Hive容器入口会先为本机数据文件的UID/GID补齐缺失的禁用登录数值NSS映射，再降为镜像原有hive身份运行。这个映射使Hadoop NativeIO能直接解析文件权限，避免24万余文件逐个回退Shell；保留原文件模式及SQL标准授权。参数HOST_UID/HOST_GID由env生成。实际服务身份与只读权限证据见 `reports/smoke/nss-startup.json`，full登记与诊断见 `reports/full/nss-permission-resolution.json`。

## 工作区路径修复验证（2026-11-23）

当前权威工作区为 `/home/lkw/usr_local_project/PrismPro/apps/NoemaPro`。已更新用户 systemd 服务及 full/smoke/restore-v1 的 Compose 路径配置，并重建 full 与 smoke 容器以替换旧挂载；原数据库卷与 warehouse 保留，smoke 保持未启动。full 五个服务均通过健康检查，实际通过 systemd 执行前一业务日（2026-11-22）日批，服务退出码为 0、日批报告为 PASS，每日上海02:00定时器重新启用。误建的同级 `apps/Noema` 空目录已移除。证据见运行目录 `reports/workspace-path-repair.json` 及其中关联的日批报告；本轮未重跑全量装载或完整交付验收。
