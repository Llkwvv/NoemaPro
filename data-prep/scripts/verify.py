import datetime as dt
import gzip
import json
import hashlib
import re
from decimal import Decimal

from model import contract, PROFILES
from runtime import Runtime


class Checks:
    def __init__(self, work, profile, name):
        self.work, self.profile, self.name = work, profile, name
        self.runtime = Runtime(work, profile)
        self.items = []
        self.metadata = {}

    def value(self, name, expected, actual, sql="", source=""):
        numeric = not isinstance(actual, bool) and not isinstance(expected, bool) and isinstance(actual, (int, Decimal)) and isinstance(expected, (int, Decimal))
        self.items.append({"name": name, "expected": expected, "actual": actual, "difference": str(Decimal(str(actual)) - Decimal(str(expected))) if numeric else None, "passed": actual == expected, "sql": sql, "source": source})

    def zero(self, name, sql, db="postgres"):
        p = self.runtime.pg(sql) if db == "postgres" else self.runtime.mysql(sql)
        self.value(name, 0, int(p.stdout.strip()), sql, db)

    def save(self):
        failed = [x["name"] for x in self.items if not x["passed"]]
        report = {"status": "PASS" if not failed else "FAIL", "profile": self.profile, "check": self.name, "finished_at": dt.datetime.now(dt.timezone.utc).isoformat(), "checks": self.items, "failed": failed, **self.metadata}
        path = self.work / "reports" / self.profile / (self.name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n")
        if failed:
            raise ValueError("核验未通过：" + ",".join(failed) + "；见 " + str(path))
        return {"status": "PASS", "checks": len(self.items), "report": str(path)}


def environment(work, profile):
    c = Checks(work, profile, "environment")
    r = c.runtime
    r.bootstrap_accounts()
    sql = {
        "postgres": "CREATE SCHEMA IF NOT EXISTS prep_probe; CREATE TABLE IF NOT EXISTS prep_probe.persist(id integer PRIMARY KEY, value integer NOT NULL); INSERT INTO prep_probe.persist VALUES(1,42) ON CONFLICT(id) DO UPDATE SET value=EXCLUDED.value; SELECT value FROM prep_probe.persist WHERE id=1;",
        "mysql": "CREATE TABLE IF NOT EXISTS prep_environment_probe(id integer PRIMARY KEY,value integer NOT NULL); INSERT INTO prep_environment_probe VALUES(1,42) ON DUPLICATE KEY UPDATE value=42; SELECT value FROM prep_environment_probe WHERE id=1;",
        "hive": "CREATE DATABASE IF NOT EXISTS prep_probe; CREATE TABLE IF NOT EXISTS prep_probe.persist(id int,value int) STORED AS ORC TBLPROPERTIES('transactional'='false'); TRUNCATE TABLE prep_probe.persist; INSERT INTO prep_probe.persist VALUES(1,42); SELECT value FROM prep_probe.persist WHERE id=1;",
    }
    for name, method in [("postgres", r.pg), ("mysql", r.mysql), ("hive", r.hive)]:
        output = method(sql[name]).stdout
        c.value(name + "_write_read", True, bool(re.search(r"(^|\n)42\s*(\n|$)", output)), sql[name], name)
    r.compose("restart")
    r.compose("up", "-d", "--pull", "never", "--wait", "--wait-timeout", "600")
    for name, method, query in [("postgres", r.pg, "SELECT value FROM prep_probe.persist WHERE id=1;"), ("mysql", r.mysql, "SELECT value FROM prep_environment_probe WHERE id=1;"), ("hive", r.hive, "SELECT value FROM prep_probe.persist WHERE id=1;")]:
        output = method(query).stdout
        c.value(name + "_after_restart", True, bool(re.search(r"(^|\n)42\s*(\n|$)", output)), query, name)
    return c.save()


def source_token(work, profile):
    runtime = Runtime(work, profile)
    parts = [(work / "reports" / profile / "load.json").read_text()]
    parts += [runtime.pg("SELECT count(*),coalesce(max(id),0),coalesce(sum(source_version),0) FROM prep.change_event;").stdout,
              runtime.mysql("SELECT count(*),coalesce(max(id),0),coalesce(sum(source_version),0) FROM prep_change_event;").stdout]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def source_business(work, profile):
    c = Checks(work, profile, "source-reconciliation")
    r = c.runtime
    generation = json.loads((work / "reports" / profile / "generation.json").read_text())
    adjustments = {}
    for db, table in [("postgres", "prep.change_event"), ("mysql", "prep_change_event")]:
        sql = f"SELECT table_name,sum(CASE WHEN operation='I' THEN 1 WHEN operation='D' THEN -1 ELSE 0 END) FROM {table} GROUP BY table_name;"
        output = (r.pg(sql) if db == "postgres" else r.mysql(sql)).stdout
        for line in output.splitlines():
            name, delta = line.split('\t')
            adjustments[db + ":" + name] = int(delta)
    for t in contract():
        key = t["database"] + ":" + t["name"]
        sql = "SELECT count(*) FROM " + t["name"] + " WHERE NOT is_deleted;"
        actual = int((r.pg(sql) if t["database"] == "postgres" else r.mysql(sql)).stdout.strip())
        c.value("row_count:" + key, generation["rows_by_table"].get(key, 0) + adjustments.get(key, 0), actual, sql, t["database"])
    queries = {
        "order_line_amounts": "SELECT count(*) FROM sales.orders o JOIN (SELECT order_id,sum(original_amount) original,sum(merchant_discount) discount,sum(platform_subsidy) subsidy,sum(paid_goods_amount) goods FROM sales.order_line GROUP BY order_id) l ON o.id=l.order_id WHERE (o.original_amount,o.merchant_discount,o.platform_subsidy,o.goods_amount) IS DISTINCT FROM (l.original,l.discount,l.subsidy,l.goods);",
        "line_tax": "SELECT count(*) FROM sales.order_line WHERE net_revenue+tax_amount<>paid_goods_amount+platform_subsidy OR paid_goods_amount<>original_amount-merchant_discount-platform_subsidy;",
        "payment_grain": "SELECT count(*) FROM sales.orders o LEFT JOIN (SELECT order_id,sum(amount) amount FROM sales.payment WHERE status='success' GROUP BY order_id) p ON o.id=p.order_id WHERE (o.status IN ('pending','cancelled') AND p.amount IS NOT NULL) OR (o.status NOT IN ('pending','cancelled') AND p.amount IS DISTINCT FROM o.payable_amount);",
        "refund_distribution": "SELECT count(*) FROM sales.refund r LEFT JOIN (SELECT refund_id,sum(amount) amount FROM sales.refund_allocation GROUP BY refund_id) a ON a.refund_id=r.id WHERE r.amount IS DISTINCT FROM a.amount;",
        "refund_payment_cap": "SELECT count(*) FROM sales.payment p JOIN (SELECT payment_id,sum(amount) amount FROM sales.refund WHERE status='success' GROUP BY payment_id) r ON r.payment_id=p.id WHERE r.amount>p.amount;",
        "refund_original_order": "SELECT count(*) FROM sales.refund_allocation ra JOIN sales.refund r ON r.id=ra.refund_id JOIN sales.payment p ON p.id=r.payment_id JOIN sales.order_line l ON l.id=ra.order_line_id WHERE l.order_id<>p.order_id;",
        "shipment_line_quantity": "SELECT count(*) FROM sales.order_line l JOIN sales.orders o ON o.id=l.order_id LEFT JOIN (SELECT order_line_id,sum(quantity) quantity FROM sales.batch_allocation GROUP BY order_line_id) a ON a.order_line_id=l.id WHERE EXISTS(SELECT 1 FROM sales.shipment s WHERE s.order_id=o.id) AND l.quantity IS DISTINCT FROM a.quantity;",
        "batch_cost": "SELECT count(*) FROM sales.batch_allocation a JOIN inventory.batch b ON b.id=a.batch_id WHERE a.cost_net<>round(a.quantity*b.unit_cost_net,2) OR a.cost_gross<>round(a.quantity*b.unit_cost_gross,2);",
        "expired_shipments": "SELECT count(*) FROM sales.batch_allocation a JOIN inventory.batch b ON b.id=a.batch_id WHERE b.expires_on IS NOT NULL AND a.business_date>=b.expires_on;",
        "food_shelf_life": "SELECT count(*) FROM inventory.batch b JOIN core.product p ON p.id=b.product_id WHERE p.shelf_life_days IS NOT NULL AND b.expires_on<>b.produced_on+p.shelf_life_days;",
        "customer_binding_not_before_join": "SELECT count(*) FROM core.customer_binding b JOIN core.customer c ON c.id=b.customer_id WHERE b.valid_from<c.joined_on;",
        "return_original_quantity": "SELECT count(*) FROM sales.batch_allocation a JOIN (SELECT batch_allocation_id,sum(quantity) q FROM sales.return_inspection GROUP BY batch_allocation_id) r ON r.batch_allocation_id=a.id WHERE r.q>a.quantity;",
        "return_restock_eligibility": "SELECT count(*) FROM sales.return_inspection r JOIN sales.batch_allocation a ON a.id=r.batch_allocation_id JOIN inventory.batch b ON b.id=a.batch_id WHERE r.result='restock' AND b.expires_on IS NOT NULL AND r.business_date>=b.expires_on;",
        "negative_physical_balance": "WITH ev AS (SELECT location_id,batch_id,as_of::timestamp at time zone 'Asia/Shanghai' ts,0 seq,quantity delta FROM inventory.opening UNION ALL SELECT location_id,batch_id,occurred_at,id,quantity_delta FROM inventory.movement), running AS (SELECT sum(delta) OVER(PARTITION BY location_id,batch_id ORDER BY ts,seq ROWS UNBOUNDED PRECEDING) q FROM ev) SELECT count(*) FROM running WHERE q<0;",
        "transfer_conservation": "SELECT count(*) FROM inventory.transfer_line WHERE sent_quantity<received_quantity+difference_quantity OR (received_at IS NOT NULL AND received_quantity<=0);",
        "sale_movement_matches_allocation": "SELECT count(*) FROM sales.batch_allocation a LEFT JOIN (SELECT batch_allocation_id,-sum(quantity_delta) q FROM inventory.movement WHERE kind='sale' GROUP BY batch_allocation_id) m ON m.batch_allocation_id=a.id WHERE a.quantity IS DISTINCT FROM m.q;",
        "reservation_nonnegative": "WITH b AS (SELECT sum(quantity_delta) OVER(PARTITION BY location_id,batch_id ORDER BY occurred_at,id ROWS UNBOUNDED PRECEDING) q FROM inventory.reservation_event) SELECT count(*) FROM b WHERE q<0;",
        "cancelled_no_shipment": "SELECT count(*) FROM sales.shipment s JOIN sales.orders o ON o.id=s.order_id WHERE o.status IN ('cancelled','pending');",
    }
    for name, sql in queries.items():
        c.zero(name, sql)
    for table in ("inventory.purchase_order", "inventory.purchase_line", "inventory.receipt", "sales.return_inspection", "inventory.reservation_event"):
        sql = "SELECT count(*) FROM " + table + ";"
        c.value("required_coverage:" + table, True, int(r.pg(sql).stdout.strip()) > 0, sql, "postgres")
    sql = "SELECT count(*) FROM (SELECT order_line_id FROM sales.batch_allocation GROUP BY order_line_id HAVING count(DISTINCT batch_id)>1) x;"
    c.value("required_coverage:multi_batch_shipment", True, int(r.pg(sql).stdout.strip()) > 0, sql, "postgres")
    hr = {
        "assignment_overlap": "SELECT count(*) FROM assignment a JOIN assignment b ON a.employee_id=b.employee_id AND a.id<b.id AND a.valid_from<b.valid_to AND b.valid_from<a.valid_to;",
        "assignment_employment_bounds": "SELECT count(*) FROM assignment a JOIN employee e ON e.id=a.employee_id WHERE a.valid_from<e.hired_on OR a.valid_to>e.left_on;",
        "offer_join": "SELECT count(*) FROM offer o JOIN employee e ON e.id=o.employee_id WHERE o.status='joined' AND o.joined_on<>e.hired_on;",
        "payroll_assignment": "SELECT count(*) FROM payroll_cost p JOIN assignment a ON a.id=p.assignment_id WHERE p.employee_id<>a.employee_id OR p.organization_id<>a.organization_id OR a.valid_from>=DATE_ADD(p.expense_month,INTERVAL 1 MONTH) OR a.valid_to<=p.expense_month;",
        "attendance_shift": "SELECT count(*) FROM attendance a JOIN shift s ON s.id=a.shift_id WHERE a.worked_hours<0 OR a.clock_out<a.clock_in OR a.worked_hours>s.planned_hours;",
    }
    for name, sql in hr.items():
        c.zero(name, sql, "mysql")
    pg_sql = "SELECT hr_cost_key,amount_net,organization_id,expense_month FROM cost.expense WHERE is_reference_only AND NOT is_deleted ORDER BY hr_cost_key;"
    my_sql = "SELECT cost_key,amount,organization_id,expense_month FROM payroll_cost WHERE NOT is_deleted ORDER BY cost_key;"
    def vector(text):
        return [(a, Decimal(b).quantize(Decimal('0.01')), int(c), d) for a, b, c, d in (line.split('\t') for line in text.splitlines())]
    pg_values, my_values = vector(r.pg(pg_sql).stdout), vector(r.mysql(my_sql).stdout)
    c.value("cross_db_payroll_references", hashlib.sha256(repr(my_values).encode()).hexdigest(), hashlib.sha256(repr(pg_values).encode()).hexdigest(), "MySQL：" + my_sql + "\nPostgreSQL：" + pg_sql, "跨业务库")
    p = PROFILES[profile]
    count_sql = f"SELECT count(*) FROM sales.orders WHERE business_date>='{p['start']}' AND business_date<'{p['end_exclusive']}';"
    expected_orders = p.get("expected_orders", (dt.date.fromisoformat(p["end_exclusive"]) - dt.date.fromisoformat(p["start"])).days * (p["stores"] * p.get("store_orders_per_day", 0) + p.get("ecommerce_orders_per_day", 0)))
    c.value("main_period_orders", expected_orders, int(r.pg(count_sql).stdout.strip()), count_sql, "postgres")
    for table in ("core.organization_history", "core.product_history"):
        natural = "organization_id" if "organization" in table else "product_id"
        c.zero("scd_overlap:" + table, f"SELECT count(*) FROM {table} a JOIN {table} b ON a.{natural}=b.{natural} AND a.id<b.id AND a.valid_from<b.valid_to AND b.valid_from<a.valid_to;")
    if profile == "full":
        sql = f"SELECT count(DISTINCT business_date) FROM sales.orders WHERE business_date>='{p['start']}' AND business_date<'{p['end_exclusive']}';"
        c.value('main_period_business_days', 730, int(r.pg(sql).stdout.strip()), sql, 'postgres')
        sql = "SELECT count(*) FROM (SELECT o.channel_id,count(*) n FROM sales.orders o JOIN core.channel ch ON ch.id=o.channel_id WHERE ch.kind='store' AND o.business_date>='2024-11-01' AND o.business_date<'2026-11-01' GROUP BY o.channel_id HAVING count(*)=146000) x;"
        c.value('stores_at_expected_volume', 30, int(r.pg(sql).stdout.strip()), sql, 'postgres')
        for month, cost in [("2026-05-01", Decimal("6000000.00")), ("2026-06-01", Decimal("6600000.00"))]:
            sql = f"SELECT sum(amount) FROM payroll_cost WHERE expense_month='{month}';"
            c.value("hr_cost:" + month, cost, Decimal(r.mysql(sql).stdout.strip()), sql, "mysql")
            sql = f"SELECT count(*) FROM employee WHERE hired_on<=LAST_DAY('{month}') AND left_on>LAST_DAY('{month}');"
            c.value("hr_month_end_headcount:" + month, 600, int(r.mysql(sql).stdout.strip()), sql, "mysql")
        for name, where, target in [("total_bonus_growth", "", Decimal(600000)), ("department_bonus_growth", " AND organization_id=2", Decimal(450000))]:
            sql = "SELECT sum(CASE WHEN expense_month='2026-06-01' THEN amount ELSE -amount END) FROM payroll_cost WHERE component='bonus' AND expense_month IN ('2026-05-01','2026-06-01')" + where + ";"
            c.value(name, target, Decimal(r.mysql(sql).stdout.strip()), sql, "mysql")
        sql = "SELECT to_char(p.paid_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM'),sum(p.amount) FROM sales.payment p JOIN sales.orders o ON o.id=p.order_id JOIN core.channel ch ON ch.id=o.channel_id WHERE p.status='success' AND ch.kind<>'store' AND p.business_date>='2026-05-01' AND p.business_date<'2026-07-01' GROUP BY 1 ORDER BY 1;"
        values = [Decimal(line.split('\t')[1]) for line in r.pg(sql).stdout.splitlines()]
        c.value("ecommerce_may_to_june_decline", True, len(values) == 2 and values[1] < values[0], sql, "postgres")
        sql = "SELECT ch.code,to_char(p.paid_at AT TIME ZONE 'Asia/Shanghai','YYYY-MM'),sum(p.amount) FROM sales.payment p JOIN sales.orders o ON o.id=p.order_id JOIN core.channel ch ON ch.id=o.channel_id WHERE p.status='success' AND ch.kind<>'store' AND p.business_date>='2026-05-01' AND p.business_date<'2026-07-01' GROUP BY 1,2 ORDER BY 1,2;"
        channels = {}
        for line in r.pg(sql).stdout.splitlines():
            channel, month, amount = line.split('\t')
            channels.setdefault(channel, {})[month] = Decimal(amount)
        total_change = values[1] - values[0]
        c.metadata['ecommerce_comparison'] = {'sql': sql, 'may_paid': values[0], 'june_paid': values[1], 'change': total_change,
            'change_rate': total_change / values[0], 'channels': {k: {**v, 'change': v['2026-06'] - v['2026-05'], 'decline_contribution': (v['2026-06'] - v['2026-05']) / total_change} for k, v in channels.items()}}
    c.metadata["source_version_token"] = source_token(work, profile)
    return c.save()


def business(work, profile):
    source = work / "reports" / profile / "source-reconciliation.json"
    token = source_token(work, profile)
    cached = json.loads(source.read_text()) if source.exists() else {}
    if cached.get("status") != "PASS" or cached.get("source_version_token") != token:
        source_business(work, profile)
        cached = json.loads(source.read_text())
    c = Checks(work, profile, "reconciliation")
    c.items = cached["checks"]
    c.metadata["source_version_token"] = token
    c.metadata["source_checks_reused_from"] = str(source)
    from warehouse import verify_layers
    verify_layers(work, profile, c)
    return c.save()


def access(work, profile):
    import psycopg
    import pymysql
    from warehouse import hive_connection, run_hql
    c = Checks(work, profile, "access")
    r = c.runtime
    settings = json.loads((work / "reports" / profile / "connections.json").read_text())
    pg = psycopg.connect(host="127.0.0.1", port=settings["sales"]["port"], dbname="sales_ops", user="dev_readonly", password=r.password("sales-reader"))
    try:
        with pg.cursor() as cursor:
            cursor.execute("SELECT current_user,count(*) FROM core.enterprise")
            identity, count = cursor.fetchone()
            c.value("postgres_reader_identity", "dev_readonly", identity)
            c.value("postgres_reader_select", True, count > 0, "SELECT count(*) FROM core.enterprise", "127.0.0.1:" + str(settings["sales"]["port"]))
            denied = False
            try:
                cursor.execute("INSERT INTO core.enterprise SELECT * FROM core.enterprise WHERE false")
            except psycopg.errors.InsufficientPrivilege:
                denied = True
            pg.rollback()
            c.value("postgres_insert_rejected", True, denied, "INSERT INTO core.enterprise SELECT * FROM core.enterprise WHERE false", "开发身份")
    finally:
        pg.close()
    my = pymysql.connect(host="127.0.0.1", port=settings["hr"]["port"], database="hr_ops", user="dev_readonly", password=r.password("hr-reader"))
    try:
        with my.cursor() as cursor:
            cursor.execute("SELECT current_user(),(SELECT count(*) FROM organization)")
            identity, count = cursor.fetchone()
            c.value("mysql_reader_identity", True, identity.startswith("dev_readonly@"))
            c.value("mysql_reader_select", True, count > 0, "SELECT count(*) FROM organization", "127.0.0.1:" + str(settings["hr"]["port"]))
            denied = False
            try:
                cursor.execute("INSERT INTO organization SELECT * FROM organization WHERE false")
            except pymysql.err.OperationalError as error:
                denied = error.args[0] == 1142
            my.rollback()
            c.value("mysql_insert_rejected", True, denied, "INSERT INTO organization SELECT * FROM organization WHERE false", "开发身份")
    finally:
        my.close()
    conn = hive_connection(work, profile, "dev_readonly")
    try:
        identity = run_hql(conn, "SELECT current_user()")[0][0]
        count = run_hql(conn, "SELECT count(*) FROM ads.retail_day")[0][0]
        c.value("hive_reader_identity", "dev_readonly", identity)
        c.value("hive_reader_select", True, count > 0, "SELECT count(*) FROM ads.retail_day", "127.0.0.1:" + str(settings["hive"]["port"]))
        denied = False
        sql = "INSERT INTO ads.retail_day PARTITION(dt='2999-01-01') SELECT channel_id,payment_amount,refund_amount,cash_net_amount,net_revenue,sales_cost_net,direct_expense_net,warehouse_batch,warehouse_version FROM ads.retail_day WHERE false"
        try:
            run_hql(conn, sql)
        except Exception as error:
            denied = "Permission denied" in str(error) and "INSERT" in str(error)
        c.value("hive_insert_rejected", True, denied, sql, "开发身份")
        if not denied:
            admin = hive_connection(work, profile)
            try:
                run_hql(admin, "ALTER TABLE ads.retail_day DROP IF EXISTS PARTITION(dt='2999-01-01')")
            finally:
                admin.close()
    finally:
        conn.close()
    denied = False
    try:
        invalid = hive_connection(work, profile, "dev_readonly", wrong_password=True)
        invalid.close()
    except Exception as error:
        text = str(error).lower()
        denied = "invalid credentials" in text or ("bad status: 3" in text and "validating the login" in text)
    c.value("hive_wrong_password_rejected", True, denied, source="Hive CUSTOM 认证")
    return c.save()


def extraction(work, profile):
    """增量提取改动的只读回归；临时快照不登记到数仓。"""
    if profile != 'smoke':
        raise ValueError('此小规模回归仅用于smoke')
    import shutil
    import pyarrow.orc as orc
    from warehouse import extract
    c = Checks(work, profile, 'extraction-regression')
    batch = 'smoke-extract-regression-' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    root = c.runtime.directory / 'warehouse/releases' / batch
    sql = "SELECT min(id),count(*),sum(amount) FROM sales.refund WHERE business_date='2026-06-02' AND NOT is_deleted;"
    try:
        selected, count, amount = c.runtime.pg(sql).stdout.strip().split('\t')
        selected, count, amount = int(selected), int(count), Decimal(amount)
        manifest = extract(work, profile, batch, {'2026-06-02'}, {'postgres:sales.refund': {selected}})
        name = 'sales_sales_refund'
        rows = []
        for path in (root / 'dwd' / name / 'dt=2026-06-02').glob('*.orc'):
            rows.extend(orc.ORCFile(path).read().to_pylist())
        with gzip.open(root / 'ods' / name / 'rows.jsonl.gz', 'rt') as f:
            raw = [json.loads(line) for line in f]
        c.value('typed_refund_rows', count, len(rows), sql, '源表 → 未登记ORC')
        c.value('typed_refund_amount', amount, sum((x['amount'] for x in rows), Decimal(0)), sql, '源表 → 未登记ORC')
        c.value('ods_changed_key_only', ['postgres:sales.refund:' + str(selected)], [x['business_key'] for x in raw])
        c.value('affected_dates', ['2026-06-02'], manifest['affected_dates'])
        c.metadata.update(source_version_token=manifest['source_version_token'], extract_manifest_sha256=hashlib.sha256((root / 'extract-manifest.json').read_bytes()).hexdigest())
        return c.save()
    finally:
        if root.exists():
            shutil.rmtree(root)
