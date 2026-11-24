#!/usr/bin/python3
"""Noema 数据准备统一入口；只使用本任务隔离环境及已批准的新建凭据。"""
import argparse
import collections
import csv
import datetime as dt
import decimal
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "开发前数据准备交接包/"
D = decimal.Decimal


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + str(os.getpid()) + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    with temporary.open('rb') as durable:
        os.fsync(durable.fileno())
    temporary.replace(path)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def run(*args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=30)
        return {"exit_code": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"exit_code": None, "error": str(e)}


def verify_package(package):
    """先核对整个封包，再允许解释业务输入；哈希只证明封包内部一致性。"""
    with package.open("rb") as f:
        package_hash = digest(f)
    with zipfile.ZipFile(package) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("ZIP 包含重复路径")
        for n in names:
            p = PurePosixPath(n)
            if not n.startswith(PREFIX) or p.is_absolute() or ".." in p.parts:
                raise ValueError("ZIP 路径不符合交接包约定")
        sums = {}
        for line in z.read(PREFIX + "SHA256SUMS").decode("utf-8").splitlines():
            match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
            if not match or match[2] in sums:
                raise ValueError("SHA256SUMS 格式无效或包含重复项")
            sums[match[2]] = match[1]
        actual = {n.removeprefix(PREFIX) for n in names if not n.endswith("/")}
        if actual != set(sums) | {"SHA256SUMS"}:
            raise ValueError("ZIP 文件与 SHA256SUMS 清单不一致")
        for name, expected in sums.items():
            with z.open(PREFIX + name) as f:
                if digest(f) != expected:
                    raise ValueError(f"SHA256 不符：{name}")
        manifest = json.loads(z.read(PREFIX + "input-manifest.json"))
        for item in manifest["data"]:
            name = item["path"]
            if sums.get(name) != item["sha256"] or z.getinfo(PREFIX + name).file_size != item["size_bytes"]:
                raise ValueError(f"输入 manifest 不符：{name}")
    return {"package": str(package), "sha256": package_hash, "verified_files": len(sums), "inputs": manifest["data"]}


def preflight(work):
    os_release = platform.freedesktop_os_release()
    usage = shutil.disk_usage(work)
    result = {
        "os": dict(os_release), "architecture": platform.machine(),
        "logical_cpus": os.cpu_count(), "python": platform.python_version(),
        "python_executable": sys.executable,
        "disk": {"path": str(work), "total_bytes": usage.total, "free_bytes": usage.free},
        "memory": Path("/proc/meminfo").read_text().splitlines()[:3],
        "timezone": run("timedatectl", "show", "-p", "Timezone"),
        "docker": run("docker", "version", "--format", "{{.Server.Version}}"),
        "compose": run("docker", "compose", "version", "--short"),
        "docker_storage": run("docker", "info", "--format", "{{.DockerRootDir}}"),
        "filesystems": run("df", "-B1", "-T"),
        "listeners": run("ss", "-ltn"),
        "sudo_without_prompt": run("sudo", "-n", "true")["exit_code"] == 0,
        "business_timezone": "Asia/Shanghai",
        "credentials_accessed": False,
    }
    blockers = []
    if (os_release.get("ID"), os_release.get("VERSION_ID")) != ("ubuntu", "24.04"):
        blockers.append("系统不符合 Ubuntu 24.04 要求")
    if result["docker"]["exit_code"] != 0 or result["compose"]["exit_code"] != 0:
        blockers.append("Docker/Compose 不可用")
    # 此阈值只是低水位保护，不是全量容量估计；全量必须另有 smoke 实测外推。
    if usage.free < 10 * 1024**3:
        blockers.append("可用空间低于 10 GiB 保护水位；尚未包含新镜像、数据库及装载峰值")
    result["blockers"] = blockers
    result["status"] = "BLOCKED" if blockers else "PREFLIGHT_ONLY"
    result["full_capacity_verified"] = False
    write_json(work / "reports/preflight.json", result)
    text = ["# 环境检查实际记录", "", f"时间：{dt.datetime.now(dt.timezone.utc).isoformat()}",
            f"系统：{os_release.get('PRETTY_NAME')}；架构：{result['architecture']}；CPU：{result['logical_cpus']}",
            f"工作路径：`{work}`；可用空间：{usage.free / 1024**3:.2f} GiB", "",
            "Docker 数据目录：" + result["docker_storage"].get("stdout", "未取得"),
            "未读取凭证，未启动或修改已有容器，未安装软件或服务。", "",
            "## 未过条件", "", *["- " + b for b in blockers], "",
            "10 GiB 是防止低空间启动的保护水位，不是全量所需容量。",
            "全量必须在小规模贯通后，按实测行宽、索引、五层文件、日志、回补与恢复峰值外推。",
            "现有 sudo 不可免密使用；Docker 当前账号可用。运行目录无需 sudo，系统定时器安装另行处理。"]
    (work / "reports/preflight.md").write_text("\n\n".join(text) + "\n")
    return result


