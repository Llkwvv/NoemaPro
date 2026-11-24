"""按月分块、固定种子生成；每个封存块含行数、散列和可续跑状态。"""
import csv
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import random
import shutil

from model import contract, PROFILES

D = Decimal
CENT = D("0.01")


def money(value):
    return D(value).quantize(CENT, rounding=ROUND_HALF_UP)


def utc(day, hour=10, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute), dt.timezone(dt.timedelta(hours=8))).astimezone(dt.timezone.utc).isoformat()


def months(start, end):
    current = start.replace(day=1)
    while current < end:
        following = (current.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        yield max(start, current), min(end, following)
        current = following


def serial(value):
    if value is None:
        return r"\N"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    return str(value)


class Chunk:
    def __init__(self, root, name, state):
        self.root, self.name, self.state = root, name, state
        self.directory = root / (".writing-" + name)
        if self.directory.exists():
            # 只移除当前生成器自己的未封存分块；封存块始终保留。
            shutil.rmtree(self.directory)
        self.directory.mkdir(parents=True)
        self.tables = {t["database"] + ":" + t["name"]: t for t in contract()}
        self.handles, self.writers, self.counts = {}, {}, {}

    def add(self, table_name, **row):
        name = table_name
        db = "postgres" if "." in name else "mysql"
        key = db + ":" + name
        table = self.tables[key]
        counter = self.state.setdefault("counters", {})
        if "id" not in row:
            row["id"] = counter.get(key, 0) + 1
        counter[key] = max(counter.get(key, 0), row["id"])
        row.update(source_system="synthetic-noema", source_key=key + ":" + str(row["id"]), source_version=1, change_batch=self.state["base_batch"], is_deleted=False)
        expected = {c["name"] for c in table["columns"]}
        if set(row) - expected:
            raise ValueError("生成器出现未知列：" + key + " " + repr(set(row) - expected))
        for c in table["columns"]:
            if c["name"] not in row:
                if not c["nullable"]:
                    raise ValueError("缺少必需生成列：" + key + "." + c["name"])
                row[c["name"]] = None
            if row[c["name"]] is None and not c["nullable"]:
                raise ValueError("必需列生成为空：" + key + "." + c["name"])
        if key not in self.writers:
            path = self.directory / (db + "__" + name + ".csv.gz")
            raw = path.open("wb")
            zipped = gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0)
            text = io.TextIOWrapper(zipped, encoding="utf-8", newline="")
            writer = csv.writer(text, lineterminator="\n")
            writer.writerow([c["name"] for c in table["columns"]])
            self.handles[key] = (text, raw)
            self.writers[key], self.counts[key] = writer, 0
        self.writers[key].writerow([serial(row[c["name"]]) for c in table["columns"]])
        self.counts[key] += 1
        return row["id"]

    def seal(self):
        for text, raw in self.handles.values():
            text.close()
            raw.close()
        files = []
        for key, rows in sorted(self.counts.items()):
            filename = key.replace(":", "__") + ".csv.gz"
            path = self.directory / filename
            files.append({"table": key, "file": filename, "rows": rows, "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        with gzip.open(self.directory / "state.json.gz", "wt", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False)
        (self.directory / "manifest.json").write_text(json.dumps({"chunk": self.name, "files": files}, indent=2) + "\n")
        # 先持久化完整分块，再发布目录；断电后不能留下空清单冒充封存。
        for path in self.directory.iterdir():
            with path.open("rb") as f:
                os.fsync(f.fileno())
        descriptor = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        final = self.root / self.name
        self.directory.replace(final)
        descriptor = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        return files


def core(g, p):
    start = dt.date.fromisoformat(p["start"])
    g.add("core.enterprise", id=1, code="NOEMA-SYNTH", name="Noema合成零售企业")
    organizations = [(1, "HQ", "headquarters", None), (2, "HQ-BONUS", "department", 1), (3, "HQ-SUPPORT", "department", 1), (10, "WH01", "warehouse", 1)]
    organizations += [(100 + i, f"STORE{i + 1:02}", "store", 1) for i in range(p["stores"])]
    organizations += [(200 + i, f"ECOM{i + 1:02}", "ecommerce", 1) for i in range(p["ecommerce_channels"])]
    g.state["organizations"] = organizations
    for id, code, kind, parent in organizations:
        g.add("core.organization", id=id, enterprise_id=1, code=code, kind=kind)
        g.add("core.organization_history", organization_id=id, parent_id=parent, name="合成组织" + code, valid_from="2019-01-01", valid_to="9999-12-31")
    g.add("core.location", id=1, organization_id=10, code="WAREHOUSE-01", kind="warehouse", opened_on="2020-01-01", closed_on="9999-12-31")
    for i in range(p["stores"]):
        g.add("core.location", id=2 + i, organization_id=100 + i, code=f"STORE-{i + 1:02}", kind="store", opened_on="2020-01-01", closed_on="9999-12-31")
        g.add("core.channel", id=1 + i, organization_id=100 + i, code=f"STORE-{i + 1:02}", kind="store", name=f"门店{i + 1:02}")
    for i in range(p["ecommerce_channels"]):
        g.add("core.channel", id=100 + i, organization_id=200 + i, code=f"ECOM-{i + 1:02}", kind="owned" if i == 0 else "platform", name=f"电商渠道{i + 1:02}")
    for name in ("category", "brand", "supplier"):
        for i in range(1, 5):
            g.add("core." + name, id=i, code=name.upper() + str(i), name="合成" + name + str(i))
    g.add("core.unit", id=1, code="EA", name="基本销售单位")
    for i in range(1, p["skus"] + 1):
        g.add("core.product", id=i, code=f"SKU-{i:05}", category_id=(i - 1) % 4 + 1, brand_id=(i - 1) % 4 + 1, supplier_id=(i - 1) % 4 + 1, unit_id=1, kind="food" if i % 2 else "household", shelf_life_days=90 if i % 2 else None)
        g.add("core.product_history", product_id=i, name=("包装食品" if i % 2 else "日化百货") + f"{i:05}", pack_spec="1基本单位/销售包装", sale_price=money(8 + i % 83), tax_rate="0.09" if i % 2 else "0.13", valid_from="2020-01-01", valid_to="9999-12-31")
    customers = 100 if p["skus"] == 10 else 10000
    g.state["customers"] = customers
    for i in range(1, customers + 1):
        g.add("core.customer", id=i, member_code=f"M-{i:06}", joined_on=start - dt.timedelta(days=90 + i % 730))
    for i in range(p["ecommerce_channels"]):
        for member in range(1, min(customers, 100) + 1):
            account = g.add("core.platform_account", channel_id=100 + i, account_key=f"P{i}-{member}")
            if member % 3:
                joined = start - dt.timedelta(days=90 + member % 730)
                g.add("core.customer_binding", platform_account_id=account, customer_id=member, evidence="合成企业注册验证映射-v1", valid_from=joined, valid_to="9999-12-31")


def daily_counts(p, seed):
    start, end = dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end_exclusive"])
    days = (end - start).days
    rng = random.Random(seed)
    def schedule(mean):
        weights = []
        for n in range(days):
            day = start + dt.timedelta(days=n)
            season = 1.18 if day.month in (1, 2, 11, 12) else 1.08 if day.month == 5 else 0.80 if day.month == 6 else 1
            weights.append(season * (1.12 if day.weekday() >= 5 else 1) * rng.uniform(0.9, 1.1))
        total = days * mean
        denominator = sum(weights)
        values = [int(total * w / denominator) for w in weights]
        for i in range(total - sum(values)):
            values[(i * 37) % days] += 1
        return values
    store_mean = p.get("store_orders_per_day", p.get("store_orders_per_day_mean"))
    ecom_mean = p.get("ecommerce_orders_per_day", p.get("ecommerce_orders_per_day_mean"))
    return [schedule(store_mean) for _ in range(p["stores"])], schedule(ecom_mean)


def generate(work, profile):
    from generate_sales import Sales
    from generate_hr import HR
    p = PROFILES[profile]
    source_hash = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("generate*.py")):
        source_hash.update(path.read_bytes())
    source_hash.update(json.dumps(PROFILES, sort_keys=True).encode())
    source_hash.update(json.dumps(contract(), sort_keys=True).encode())
    fingerprint = source_hash.hexdigest()
    root = work / "work" / profile / "generated"
    root.mkdir(parents=True, exist_ok=True)
    parameter_path = root / "parameters.json"
    if parameter_path.exists():
        if json.loads(parameter_path.read_text())["fingerprint"] != fingerprint:
            if any(root.glob("*/manifest.json")):
                raise ValueError("已存在不同版本的封存生成结果；不得混用，请先核对既有装载与产物")
            parameter_path.write_text(json.dumps({"profile": profile, "fingerprint": fingerprint, "parameters": p}, indent=2))
    else:
        parameter_path.write_text(json.dumps({"profile": profile, "fingerprint": fingerprint, "parameters": p}, indent=2))
    state = {"base_batch": profile + "-base", "counters": {}, "stock": {}, "batches": {}, "returns": [], "reserved": {}}
    start, end = dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end_exclusive"])
    chunks = ["000-static", *[a.strftime("%Y-%m") for a, b in months(start, end)]]
    manifest = []
    stores, ecommerce = daily_counts(p, PROFILES["seed"])
    for index, name in enumerate(chunks):
        if shutil.disk_usage(root).free < 8 * 1024**3:
            raise RuntimeError("可用空间低于8 GiB生成保护水位；已封存分块保留，可扩容后续跑")
        saved = root / name
        if saved.exists():
            with gzip.open(saved / "state.json.gz", "rt", encoding="utf-8") as f:
                state = json.load(f)
            manifest += [{**x, "chunk": name} for x in json.loads((saved / "manifest.json").read_text())["files"]]
            continue
        writer = Chunk(root, name, state)
        sales, hr = Sales(writer, p), HR(writer, p)
        if index == 0:
            core(writer, p)
            sales.opening(start)
            hr.initial(start)
            sales.order(start - dt.timedelta(days=1), 1, 1, random.Random(PROFILES["seed"]), opening=True)
        else:
            begin, stop = next((a, b) for a, b in months(start, end) if a.strftime("%Y-%m") == name)
            day = begin
            while day < stop:
                rng = random.Random(PROFILES["seed"] + day.toordinal())
                if day == start:
                    sales.receive_opening_transfer(day)
                    sales.batch(1, day)
                sales.process_returns(day)
                n = (day - start).days
                for store in range(p["stores"]):
                    for _ in range(stores[store][n]):
                        sales.order(day, store + 1, store + 2, rng)
                for j in range(ecommerce[n]):
                    channel = 100 + j % p["ecommerce_channels"]
                    sales.order(day, channel, 1, rng)
                hr.day(day)
                day += dt.timedelta(days=1)
            hr.month(begin, stop)
            sales.expenses(begin)
            if stop == end:
                sales.expire_all(end - dt.timedelta(days=1))
        files = writer.seal()
        manifest += [{**x, "chunk": name} for x in files]
        print(json.dumps({"profile": profile, "sealed_chunk": name, "rows": sum(x["rows"] for x in files)}, ensure_ascii=False), flush=True)
    result = {"status": "GENERATED", "profile": profile, "fingerprint": fingerprint, "files": manifest,
              "rows_by_table": {key: sum(x["rows"] for x in manifest if x["table"] == key) for key in sorted({x["table"] for x in manifest})},
              "dates": [p["start"], p["end_exclusive"]], "opening_records": True}
    report = work / "reports" / profile / "generation.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return {k: v for k, v in result.items() if k != "files"}
