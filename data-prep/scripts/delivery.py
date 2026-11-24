"""一致逻辑备份、独立恢复抽查和 READY 发布。凭据不进入交付目录。"""
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

from runtime import Runtime, CODE_ROOT, private_write


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def dump(runtime, component, args, key, variable, target):
    env = os.environ.copy()
    env[variable] = runtime.password(key)
    command = [*runtime.prefix, 'exec', '-T', '-e', variable, component, *args]
    temporary = target.with_suffix(target.suffix + '.part')
    with temporary.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', compresslevel=1, mtime=0) as output:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        shutil.copyfileobj(process.stdout, output)
        error = process.stderr.read().decode('utf-8', errors='replace')
        if process.wait():
            raise RuntimeError(runtime.redact(error))
    temporary.replace(target)


def restore_stream(runtime, component, args, key, variable, archive):
    env = os.environ.copy()
    env[variable] = runtime.password(key)
    command = [*runtime.prefix, 'exec', '-T', '-e', variable, component, *args]
    # 工具正常输出写本机临时文件，防止大量恢复进度堵塞管道。
    import tempfile
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr, env=env)
        try:
            with gzip.open(archive, 'rb') as source:
                shutil.copyfileobj(source, process.stdin)
            process.stdin.close()
        except BrokenPipeError:
            pass
        code = process.wait()
        if code:
            stderr.seek(0)
            raise RuntimeError(runtime.redact(stderr.read().decode('utf-8', errors='replace')[-12000:]))