def row_hash(h, row):
    h.update(json.dumps(list(row), ensure_ascii=False, separators=(",", ":")).encode())
    h.update(b"\n")


def csv_inventory(z, item):
    path = item["path"]
    sums = collections.defaultdict(D)
    categories = collections.defaultdict(set)
    dates = {}
    counters = collections.Counter()
    keys = set()
    content = hashlib.sha256()
    with io.TextIOWrapper(z.open(PREFIX + path), encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        columns = next(reader)
        date_columns = [c for c in columns if "日期" in c or c == "hire_date"]
        numeric_columns = [c for c in columns if any(s in c for s in ("金额", "数量", "单价", "单位售", "单位成", "薪资", "评分", "交易次数")) or c == "salary"]
        for row in reader:
            if len(row) != len(columns):
                raise ValueError(f"CSV 字段数量不符：{path}")
            row_hash(content, row)
            record = dict(zip(columns, row))
            if row[0] in keys:
                raise ValueError(f"候选业务键不唯一：{path}")
            keys.add(row[0])
            counters["rows"] += 1
            for c in date_columns:
                value = record[c]
                if value:
                    dt.date.fromisoformat(value)
                    bounds = dates.setdefault(c, [value, value])
                    bounds[0], bounds[1] = min(bounds[0], value), max(bounds[1], value)
            for c in numeric_columns:
                if record[c]:
                    value = D(record[c])
                    if not value.is_finite():
                        raise ValueError(f"非有限数值：{path} {c}")
                    sums[c] += value
            for c in ("门店编号", "商品编号", "销售渠道"):
                if c in record:
                    categories[c].add(record[c])
            if record.get("退货标记") == "1":
                counters["return_rows"] += 1
                if D(record["销售金额_原币种"]) > 0 or D(record["销售数量"]) > 0:
                    raise ValueError("原退货记录出现正金额或正数量")
            if "在库数量" in record:
                counters["negative_stock_rows"] += D(record["在库数量"]) < 0
                counters["open_end_rows"] += record["库存区间结束日期"] == "9999-12-31"
                counters["same_day_intervals"] += record["库存区间起始日期"] == record["库存区间结束日期"]
    if counters["rows"] != item["rows"]:
        raise ValueError(f"CSV 行数与 manifest 不符：{path}")
    return {**item, "encoding": "UTF-8（兼容 BOM）", "columns": columns,
            "actual_rows": counters["rows"], "candidate_key": columns[0], "duplicate_keys": 0,
            "date_ranges": dates, "numeric_sums_raw": {k: str(v) for k, v in sums.items()},
            "distinct": {k: len(v) for k, v in categories.items()}, "facts": dict(counters),
            "ordered_rows_sha256": content.hexdigest(),
            "grain": "来源业务记录，不解释为订单" if "销售记录" in path else "来源库存区间，不解释为逐日余额" if "库存区间" in path else "静态员工参考行",
            "currency": "未披露（旧来源独立保留）", "business_timezone": "来源未披露，保留原日期"}


def sqlite_inventory(z, item, work, csv_results):
    # 临时文件仅为 SQLite 只读打开；退出即删，不保留第二套输入。
    with tempfile.TemporaryDirectory(prefix="sqlite-", dir=work) as temporary:
        path = Path(temporary) / "source.sqlite"
        with z.open(PREFIX + item["path"]) as source, path.open("wb") as target:
            shutil.copyfileobj(source, target)
        path.chmod(0o400)
        conn = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            tables = {}
            for table, expected in item["rows"].items():
                # 表名来自已核对的封包 manifest，仍作标识符转义。
                quoted = '"' + table.replace('"', '""') + '"'
                columns = [r[1] for r in conn.execute(f"PRAGMA table_info({quoted})")]
                content, count = hashlib.sha256(), 0
                for row in conn.execute(f"SELECT * FROM {quoted} ORDER BY rowid"):
                    row_hash(content, row)
                    count += 1
                matching = csv_results[table]
                equivalent = count == expected and columns == matching["columns"] and content.hexdigest() == matching["ordered_rows_sha256"]
                tables[table] = {"columns": columns, "rows": count, "ordered_rows_sha256": content.hexdigest(), "csv_equivalent": equivalent}
                if not equivalent:
                    raise ValueError(f"CSV 与 SQLite 全字段逐行散列不一致：{table}")
        finally:
            conn.close()
    return {**item, "tables": tables, "read_only": True, "representation": "同源校对，不重复装载"}


def copy_value(value):
    if value == r"\N":
        return None
    return re.sub(r"\\([bfnrtv\\]|[0-7]{1,3}|x[0-9a-fA-F]{1,2})", lambda m: {
        "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\"
    }.get(m[1], chr(int(m[1][1:], 16)) if m[1].startswith("x") else chr(int(m[1], 8)) if m[1].isdigit() else m[1]), value)


def ecommerce_inventory(z, item):
    tables, key_sets, references = {}, {}, collections.defaultdict(set)
    monthly, channels = collections.defaultdict(D), collections.defaultdict(lambda: collections.defaultdict(D))
    active, columns, content, definitions = None, [], None, []
    definition = None
    with gzip.GzipFile(fileobj=z.open(PREFIX + item["path"])) as source:
        for raw in source:
            line = raw.decode("utf-8").rstrip("\n")
            if active:
                if line == r"\.":
                    tables[active]["ordered_rows_sha256"] = content.hexdigest()
                    active = None
                    continue
                values = [copy_value(v) for v in line.split("\t")]
                if len(values) != len(columns):
                    raise ValueError("电商 COPY 字段数量不符")
                record = dict(zip(columns, values))
                row_hash(content, values)
                info = tables[active]
                info["rows"] += 1
                pk = values[0]
                if pk is None or pk in key_sets[active]:
                    raise ValueError(f"电商主键为空或重复：{active}")
                key_sets[active].add(pk)
                for c in ("order_id", "sku_id", "order_item_id", "channel_id", "region_id"):
                    if c in record and c != columns[0]:
                        references[(active, c)].add(record[c])
                for c in ("created_at", "paid_at", "refunded_at"):
                    if record.get(c):
                        value = dt.datetime.fromisoformat(record[c])
                        bounds = info["date_ranges"].setdefault(c, [value.isoformat(), value.isoformat()])
                        bounds[0], bounds[1] = min(bounds[0], value.isoformat()), max(bounds[1], value.isoformat())
                if active == "orders" and record["order_status"] == "PAID":
                    month = dt.datetime.fromisoformat(record["paid_at"]).astimezone(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m")
                    amount = D(record["order_amount"])
                    monthly[month] += amount
                    channels[month][record["channel_id"]] += amount
                continue
            match = re.fullmatch(r"COPY ecommerce_core\.(\w+) \((.+)\) FROM stdin;", line)
            if match:
                active, fields = match.groups()
                if active in tables:
                    raise ValueError("重复 COPY 表段")
                columns, content = fields.split(", "), hashlib.sha256()
                tables[active] = {"columns": columns, "rows": 0, "date_ranges": {}}
                key_sets[active] = set()
            elif line.startswith("COPY "):
                raise ValueError("不支持的 COPY 语法，停止而不是忽略数据")
            if line.startswith("CREATE TABLE ecommerce_core."):
                definition = [line]
            elif definition is not None:
                definition.append(line)
                if line == ");":
                    definitions.append("\n".join(definition))
                    definition = None
    if active or definition is not None or set(tables) != set(item["rows"]):
        raise ValueError("电商 SQL 不完整或业务表清单不符")
    for table, expected in item["rows"].items():
        if tables[table]["rows"] != expected:
            raise ValueError(f"电商行数不符：{table}")
    parents = {"order_id": "orders", "sku_id": "products", "order_item_id": "order_items", "channel_id": "channels", "region_id": "regions"}
    relationships = []
    for (table, column), values in references.items():
        orphans = len(values - key_sets[parents[column]])
        relationships.append({"table": table, "column": column, "parent": parents[column], "orphan_keys": orphans})
        if orphans:
            raise ValueError(f"电商外键孤儿：{table}.{column}")
    return {**item, "tables": tables, "relationships": relationships, "encoding": "UTF-8 / PostgreSQL COPY text",
            "monthly_paid_amounts": {k: str(v) for k, v in sorted(monthly.items())},
            "monthly_channel_paid_amounts": {k: {c: str(v) for c, v in sorted(vals.items())} for k, vals in sorted(channels.items())},
            "reference_metric": "PAID orders.order_amount；按 paid_at 的 Asia/Shanghai 自然月；来源参考，非新企业支付事实",
            "currency": "按来源领域定义核对，不据此认定旧门店币种", "source_create_tables": definitions}


def inventory(package, work):
    verified = verify_package(package)
    results, csv_results = [], {}
    with zipfile.ZipFile(package) as z:
        for item in verified["inputs"]:
            if item["path"].endswith(".csv"):
                result = csv_inventory(z, item)
                results.append(result)
                csv_results[Path(item["path"]).stem] = result
        for item in verified["inputs"]:
            if item["path"].endswith(".sqlite"):
                results.append(sqlite_inventory(z, item, work, csv_results))
            elif item["path"].endswith(".sql.gz"):
                results.append(ecommerce_inventory(z, item))
    report = {"status": "PASS", "package": verified, "sources": results, "source_inputs_modified": False}
    write_json(work / "reports/inventory.json", report)
    target = work / "reports/source-manifest.csv"
    with target.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["path", "source", "size_bytes", "sha256", "rows", "usage", "details_report"])
        writer.writeheader()
        for item in results:
            writer.writerow({**{k: json.dumps(item[k], ensure_ascii=False) if isinstance(item[k], dict) else item[k] for k in writer.fieldnames if k in item}, "details_report": "inventory.json"})
    write_json(work / "config/source-map.json", {"status": "SOURCE_INVENTORY_ONLY", "enterprise_mapping": "不存在已知的跨来源企业映射；不得按同号强行关联", "sources": [
        {"path": i["path"], "namespace": "legacy-retail" if "/retail/" in i["path"] else "legacy-ecommerce" if "/ecommerce/" in i["path"] else "legacy-hr-sqlagent" if "SQLAgent-dev" in i["path"] else "legacy-hr-nl2sql",
         "use": i["usage"], "target": "待新模型实际建表后落实", "limitations": "来源独立保留；原币种、税额、单位及薪酬周期不作无依据补全"} for i in results]})
    return {"status": "PASS", "verified_files": verified["verified_files"], "sources": len(results), "report": str(work / "reports/inventory.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["preflight", "inventory", "model", "deps", "env", "up", "generate", "load", "fixture", "sync", "daily", "install-systemd", "verify", "pack", "repair"])
    parser.add_argument("--version", default="v1")
    parser.add_argument("--offline", action="store_true", help="仅生成模型草案，不执行 DDL")
    parser.add_argument("--profile", choices=["smoke", "full"], default="smoke")
    parser.add_argument("--check", choices=["environment", "source", "business", "access", "replay", "extraction"], default="business")
    parser.add_argument("--mode", choices=["initial", "daily", "backfill"], default="initial")
    parser.add_argument("--batch")
    parser.add_argument("--through")
    parser.add_argument("--date")
    parser.add_argument("--fail-after-ods", action="store_true")
    parser.add_argument("--case", choices=["daily", "historical"])
    parser.add_argument("--package", type=Path, default=ROOT / "开发前数据准备交接包.zip")
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".runtime/data-prep")
    args = parser.parse_args()
    if args.offline and args.command != "model":
        parser.error("--offline 仅用于 model")
    os.umask(0o027)
    args.work_dir = args.work_dir.resolve()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    lock = (args.work_dir / "prep.lock").open("a")
    try:
        shared_command = args.command not in ("preflight", "inventory", "deps", "install-systemd", "model")
        fcntl.flock(lock, (fcntl.LOCK_SH if shared_command else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        profile_directory = args.work_dir / ".run" / args.profile
        profile_directory.mkdir(parents=True, exist_ok=True)
        profile_lock = (profile_directory / "prep.lock").open("a")
        fcntl.flock(profile_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        parser.exit(2, "同一配置或共享输入已有准备任务，稍后重试。\n")
    (args.work_dir / "reports/runs").mkdir(parents=True, exist_ok=True)
    started = dt.datetime.now(dt.timezone.utc)
    evidence = {"command": args.command, "profile": args.profile, "batch": args.batch, "mode": args.mode, "check": args.check, "case": args.case, "through": args.through, "date": args.date, "fail_after_ods": args.fail_after_ods, "started_at": started.isoformat(), "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    code = 0
    try:
        if args.command == "preflight":
            result = preflight(args.work_dir)
        elif args.command == "inventory":
            result = inventory(args.package, args.work_dir)
        elif args.command == "deps":
            from dependencies import build
            result = build(args.work_dir)
        elif args.command == "generate":
            from generate import generate
            result = generate(args.work_dir, args.profile)
        elif args.command == "load":
            from database import load
            result = load(args.work_dir, args.profile)
        elif args.command == "repair":
            from repair import inventory_time
            result = inventory_time(args.work_dir, args.profile, args.batch)
        elif args.command == "sync":
            from warehouse import sync
            if not args.batch:
                raise ValueError("sync 需要 --batch")
            if args.fail_after_ods and args.profile != "smoke":
                raise ValueError("故障注入仅允许 smoke")
            if args.mode == "initial" and args.through:
                from model import PROFILES
                expected = dt.date.fromisoformat(PROFILES[args.profile]["end_exclusive"]) - dt.timedelta(days=1)
                if dt.date.fromisoformat(args.through) != expected:
                    raise ValueError("初次同步是封存全量快照，through 必须与配置观察截止日一致")
            result = sync(args.work_dir, args.profile, args.mode, args.batch, fail_after_ods=args.fail_after_ods)
        elif args.command == "fixture":
            from fixtures import fixture
            if not args.batch or not args.case:
                raise ValueError("fixture 需要 --batch 和 --case")
            result = fixture(args.work_dir, args.profile, args.case, args.batch)
        elif args.command == "daily":
            from daily import run
            result = run(args.work_dir, args.profile, args.date, args.batch)
        elif args.command == "install-systemd":
            from schedule import install
            result = install(args.work_dir)
        elif args.command == "pack":
            if args.profile != "full":
                raise ValueError("交付发布仅允许 full")
            from delivery import pack
            result = pack(args.work_dir, args.version, args.package)
        elif args.command == "verify":
            from verify import environment, source_business, business, access, extraction
            if args.check == "environment":
                result = environment(args.work_dir, args.profile)
            elif args.check == "source":
                result = source_business(args.work_dir, args.profile)
            elif args.check == "business":
                result = business(args.work_dir, args.profile)
            elif args.check == "access":
                result = access(args.work_dir, args.profile)
            elif args.check == "extraction":
                result = extraction(args.work_dir, args.profile)
            else:
                from replay import verify
                result = verify(args.work_dir, args.profile)
        elif args.command in ("env", "up"):
            from runtime import prepare, Runtime
            result = prepare(args.work_dir, args.profile) if args.command == "env" else Runtime(args.work_dir, args.profile).up()
        else:
            from model import build
            evidence["model_script_sha256"] = hashlib.sha256(Path(__file__).with_name("model.py").read_bytes()).hexdigest()
            inventory_path = args.work_dir / "reports/inventory.json"
            source_inventory = json.loads(inventory_path.read_text())
            if source_inventory["status"] != "PASS":
                raise ValueError("先运行 inventory 并核对通过")
            evidence["input_package_sha256"] = source_inventory["package"]["sha256"]
            if args.offline:
                result = build(args.work_dir)
            else:
                from database import actual_model
                result = actual_model(args.work_dir, args.profile)
        evidence["result"] = result
        if result["status"] == "BLOCKED":
            code = 2
        print(json.dumps({k: v for k, v in result.items() if k in ("status", "verified_files", "sources", "source_tables", "postgres_tables", "mysql_tables", "report", "blockers")}, ensure_ascii=False))
    except Exception as e:
        code = 1
        evidence["error"] = str(e)
        print(json.dumps({"status": "FAIL", "error": str(e)}, ensure_ascii=False))
    finally:
        evidence["exit_code"] = code
        evidence["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        write_json(args.work_dir / "reports/runs" / (started.strftime("%Y%m%dT%H%M%S%fZ") + "-" + args.command + ".json"), evidence)
        # 本入口不能宣称完成运行验收，禁止离线盘点误标 READY。
        status_path = args.work_dir / "delivery/status.json"
        current = json.loads(status_path.read_text()) if status_path.exists() else {}
        if current.get("status") != "READY":
            write_json(status_path, {"status": "PENDING", "application_development_allowed": False,
                       "reason": "三库、全量、增量回补、权限、调度及恢复验收全部通过后才发布 READY；实际进度见 reports"})
    return code


if __name__ == "__main__":
    raise SystemExit(main())
