"""隔离 smoke 中的真实源端变更，业务数据和 CDC 事件在同一源事务提交。"""
import csv
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import json
import random

from database import Clients, ordered_tables, parsed
from generate import Chunk, money, utc
from generate_sales import Sales
from model import PROFILES, quote, contract
from warehouse import json_value, small


def dates_for(row):
    if not row:
        return []
    result = []
    for key in ("business_date", "expense_month", "effective_on", "as_of", "valid_from", "valid_to"):
        if row.get(key):
            value = str(row[key])[:10]
            if value < "2099-01-01":
                result.append(value)
    if not result:
        for key in ("created_at", "ordered_at", "received_at", "occurred_at", "starts_at", "counted_at", "sent_at", "offered_on"):
            if row.get(key):
                value = row[key]
                if key.endswith("_on"):
                    result.append(str(value)[:10])
                else:
                    value = dt.datetime.fromisoformat(str(value))
                    if value.tzinfo is None:
                        value = value.replace(tzinfo=dt.timezone.utc)
                    result.append(value.astimezone(dt.timezone(dt.timedelta(hours=8))).date().isoformat())
                break
    return sorted(set(result))


class Mutations:
    def __init__(self, clients, batch):
        self.clients, self.batch, self.operations = clients, batch, []
        self.tables = {(t["database"], t["name"]): t for t in contract()}
        self.staged, self.maximum = {}, {}

    def query(self, db, sql, args=()):
        conn = self.clients.pg if db == "postgres" else self.clients.my
        with conn.cursor() as cursor:
            cursor.execute(sql, args)
            columns = [x[0] for x in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def next_id(self, db, table):
        key = (db, table)
        if key not in self.maximum:
            self.maximum[key] = int(self.query(db, "SELECT coalesce(max(id),0) n FROM " + quote(table, db))[0]["n"])
        self.maximum[key] += 1
        return self.maximum[key]

    def add(self, db, table, row):
        key = (db, table, row["id"])
        self.staged[key] = row
        self.maximum[(db, table)] = max(self.maximum.get((db, table), 0), row["id"])
        self.operations.append({"database": db, "table": table, "id": row["id"], "operation": "I", "before": None, "after": row, "before_dates": [], "after_dates": dates_for(row)})

    def update(self, db, table, id, patch):
        if (db, table) not in self.tables:
            raise ValueError("不在本次源模型中的表")
        before = self.staged.get((db, table, id))
        if before is None:
            before = self.query(db, "SELECT * FROM " + quote(table, db) + " WHERE id=%s", (id,))[0]
        after = {**before, **patch, "source_version": before["source_version"] + 1, "change_batch": self.batch}
        self.staged[(db, table, id)] = after
        self.operations.append({"database": db, "table": table, "id": id, "operation": "D" if after["is_deleted"] else "U", "before": before, "after": after, "before_dates": dates_for(before), "after_dates": dates_for(after)})


def daily(work, profile, batch, mutations):
    state_file = work / ".run" / profile / "latest-fixture-state.json"
    if state_file.exists():
        snapshot = work / json.loads(state_file.read_text())["path"]
    else:
        snapshot = work / "work" / profile / "generated" / "2026-06" / "state.json.gz"
    with gzip.open(snapshot, "rt", encoding="utf-8") as f:
        state = json.load(f)
    state["base_batch"] = batch
    for t in contract():
        db, name = t["database"], t["name"]
        maximum = mutations.query(db, "SELECT coalesce(max(id),0) n FROM " + quote(name, db))[0]["n"]
        state["counters"][db + ":" + name] = int(maximum)
    root = work / "work" / profile / "fixtures" / batch
    root.mkdir(parents=True, exist_ok=True)
    writer = Chunk(root, "source", state)
    parameters = {**PROFILES[profile], "end_exclusive": "2026-06-05"}
    Sales(writer, parameters).order(dt.date(2026, 6, 4), 100, 1, random.Random(20260604))
    # 仅作删除回补验收的隔离旧费用分区，后续历史用例会显式删除它。
    writer.add("cost.expense", organization_id=100, channel_id=1, expense_month="2026-04-01", paid_on="2026-04-05", kind="rent", amount_net="19.99", is_reference_only=False)
    files = writer.seal()
    mapping = {t["database"] + ":" + t["name"]: t for t in contract()}
    for item in files:
        table = mapping[item["table"]]
        with gzip.open(root / "source" / item["file"], "rt", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            next(reader)
            for row in reader:
                record = {c["name"]: parsed(v, c) for c, v in zip(table["columns"], row)}
                mutations.add(table["database"], table["name"], record)
    mutations.update("postgres", "sales.orders", 1, {"status": "cancelled"})
    id = mutations.next_id("postgres", "sales.order_status_event")
    record = {"id": id, "order_id": 1, "from_status": "pending", "to_status": "cancelled", "occurred_at": utc(dt.date(2026, 6, 4), 9), "business_date": "2026-06-04", "source_system": "synthetic-noema", "source_key": "postgres:sales.order_status_event:" + str(id), "source_version": 1, "change_batch": batch, "is_deleted": False}
    mutations.add("postgres", "sales.order_status_event", record)
    return root / "source/state.json.gz"


def historical(work, profile, batch, m):
    # 一笔迟到、部分、跨月退款；金融退款可以不伴随实物退货。
    item = m.query("postgres", "SELECT p.id payment_id,l.id line_id FROM sales.payment p JOIN sales.orders o ON o.id=p.order_id JOIN sales.order_line l ON l.order_id=o.id WHERE o.business_date='2026-05-30' AND l.paid_goods_amount>2 AND NOT EXISTS(SELECT 1 FROM sales.refund r WHERE r.payment_id=p.id) ORDER BY p.id,l.id LIMIT 1")[0]
    id = m.next_id("postgres", "sales.refund")
    common = {"source_system": "synthetic-noema", "source_version": 1, "change_batch": batch, "is_deleted": False}
    m.add("postgres", "sales.refund", {**common, "id": id, "source_key": f"postgres:sales.refund:{id}", "payment_id": item["payment_id"], "requested_at": utc(dt.date(2026, 6, 2), 11), "refunded_at": utc(dt.date(2026, 6, 2), 12), "business_date": "2026-06-02", "status": "success", "amount": "1.23"})
    allocation = m.next_id("postgres", "sales.refund_allocation")
    m.add("postgres", "sales.refund_allocation", {**common, "id": allocation, "source_key": f"postgres:sales.refund_allocation:{allocation}", "refund_id": id, "order_line_id": item["line_id"], "kind": "goods", "amount": "1.23", "quantity": 0})
    # 将员工12的组织异动从6月1日更正到5月31日，并联动任职、班次和归属成本。
    assignments = m.query("mysql", "SELECT * FROM assignment WHERE employee_id=12 ORDER BY valid_from")
    previous, current = assignments[0], assignments[1]
    m.update("mysql", "assignment", previous["id"], {"valid_to": "2026-05-31"})
    m.update("mysql", "assignment", current["id"], {"valid_from": "2026-05-31"})
    for row in m.query("mysql", "SELECT id FROM employment_event WHERE employee_id=12 AND kind='transfer'"):
        m.update("mysql", "employment_event", row["id"], {"effective_on": "2026-05-31", "recorded_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)})
    for row in m.query("mysql", "SELECT id FROM `shift` WHERE employee_id=12 AND business_date='2026-05-31'"):
        m.update("mysql", "shift", row["id"], {"assignment_id": current["id"]})
    for old in m.query("mysql", "SELECT * FROM payroll_cost WHERE employee_id=12 AND expense_month='2026-05-01'"):
        piece = money(old["amount"] / 31)
        remaining = old["amount"] - piece
        m.update("mysql", "payroll_cost", old["id"], {"amount": remaining})
        new_id = m.next_id("mysql", "payroll_cost")
        new_key = f"HR-COST-{new_id:09}"
        new = {**old, **common, "id": new_id, "source_key": f"mysql:payroll_cost:{new_id}", "cost_key": new_key, "assignment_id": current["id"], "organization_id": current["organization_id"], "amount": piece}
        m.add("mysql", "payroll_cost", new)
        expense = m.query("postgres", "SELECT * FROM cost.expense WHERE hr_cost_key=%s", (old["cost_key"],))[0]
        m.update("postgres", "cost.expense", expense["id"], {"amount_net": remaining})
        new_expense_id = m.next_id("postgres", "cost.expense")
        m.add("postgres", "cost.expense", {**expense, **common, "id": new_expense_id, "source_key": f"postgres:cost.expense:{new_expense_id}", "organization_id": current["organization_id"], "hr_cost_key": new_key, "amount_net": piece})
    old_partition = m.query("postgres", "SELECT id FROM cost.expense WHERE expense_month='2026-04-01' AND NOT is_deleted")
    if len(old_partition) != 1:
        raise ValueError("删除回补用例的旧分区必须恰有一条源记录")
    m.update("postgres", "cost.expense", old_partition[0]["id"], {"is_deleted": True})
    return None


def restored_values(row, table):
    result = []
    for c in table["columns"]:
        value = row[c["name"]]
        if value is None:
            result.append(None)
        elif c["type"] == "boolean":
            result.append(bool(value))
        else:
            result.append(parsed(str(value), c))
    return result


def commit(clients, operations, batch, sealed_hash):
    tables = {(t["database"], t["name"]): t for t in contract()}
    rank = {(t["database"], t["name"]): i for i, t in enumerate(ordered_tables())}
    completed = []
    for db in ("mysql", "postgres"):
        subset = sorted((x for x in operations if x["database"] == db), key=lambda x: rank[(db, x["table"])])
        if not subset:
            continue
        conn = clients.pg if db == "postgres" else clients.my
        control = "prep." if db == "postgres" else "prep_"
        with conn.cursor() as cur:
            cur.execute(f"SELECT sealed_sha256 FROM {control}change_batch WHERE batch_id=%s", (batch,))
            previous = cur.fetchone()
            if previous:
                if previous[0] != sealed_hash:
                    raise ValueError("已提交源批次与封存输入不同")
                conn.commit()
                completed.append(db)
                continue
            cur.execute(f"INSERT INTO {control}change_batch VALUES(%s,%s,%s)", (batch, dt.datetime.now(dt.timezone.utc).replace(tzinfo=None), sealed_hash))
            cur.execute(f"SELECT coalesce(max(id),0) FROM {control}change_event")
            sequence = cur.fetchone()[0]
            for op in subset:
                table = tables[(db, op["table"])]
                columns = [c["name"] for c in table["columns"]]
                values = restored_values(op["after"], table)
                if op["operation"] == "I":
                    sql = "INSERT INTO " + quote(op["table"], db) + " (" + ','.join(quote(c, db) for c in columns) + ") VALUES(" + ','.join(['%s'] * len(columns)) + ")"
                    cur.execute(sql, values)
                else:
                    previous_version = op["before"]["source_version"]
                    setters = ','.join(quote(c, db) + '=%s' for c in columns if c != "id")
                    cur.execute("UPDATE " + quote(op["table"], db) + " SET " + setters + " WHERE id=%s AND source_version=%s", [v for c, v in zip(columns, values) if c != "id"] + [op["id"], previous_version])
                    if cur.rowcount != 1:
                        raise ValueError("源版本已变化，不能应用封存更正")
                sequence += 1
                cur.execute(f"INSERT INTO {control}change_event VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", (sequence, batch, op["table"], str(op["id"]), op["after"]["source_version"], op["operation"], json.dumps(op["before_dates"]), json.dumps(op["after_dates"]), json.dumps(op["before"], default=json_value, ensure_ascii=False), json.dumps(op["after"], default=json_value, ensure_ascii=False)))
        conn.commit()
        completed.append(db)
    return completed


def fixture(work, profile, case, batch):
    import re
    if profile != "smoke" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", batch):
        raise ValueError("fixture 仅允许 smoke 和安全批次标识")
    initial = work / ".run" / profile / "sync" / "smoke-base.json"
    if not initial.exists() or json.loads(initial.read_text())["status"] != "SUCCESS":
        raise ValueError("先完成 smoke-base 的初次同步与对账，再写入增量用例")
    directory = work / ".run" / profile / "fixtures"
    directory.mkdir(parents=True, exist_ok=True)
    sealed = directory / (batch + "-source.json")
    clients = Clients(work, profile)
    state_snapshot = None
    try:
        if sealed.exists():
            content = json.loads(sealed.read_text())
            if content["case"] != case:
                raise ValueError("同批次不能用于不同用例")
        else:
            mutations = Mutations(clients, batch)
            state_snapshot = daily(work, profile, batch, mutations) if case == "daily" else historical(work, profile, batch, mutations)
            content = {"case": case, "batch": batch, "operations": mutations.operations, "state_snapshot": str(state_snapshot.relative_to(work)) if state_snapshot else None}
            sealed.write_text(json.dumps(content, ensure_ascii=False, default=json_value, indent=2) + "\n")
        checksum = hashlib.sha256(sealed.read_bytes()).hexdigest()
        completed = commit(clients, content["operations"], batch, checksum)
    except Exception:
        clients.pg.rollback()
        clients.my.rollback()
        raise
    finally:
        clients.close()
    if content["state_snapshot"]:
        (work / ".run" / profile / "latest-fixture-state.json").write_text(json.dumps({"path": content["state_snapshot"]}) + "\n")
    result = {"status": "COMMITTED", "case": case, "batch": batch, "operations": len(content["operations"]), "sources": completed, "sealed_sha256": checksum}
    (directory / (batch + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    target = work / "reports" / profile / "fixtures"
    target.mkdir(parents=True, exist_ok=True)
    (target / (batch + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    return result