def backup(work, version):
    runtime = Runtime(work, 'full')
    destination = work / 'delivery' / version
    destination.mkdir(parents=True, exist_ok=True)
    from verify import source_token
    token = source_token(work, 'full')
    marker = work / 'reports/full' / ('backup-' + version + '.json')
    if marker.exists():
        previous = json.loads(marker.read_text())
        if previous['source_version_token'] != token:
            raise ValueError('同一交付版本不能使用不同源数据，请指定新版本')
        for item in previous['files']:
            if sha256(destination / item['path']) != item['sha256']:
                raise ValueError('已封存备份文件校验失败')
        return previous
    data = destination / 'data'
    data.mkdir(exist_ok=True)
    # 只打包可公开的续跑状态；compose.env、私密配置和凭据均不进入交付。
    state = destination / 'state/full'
    state.mkdir(parents=True, exist_ok=True)
    for name in ['source-batches.json', 'model.json']:
        shutil.copy2(work / '.run/full' / name, state / name)
    shutil.copytree(work / '.run/full/sync', state / 'sync', dirs_exist_ok=True)
    fixture_state = state / 'fixtures'
    fixture_state.mkdir(exist_ok=True)
    for name in ['full-transfer-time-fix-v1-source.json', 'full-transfer-time-fix-v1.json']:
        source = work / '.run/full/fixtures' / name
        if source.exists():
            shutil.copy2(source, fixture_state / name)
    dump(runtime, 'sales-db', ['pg_dump', '-h', '127.0.0.1', '-U', 'prep_admin', '-d', 'sales_ops', '--no-owner', '--no-privileges'], 'sales-admin', 'PGPASSWORD', data / 'sales_ops.sql.gz')
    dump(runtime, 'hr-db', ['mysqldump', '--protocol=TCP', '-h127.0.0.1', '-uroot', '--single-transaction', '--quick', '--set-gtid-purged=OFF', '--no-tablespaces', 'hr_ops'], 'hr-admin', 'MYSQL_PWD', data / 'hr_ops.sql.gz')
    dump(runtime, 'hive-meta-db', ['pg_dump', '-h', '127.0.0.1', '-U', 'hive_meta', '-d', 'hive_meta', '--no-owner', '--no-privileges'], 'meta-admin', 'PGPASSWORD', data / 'hive_meta.sql.gz')
    temporary = data / 'hive_warehouse.tar.gz.part'
    with tarfile.open(temporary, 'w:gz', compresslevel=1) as archive:
        archive.add(runtime.directory / 'warehouse', arcname='warehouse')
    temporary.replace(data / 'hive_warehouse.tar.gz')
    files = [{'path': str(p.relative_to(destination)), 'bytes': p.stat().st_size, 'sha256': sha256(p)} for p in sorted(data.iterdir())]
    result = {'status': 'BACKED_UP', 'version': version, 'source_version_token': token, 'files': files, 'created_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    marker.write_text(json.dumps(result, indent=2) + '\n')
    return result


def pack(work, version, package):
    if not re.fullmatch(r'v[1-9][0-9]*', version):
        raise ValueError('版本必须为 v1、v2 等')
    from verify import source_token
    token = source_token(work, 'full')
    destination = work / 'delivery' / version
    published = destination / 'manifest.json'
    if published.exists():
        manifest = json.loads(published.read_text())
        if manifest['source_version_token'] != token:
            raise ValueError('已发布版本不可改写；请使用新版本')
        for item in manifest['files']:
            if sha256(destination / item['path']) != item['sha256']:
                raise ValueError('已发布文件校验失败：' + item['path'])
        from prep import write_json
        write_json(work / 'delivery/status.json', {'status': 'READY', 'version': version,
                   'application_development_allowed': True, 'manifest': str(published),
                   'manifest_sha256': sha256(published), 'source_version_token': token})
        return {'status': 'READY', 'report': str(published)}
    requirements = {
        'inventory.json': 'PASS',
        'smoke/environment.json': 'PASS', 'smoke/schema.json': 'PASS',
        'smoke/reconciliation.json': 'PASS', 'smoke/access.json': 'PASS', 'smoke/replay.json': 'PASS',
        'smoke/extraction-regression.json': 'PASS',
        'full/environment.json': 'PASS', 'full/schema.json': 'PASS',
        'full/generation.json': 'GENERATED', 'full/load.json': 'LOADED',
        'full/reconciliation.json': 'PASS', 'full/access.json': 'PASS',
        'full/sync/full-base.json': 'SUCCESS', 'full/schedule.json': 'PASS',
    }
    evidence = {}
    for path, expected in requirements.items():
        report = json.loads((work / 'reports' / path).read_text())
        if report['status'] != expected:
            raise ValueError('交付门槛未过：' + path)
        evidence[path] = sha256(work / 'reports' / path)
    inventory = json.loads((work / 'reports/inventory.json').read_text())
    if sha256(package) != inventory['package']['sha256']:
        raise ValueError('交付原始输入与已验收封包不符')
    quality = json.loads((work / 'reports/full/reconciliation.json').read_text())
    if quality['source_version_token'] != token:
        raise ValueError('对账后源数据已变更，必须重新同步验收')
    backup_report = backup(work, version)
    restored = restore_check(work, version, backup_report)
    if restored['status'] != 'PASS' or source_token(work, 'full') != token:
        raise ValueError('恢复未通过或备份期间源数据发生变化')
    publish_docs(work)
    storage(work)
    # 仅白名单产物；profiles、.run 与任何私密配置均不打包。
    shutil.copytree(CODE_ROOT, destination / 'implementation', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for name in ['config', 'sql', 'docs', 'reports']:
        shutil.copytree(work / name, destination / name, dirs_exist_ok=True)
    deps = destination / 'dependencies'
    deps.mkdir(exist_ok=True)
    for name in ['postgresql.jar', 'noema-hive-auth.jar', 'versions.json', 'PasswdAuthenticationProvider.java', 'hive-conf-hive-site.xml']:
        shutil.copy2(work / 'dependencies' / name, deps / name)
    inputs = destination / 'inputs'
    inputs.mkdir(exist_ok=True)
    shutil.copy2(package, inputs / package.name)
    (destination / '接入与恢复.md').write_text(handoff(work, version), encoding='utf-8')
    generation = json.loads((work / 'reports/full/generation.json').read_text())
    files = [{'path': str(p.relative_to(destination)), 'bytes': p.stat().st_size, 'sha256': sha256(p)}
             for p in sorted(destination.rglob('*')) if p.is_file()]
    for item in files:
        with (destination / item['path']).open('rb') as durable:
            os.fsync(durable.fileno())
    directories = sorted((p for p in destination.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True)
    for directory in [*directories, destination, destination.parent]:
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    manifest = {'status': 'READY', 'version': version, 'application_development_allowed': True,
                'created_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'source_version_token': token,
                'business_dates': generation['dates'], 'rows_by_table': generation['rows_by_table'],
                'source_rows': sum(generation['rows_by_table'].values()), 'checks': evidence,
                'restore': 'PASS', 'files': files, 'total_bytes': sum(f['bytes'] for f in files)}
    from prep import write_json
    write_json(published, manifest)
    write_json(work / 'delivery/status.json', {'status': 'READY', 'version': version,
               'application_development_allowed': True, 'manifest': str(published),
               'manifest_sha256': sha256(published), 'source_version_token': token})
    return {'status': 'READY', 'report': str(published)}


def publish_docs(work):
    (work / 'reports/准备进展.md').write_text('# 数据准备验收记录\n\n输入、smoke贯通、全量生成装载、实际源与五层对账、只读权限、增量回补、故障续跑、幂等对照、实际日批与独立恢复抽查均已通过。逐项结果与SQL见 reports/full、reports/smoke；失败及重试证据保留在 reports/runs。最终发布状态及文件散列以 delivery/status.json 和对应版本 manifest.json 为准。\n\n原始输入只读保留，新企业52表事实全部合成。运行目录、卷、私密凭据与清理条件见版本目录的接入与恢复.md。\n', encoding='utf-8')
    model_path = work / 'config/model.json'
    model = json.loads(model_path.read_text())
    design = model.get('design_sha256', model['sha256'])
    model.pop('sha256')
    model['design_sha256'] = design
    model['status'] = 'DATABASE_VALIDATED'
    model['validation_reports'] = ['reports/full/schema.json', 'reports/full/reconciliation.json']
    model['sha256'] = hashlib.sha256(json.dumps(model, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    model_path.write_text(json.dumps(model, ensure_ascii=False, indent=2) + '\n')
    path = work / 'docs/数据字典.md'
    text = path.read_text().replace('数据字典（离线草案）', '数据字典（实际验收版）').replace('状态：DRAFT_NOT_DATABASE_VALIDATED。以下结构尚未在实际数据库执行，不作为应用开发输入。', '状态：DATABASE_VALIDATED。实际三库建表、590列及约束检查、业务与跨层对账已通过，证据见 reports/full。')
    text = re.sub(r'(?m)^.*模型 SHA-256：.*$', '发布模型 SHA-256：`' + model['sha256'] + '`；已建表设计版本：`' + design + '`', text)
    path.write_text(text)
    path = work / 'docs/来源到数仓映射.md'
    text = path.read_text().replace('来源到数仓映射（离线草案）', '来源到数仓映射（实际验收版）').replace('尚未执行转换或跨层对账。', '已实际执行五层转换及跨层对账。').replace('原始载荷须包括完整字段及变更前后值。', 'raw_payload 保存该版本完整 after_payload；变更前后值及影响日期另存源变更事件，删除事件保留被删除行。').replace('以上描述是转换合同草案，不能代替实际 HQL、源 SQL 及运行证据。', '实际 HQL 见 reports/full/hql；独立核对 SQL 与结果见 reports/full/reconciliation.json。')
    path.write_text(text)
    mapping = json.loads((work / 'config/source-map.json').read_text())
    mapping['status'] = 'IMPLEMENTED_REFERENCE_ONLY'
    for item in mapping['sources']:
        item['target'] = ('core、sales、inventory 结构与退货符号参考；未合并旧企业事实' if item['namespace'] == 'legacy-retail' else
                          'core.channel/product、sales.orders/order_line/payment/refund 结构及旧支付指标参考；未合并旧企业事实' if item['namespace'] == 'legacy-ecommerce' else
                          'MySQL employee/position/performance_result 静态字段参考；新任职与费用历史全部合成')
        item['reuse'] = '结构及业务参考；原始字节仅保留在输入 ZIP，不作为新企业事实装载'
    mapping['synthetic'] = {'source_system': 'synthetic-noema', 'rules': 'profiles.json', 'coverage': '新企业52张业务表的全部事实、期初及历史', 'input_facts_merged': False}
    (work / 'config/source-map.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + '\n')


def storage(work):
    runtime = Runtime(work, 'full')
    paths = ['work/full/generated', 'profiles/full/warehouse', 'delivery', '.venv', 'dependencies']
    sizes = {p: int(subprocess.run(['du', '-sb', str(work / p)], capture_output=True, text=True, check=True).stdout.split()[0]) for p in paths}
    sizes['postgres_database'] = int(runtime.pg("SELECT pg_database_size('sales_ops');").stdout.strip())
    sizes['mysql_tables_indexes'] = int(runtime.mysql("SELECT coalesce(sum(data_length+index_length),0) FROM information_schema.tables WHERE table_schema='hr_ops';").stdout.strip())
    env = os.environ.copy()
    env['PGPASSWORD'] = runtime.password('meta-admin')
    sizes['metastore_database'] = int(runtime.command([*runtime.prefix, 'exec', '-T', '-e', 'PGPASSWORD', 'hive-meta-db', 'psql', '-X', '-h', '127.0.0.1', '-U', 'hive_meta', '-d', 'hive_meta', '-Atc', "SELECT pg_database_size('hive_meta');"], env=env).stdout.strip())
    volumes = subprocess.run(['docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=noema-prep-full'], capture_output=True, text=True, check=True).stdout.splitlines()
    result = {'status': 'MEASURED', 'bytes': sizes, 'disk_free_bytes': shutil.disk_usage(work).free,
              'docker_volumes': volumes,
              'note': 'du为逻辑字节；数据库统计包括表及索引，未计容器层/日志；交付包不含凭据，清理条件见接入与恢复.md'}
    (work / 'reports/full/storage.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


def handoff(work, version):
    return f'''# Noema 数据接入与恢复

交付版本：{version}。以同目录 manifest.json 的 READY 和 SHA-256 为准；全量源表及 Hive 五层已经独立对账，备份已在新建隔离实例实际恢复抽查。应用开发从 READY 开始。

## 本机只读连接

|组件|地址|数据库|身份|密码文件（受限，不在交付包）|
|---|---|---|---|---|
|PostgreSQL 17.7|127.0.0.1:15432|sales_ops|dev_readonly|{work}/profiles/full/secrets/sales-reader|
|MySQL 8.4.13|127.0.0.1:13306|hr_ops|dev_readonly|{work}/profiles/full/secrets/hr-reader|
|Hive 4.2.1|127.0.0.1:11000|ods/dim/dwd/dws/ads|dev_readonly|{work}/profiles/full/secrets/hive-reader|

Hive 使用 CUSTOM/PLAIN 认证，关闭用户替换，以本机或批准的加密通道连接；Beeline 使用 -w 密码文件。Python 驱动与依赖版本见 implementation/requirements.lock。不得把密码值提交到代码、报告或历史。只读身份已实测 SELECT 成功、INSERT 被拒绝，Hive 错误密码被拒绝。Metastore 不对主机暴露。

## 数据口径与来源

主体区间 [2024-11-01,2026-11-01)，另含期初库存、在途和未结订单；人民币元，结算两位、单价六位、数量四位。事件 UTC，业务日上海时区。旧零售、旧电商和两个员工样本仅作独立结构及业务参考，保留原始封包与全量校验结果；新企业事实均为 synthetic-noema，不把无关联依据的旧事实冒充同一企业历史。

本版本原始生成后发现239张调拨在退货09点回库前发出，产生240处瞬时负库存。修复批次 full-transfer-time-fix-v1 保存1655条原值/新值及递增源版本，数量金额不变；初次ODS保留v1与全部更正版本，DWD使用最新值。失败报告和修复证据均保留。原生成分块使用 reports/full/original-generator.tar.gz 中的同版本代码复现，再执行 implementation/scripts/prep.py repair；当前生成脚本已修正时序，不能与旧封存块混用指纹。恢复本交付使用逻辑备份，无需重新生成。

订单、支付、退款、履约使用各自事件日期；ads.retail_day 的 net_revenue 是履约订单归属日的未扣退款商品不含税收入，cash_net_amount 是含运费的支付减退款。薪酬引用 is_reference_only 不可与 payroll_cost 重复累计；不合格退货损失已留在销售成本中，不再重复加计。dws.inventory_day 仅记录发生变化的地点批次日；指定日余额取不晚于该日的最新记录。HR 月均人数以有效任职的每日人数累计除自然月天数；smoke 只覆盖部分月份，不能用其月均数替代 full 完整月。

## 日批、回补和续跑

用户 systemd 的 noema-data-prep@full.timer 每天上海02:00触发，Persistent=true，已启用 linger；对应服务已实际运行成功。日批处理前一业务日并消费全部已提交未处理源批次，空日返回 NO_CHANGES。变更必须与 prep.change_event / prep_change_event 及 sealed 批次一同事务提交；不支持绕过变更协议直接改业务表。

在项目根目录运行 `.runtime/data-prep/.venv/bin/python data-prep/scripts/prep.py daily --profile full`。历史回补用 `sync --profile full --mode backfill --batch <新批次>`。脚本按文件 SHA、已提交块和源版本续跑；同批重跑不追加重复事实，不回退最新 DIM。失败记录保留在 reports/runs。smoke/replay.json 提供新增、更正、迟到退款、删除后空分区、ODS 中断续跑和幂等对照证据。

交付版本不可改写；后续回补通过对账后另发新版本。

## 恢复顺序

保留此目录全部文件并核对 manifest.json 的逐文件 SHA-256。使用 implementation/compose.yaml 和 reports/full/images.json 中固定镜像摘要；依据 implementation/scripts/runtime.py 的 env 逻辑在新目录生成独立受限凭据。先只启动 sales-db、hr-db、hive-meta-db，在空库按顺序恢复 data/sales_ops.sql.gz、hr_ops.sql.gz、hive_meta.sql.gz，再解开 data/hive_warehouse.tar.gz 到新 profile 目录，保持容器路径 /opt/hive/data/warehouse 和主机共享组权限。把 state/full 的公开续跑状态放回新工作目录的 .run/full，并保留 reports/full 的生成、装载及对账记录；compose.env 和私密配置仍由新环境生成，不从旧环境复制。之后启动 Metastore、HiveServer2，重建管理/装载/只读角色并授权。不可先初始化已有 Metastore 再向非空库叠加恢复。执行实现见 implementation/scripts/delivery.py 的 restore_check；reports/full/restore-{version}.json 是实际独立恢复结果，含增量消费边界不重放的检查。SQL 备份不包含角色密码，密码必须另外配置。

## 存储与安全清理

权威运行目录：{work}，实时 PostgreSQL/MySQL/Metastore 数据在 noema-prep-full_* Docker 卷，Hive 在 profiles/full/warehouse。开发与日批期间必须保留这些数据、profiles/full 的私密配置、.run 检查点及 .venv。交付包 data/ 含可恢复副本，应长期保留并另行备份。

work/full/generated 是固定种子生成的压缩分块及状态；完成交付备份并通过恢复后可删除以腾空间，重建需同版本脚本、参数及依赖。dependencies/jdk 与 jdk-debs 仅用于重新编译认证插件，保留已编译 JAR 后可清理；postgresql.jar 与 noema-hive-auth.jar 仍被在线容器挂载，不可删除。smoke 服务已停，卷及证据供审计保留，确认不再验收后可只清理 noema-prep-smoke 项目。不要清理其他项目卷或共享镜像。

停用数据环境前先 `systemctl --user disable --now noema-data-prep@full.timer`，再停止本项目 Compose。删除实时卷和 warehouse 前须确认此交付包及私密凭据备份可用。linger 仅在确认没有其他用户后台服务依赖时关闭。实际占用见 reports/full/storage.json。
'''


def restore_check(work, version, backup_report):
    from warehouse import hive_connection, run_hql
    profile = 'restore-' + version
    runtime = Runtime(work, profile)
    report_path = work / 'reports/full' / ('restore-' + version + '.json')
    if report_path.exists():
        previous = json.loads(report_path.read_text())
        if previous.get('status') == 'PASS' and previous.get('source_version_token') == backup_report['source_version_token']:
            return previous
    live = Runtime(work, 'full')
    pg_bytes = int(live.pg("SELECT pg_database_size('sales_ops');").stdout.strip())
    my_bytes = int(live.mysql("SELECT coalesce(sum(data_length+index_length),0) FROM information_schema.tables WHERE table_schema='hr_ops';").stdout.strip())
    warehouse_bytes = int(subprocess.run(['du', '-sb', str(live.directory / 'warehouse')], capture_output=True, text=True, check=True).stdout.split()[0])
    capacity = {'free_bytes': shutil.disk_usage(work).free, 'required_bytes': int((pg_bytes + my_bytes) * 1.3) + warehouse_bytes + 8 * 1024**3,
                'basis': '实际数据库含索引大小*1.3 + 实际Hive目录 + 8GiB保护余量'}
    if capacity['free_bytes'] < capacity['required_bytes']:
        raise RuntimeError('独立恢复前实际容量不足，保留已封存备份；容量事实：' + json.dumps(capacity, ensure_ascii=False))
    directory = runtime.directory
    owner = work / '.run' / profile / 'owner.json'
    containers = subprocess.run(['docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=noema-prep-' + profile], capture_output=True, text=True, check=True).stdout.strip()
    if (directory.exists() or containers) and not owner.exists():
        raise ValueError('恢复验证目录或容器已存在且不属于本次运行，停止覆盖')
    owner.parent.mkdir(parents=True, exist_ok=True)
    owner.write_text(json.dumps({'purpose': '独立恢复抽查', 'authority': str(work / 'delivery' / version), 'cleanup': '验证结束后删除本恢复实例及可再生副本，保留交付备份和报告'}, ensure_ascii=False) + '\n')
    if directory.exists():
        runtime.compose('down', '-v', '--remove-orphans', check=False)
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    # 仅引用本次已批准的 full 凭据，既不复制密码，也不将其打包。
    (directory / 'secrets').symlink_to(work / 'profiles/full/secrets', target_is_directory=True)
    (directory / 'hive').symlink_to(work / 'profiles/full/hive', target_is_directory=True)
    values = dict(line.split('=', 1) for line in (work / '.run/full/compose.env').read_text().splitlines())
    values.update(PROFILE_DIR=str(directory), SALES_PORT='35432', HR_PORT='33306', HIVE_PORT='31000')
    private_write(work / '.run' / profile / 'compose.env', '\n'.join(k + '=' + v for k, v in values.items()) + '\n')
    shutil.copy2(work / 'delivery' / version / 'state/full/source-batches.json', work / '.run' / profile / 'source-batches.json')
    settings = json.loads((work / 'reports/full/connections.json').read_text())
    settings['sales']['port'], settings['hr']['port'], settings['hive']['port'] = 35432, 33306, 31000
    info = work / 'reports' / profile
    info.mkdir(parents=True, exist_ok=True)
    (info / 'connections.json').write_text(json.dumps(settings, indent=2) + '\n')
    data = work / 'delivery' / version / 'data'
    result = {'status': 'FAIL', 'source_version_token': backup_report['source_version_token'], 'capacity': capacity, 'checks': [], 'started_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        runtime.compose('up', '-d', '--pull', 'never', '--wait', '--wait-timeout', '300', 'sales-db', 'hr-db', 'hive-meta-db')
        restore_stream(runtime, 'sales-db', ['psql', '-X', '-h', '127.0.0.1', '-U', 'prep_admin', '-d', 'sales_ops', '-v', 'ON_ERROR_STOP=1', '-q'], 'sales-admin', 'PGPASSWORD', data / 'sales_ops.sql.gz')
        restore_stream(runtime, 'hr-db', ['mysql', '--protocol=TCP', '-h127.0.0.1', '-uroot', '-Dhr_ops'], 'hr-admin', 'MYSQL_PWD', data / 'hr_ops.sql.gz')
        restore_stream(runtime, 'hive-meta-db', ['psql', '-X', '-h', '127.0.0.1', '-U', 'hive_meta', '-d', 'hive_meta', '-v', 'ON_ERROR_STOP=1', '-q'], 'meta-admin', 'PGPASSWORD', data / 'hive_meta.sql.gz')
        with tarfile.open(data / 'hive_warehouse.tar.gz', 'r:gz') as archive:
            archive.extractall(directory, filter='data')
        # tar的data安全过滤会去掉目录模式/组写位；恢复本任务共享组的读写契约。
        warehouse = directory / 'warehouse'
        warehouse.chmod(0o2770)
        for path in warehouse.rglob('*'):
            path.chmod(0o2770 if path.is_dir() else 0o660)
        runtime.up()
        runtime.grant_business()
        beeline = runtime.hive('SELECT 42;').stdout
        result['checks'].append({'name': 'restored_beeline', 'expected': 42,
                                 'actual': 42 if re.search(r'(^|\n)42\s*(\n|$)', beeline) else 0})
        probe = runtime.hive('INSERT INTO prep_probe.persist VALUES(2,84); SELECT value FROM prep_probe.persist WHERE id=2;').stdout
        result['checks'].append({'name': 'restored_hive_write_read', 'expected': 84,
                                 'actual': 84 if re.search(r'(^|\n)84\s*(\n|$)', probe) else 0})
        generation = json.loads((work / 'reports/full/generation.json').read_text())
        quality = json.loads((work / 'reports/full/reconciliation.json').read_text())
        expected_payment = next(x['expected'] for x in quality['checks'] if x['name'] == 'ads:payment')
        actual_orders = int(runtime.pg('SELECT count(*) FROM sales.orders;').stdout.strip())
        result['checks'].append({'name': 'restored_orders', 'expected': generation['rows_by_table']['postgres:sales.orders'], 'actual': actual_orders})
        actual_payment = runtime.pg("SELECT sum(amount) FROM sales.payment WHERE status='success';").stdout.strip()
        result['checks'].append({'name': 'restored_source_payment', 'expected': str(expected_payment), 'actual': actual_payment})
        from warehouse import change_plan
        pending, _, _, _ = change_plan(work, profile, 'restore-watermark-check')
        result['checks'].append({'name': 'restored_incremental_watermark', 'expected': 0, 'actual': len(pending)})
        conn = hive_connection(work, profile)
        try:
            hive_payment = str(run_hql(conn, 'SELECT sum(payment_amount) FROM ads.retail_day')[0][0])
            result['checks'].append({'name': 'restored_hive_payment', 'expected': str(expected_payment), 'actual': hive_payment})
            for month, target in [('2026-05-01', '6000000.00'), ('2026-06-01', '6600000.00')]:
                hr = runtime.mysql(f"SELECT sum(amount) FROM payroll_cost WHERE expense_month='{month}';").stdout.strip()
                warehouse = str(run_hql(conn, f"SELECT sum(total_cost) FROM ads.hr_month WHERE dt='{month}'")[0][0])
                result['checks'] += [{'name': 'restored_mysql_cost:' + month, 'expected': target, 'actual': hr}, {'name': 'restored_hive_cost:' + month, 'expected': target, 'actual': warehouse}]
        finally:
            conn.close()
        for check in result['checks']:
            check['passed'] = Decimal(str(check['expected'])) == Decimal(str(check['actual']))
        if not all(x['passed'] for x in result['checks']):
            raise ValueError('独立恢复实例的关键指标与交付数据不符')
        result['status'] = 'PASS'
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        result['finished_at'] = dt.datetime.now(dt.timezone.utc).isoformat()
        report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        runtime.compose('down', '-v', '--remove-orphans', check=False)
        if directory.exists():
            shutil.rmtree(directory)
    return result
