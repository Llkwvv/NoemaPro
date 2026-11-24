import collections
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import json
import os
from pathlib import Path
import uuid

from database import Clients
from model import contract, DIMENSIONS, warehouse_name, PROFILES
from runtime import Runtime


def json_value(value):
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def hive_connection(work, profile, user="prep_admin", *, wrong_password=False):
    from pyhive import hive
    runtime = Runtime(work, profile)
    info = json.loads((work / "reports" / profile / "connections.json").read_text())["hive"]
    name = {"prep_admin": "hive-admin", "prep_loader": "hive-loader", "dev_readonly": "hive-reader"}[user]
    password = "deliberately-invalid-noema-test" if wrong_password else runtime.password(name)
    conn = hive.Connection(host="127.0.0.1", port=info["port"], username=user, password=password, auth="CUSTOM", database="default")
    if user == "prep_admin":
        with conn.cursor() as cursor:
            cursor.execute("SET ROLE admin")
    return conn


def batches(clients, database, sql):
    if database == "postgres":
        from psycopg.rows import dict_row
        cursor = clients.pg.cursor(name="extract_" + uuid.uuid4().hex, row_factory=dict_row)
    else:
        import pymysql.cursors
        cursor = clients.my.cursor(pymysql.cursors.SSDictCursor)
    try:
        cursor.execute(sql)
        while rows := cursor.fetchmany(10000):
            yield rows
    finally:
        cursor.close()


def small(clients, db, table):
    q = '"' if db == "postgres" else '`'
    name = '.'.join(q + n + q for n in table.split('.'))
    return [r for group in batches(clients, db, f"SELECT * FROM {name}") for r in group]


def extraction_sql(t, start):
    name, db = t["name"], t["database"]
    quote = '"' if db == "postgres" else '`'
    quoted = '.'.join(quote + p + quote for p in name.split('.'))
    fields = {c["name"] for c in t["columns"]}
    date = next(("t." + c for c in ("business_date", "expense_month", "effective_on", "as_of", "opened_on", "hired_on", "start_on", "valid_from", "joined_on") if c in fields), None)
    if date is None:
        timestamp = next((c for c in ("created_at", "ordered_at", "received_at", "occurred_at", "starts_at", "counted_at") if c in fields), None)
        if timestamp:
            date = f"CAST(t.{timestamp} AT TIME ZONE 'Asia/Shanghai' AS date)" if db == "postgres" else f"DATE(t.{timestamp}+INTERVAL 8 HOUR)"
        else:
            date = f"CAST('{start}' AS date)"
    organization = "t.organization_id" if "organization_id" in fields else "NULL"
    product = "t.product_id" if "product_id" in fields else "NULL"
    join = ""
    if db == "postgres":
        if name in ("sales.orders", "sales.order_line", "sales.payment", "sales.shipment", "sales.order_status_event", "sales.refund", "sales.refund_allocation"):
            if name == "sales.orders":
                order = "t"
            elif name in ("sales.order_line", "sales.payment", "sales.shipment", "sales.order_status_event"):
                join += " JOIN sales.orders o ON o.id=t.order_id"
                order = "o"
            elif name == "sales.refund":
                join += " JOIN sales.payment p ON p.id=t.payment_id JOIN sales.orders o ON o.id=p.order_id"
                order = "o"
            else:
                join += " JOIN sales.refund r ON r.id=t.refund_id JOIN sales.payment p ON p.id=r.payment_id JOIN sales.orders o ON o.id=p.order_id LEFT JOIN sales.order_line l ON l.id=t.order_line_id"
                order, product, date = "o", "l.product_id", "r.business_date"
            join += f" JOIN core.channel ch ON ch.id={order}.channel_id"
            organization = "ch.organization_id"
            if name == "sales.order_line":
                date = "o.business_date"
        elif "location_id" in fields:
            join += " JOIN core.location loc ON loc.id=t.location_id"
            organization = "loc.organization_id"
            if "batch_id" in fields:
                join += " JOIN inventory.batch b ON b.id=t.batch_id"
                product = "b.product_id"
            elif name == "sales.return_inspection":
                join += " JOIN sales.batch_allocation a ON a.id=t.batch_allocation_id JOIN inventory.batch b ON b.id=a.batch_id"
                product = "b.product_id"
        elif name == "inventory.purchase_line":
            join += " JOIN inventory.purchase_order po ON po.id=t.purchase_order_id"
            date, organization = "CAST(po.ordered_at AT TIME ZONE 'Asia/Shanghai' AS date)", "10"
        elif name in ("inventory.purchase_order", "inventory.batch"):
            organization = "10"
        elif name == "inventory.transfer_line":
            join += " JOIN inventory.transfer tr ON tr.id=t.transfer_id JOIN inventory.batch b ON b.id=t.batch_id JOIN core.location loc ON loc.id=tr.from_location_id"
            product, organization, date = "b.product_id", "loc.organization_id", "CAST(tr.sent_at AT TIME ZONE 'Asia/Shanghai' AS date)"
        elif name == "inventory.transfer":
            join += " JOIN core.location loc ON loc.id=t.from_location_id"
            organization, date = "loc.organization_id", "CAST(t.sent_at AT TIME ZONE 'Asia/Shanghai' AS date)"
    else:
        if name == "payroll_cost":
            join += " JOIN assignment a ON a.id=t.assignment_id"
            # 费用按月分区，历史归属按该费用分项实际覆盖的任职起点匹配。
        elif name in ("attendance", "leave_request", "overtime"):
            join += " JOIN `shift` sh ON sh.id=t.shift_id JOIN assignment a ON a.id=sh.assignment_id"
            organization, date = "a.organization_id", "sh.business_date"
        elif name == "shift":
            join += " JOIN assignment a ON a.id=t.assignment_id"
            organization = "a.organization_id"
        elif name == "employment_event":
            join += " JOIN assignment a ON a.id=t.assignment_id"
            organization = "a.organization_id"
        elif name in ("recruitment_event", "offer"):
            join += " JOIN requisition req ON req.id=t.requisition_id"
            organization = "req.organization_id"
            if name == "offer":
                date = "COALESCE(t.joined_on,t.offered_on)"
        elif name == "performance_result":
            date = "LEAST(DATE_SUB(period.end_on,INTERVAL 1 DAY),DATE_SUB(e.left_on,INTERVAL 1 DAY))"
            join += f" JOIN performance_period period ON period.id=t.period_id JOIN employee e ON e.id=t.employee_id LEFT JOIN assignment a ON a.employee_id=t.employee_id AND a.valid_from<={date} AND a.valid_to>{date}"
            organization = "a.organization_id"
    if db == "mysql" and name in ("organization", "position", "employee", "candidate"):
        date = f"CAST('{start}' AS date)"
    match_date = "GREATEST(t.expense_month,a.valid_from)" if db == "mysql" and name == "payroll_cost" else date
    return f"SELECT t.*, {date} AS __date, {match_date} AS __match_date, {organization} AS __org, {product} AS __product FROM {quoted} t{join}"


def arrow_schema(t, dimension=False):
    import pyarrow as pa
    fields = []
    if dimension:
        fields.append(pa.field("warehouse_key", pa.string()))
    for c in t["columns"]:
        kind = c["type"]
        if kind.startswith("decimal"):
            precision, scale = map(int, kind[kind.index('(') + 1:-1].split(','))
            typ = pa.decimal128(precision, scale)
        else:
            typ = {"bigint": pa.int64(), "integer": pa.int32(), "boolean": pa.bool_(), "date": pa.date32(), "timestamp": pa.timestamp("us")}.get(kind, pa.string())
        fields.append(pa.field(c["name"], typ))
    fields += [pa.field("warehouse_batch", pa.string()), pa.field("warehouse_version", pa.string())]
    if not dimension:
        fields += [pa.field("organization_history_key", pa.string()), pa.field("product_history_key", pa.string())]
    return pa.schema(fields)


def history_key(table, row):
    return "synthetic-noema|" + table + "|" + str(row["id"]) + "|" + str(row.get("valid_from", ""))


def history_lookup(rows, natural, table):
    result = collections.defaultdict(list)
    for row in rows:
        if not row["is_deleted"]:
            result[row[natural]].append((row["valid_from"], row["valid_to"], history_key(table, row)))
    return result


def run_hql(conn, sql):
    with conn.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall() if cursor.description else []


def register(work, profile, manifest):
    batch = manifest["batch"]
    conn = hive_connection(work, profile)
    try:
        for t in contract():
            name = warehouse_name(t)
            base = f"file:///opt/hive/data/warehouse/releases/{batch}"
            run_hql(conn, f"ALTER TABLE ods.{name} ADD IF NOT EXISTS PARTITION(source_system='synthetic-noema',batch_id='{batch}') LOCATION '{base}/ods/{name}'")
        for name, info in manifest["partitions"].items():
            path = "file:///opt/hive/data/warehouse/" + info["root"]
            if info["layer"] == "dim":
                run_hql(conn, f"ALTER TABLE dim.{name} SET LOCATION '{path}'")
            else:
                clauses = " ".join(f"PARTITION(dt='{day}') LOCATION '{path}/dt={day}'" for day in info["dates"])
                if clauses:
                    run_hql(conn, f"ALTER TABLE dwd.{name} ADD IF NOT EXISTS " + clauses)
                if manifest["affected_dates"] is not None:
                    for day in info["dates"]:
                        run_hql(conn, f"ALTER TABLE dwd.{name} PARTITION(dt='{day}') SET LOCATION '{path}/dt={day}'")
        # Calendar 的边界是已观察期间；期初与费用归属月另在各自事实保留。
        import pyarrow as pa
        import pyarrow.orc as orc
        directory = Runtime(work, profile).directory / "warehouse/calendar"
        directory.mkdir(parents=True, exist_ok=True)
        begin = dt.date.fromisoformat(PROFILES[profile]["start"])
        end = dt.date.fromisoformat(PROFILES[profile]["end_exclusive"])
        coverage = directory / ".coverage.json"
        if coverage.exists():
            end = max(end, dt.date.fromisoformat(json.loads(coverage.read_text())["end_exclusive"]))
        if manifest["affected_dates"]:
            end = max(end, dt.date.fromisoformat(max(manifest["affected_dates"])) + dt.timedelta(days=1))
        rows = [{"calendar_date": begin + dt.timedelta(days=n)} for n in range((end - begin).days)]
        path = directory / "calendar.orc"
        orc.write_table(pa.Table.from_pylist(rows, schema=pa.schema([pa.field("calendar_date", pa.date32())])), path)
        directory.chmod(0o2770)
        path.chmod(0o660)
        coverage.write_text(json.dumps({"start": begin.isoformat(), "end_exclusive": end.isoformat()}) + "\n")
        coverage.chmod(0o660)
        run_hql(conn, "CREATE EXTERNAL TABLE IF NOT EXISTS dim.calendar(calendar_date date) STORED AS ORC LOCATION 'file:///opt/hive/data/warehouse/calendar'")
    finally:
        conn.close()


def summary_queries(batch, dates=None):
    # 聚合先在各自事实粒度完成，再连接支付/退款/成本/费用，避免事实扇出。
    daily = "" if dates is None else " WHERE x.dt IN (" + ','.join("'" + x + "'" for x in sorted(dates)) + ")"
    month_dates = sorted({x[:7] + "-01" for x in dates}) if dates else []
    monthly = "" if dates is None else " WHERE x.dt IN (" + ','.join("'" + x + "'" for x in month_dates) + ")"
    suffix = f",'{batch}' warehouse_batch,'{batch}' warehouse_version,dt"
    queries = {}
    queries["dws.sales_day"] = """INSERT OVERWRITE TABLE dws.sales_day PARTITION(dt)
      SELECT channel_id,location_id,order_count,original_amount,merchant_discount,platform_subsidy,paid_goods_amount,net_revenue,tax_amount""" + suffix + """ FROM (
      SELECT o.channel_id,o.location_id,count(DISTINCT o.id) order_count,sum(l.original_amount) original_amount,sum(l.merchant_discount) merchant_discount,sum(l.platform_subsidy) platform_subsidy,sum(l.paid_goods_amount) paid_goods_amount,
      sum(CASE WHEN sh.order_id IS NOT NULL THEN l.net_revenue ELSE 0 END) net_revenue,sum(CASE WHEN sh.order_id IS NOT NULL THEN l.tax_amount ELSE 0 END) tax_amount,cast(o.business_date as string) dt
      FROM dwd.sales_sales_orders o JOIN dwd.sales_sales_order_line l ON l.order_id=o.id LEFT JOIN (SELECT DISTINCT order_id FROM dwd.sales_sales_shipment) sh ON sh.order_id=o.id
      GROUP BY o.channel_id,o.location_id,o.business_date) x""" + daily
    queries["dws.payment_day"] = """INSERT OVERWRITE TABLE dws.payment_day PARTITION(dt)
      SELECT channel_id,paid_order_count,payment_amount""" + suffix + """ FROM (
      SELECT o.channel_id,count(DISTINCT p.order_id) paid_order_count,sum(p.amount) payment_amount,cast(p.business_date as string) dt
      FROM dwd.sales_sales_payment p JOIN dwd.sales_sales_orders o ON o.id=p.order_id WHERE p.status='success' GROUP BY o.channel_id,p.business_date) x""" + daily
    queries["dws.refund_day"] = """INSERT OVERWRITE TABLE dws.refund_day PARTITION(dt)
      SELECT channel_id,refund_amount,original_order_month""" + suffix + """ FROM (
      SELECT o.channel_id,sum(r.amount) refund_amount,substr(cast(o.business_date as string),1,7) original_order_month,cast(r.business_date as string) dt
      FROM dwd.sales_sales_refund r JOIN dwd.sales_sales_payment p ON p.id=r.payment_id JOIN dwd.sales_sales_orders o ON o.id=p.order_id WHERE r.status='success'
      GROUP BY o.channel_id,substr(cast(o.business_date as string),1,7),r.business_date) x""" + daily
    queries["dws.inventory_day"] = """INSERT OVERWRITE TABLE dws.inventory_day PARTITION(dt)
      SELECT location_id,batch_id,closing_quantity-movement_quantity opening_quantity,movement_quantity,closing_quantity,reserved_quantity,in_transit_quantity""" + suffix + """ FROM (
      SELECT location_id,batch_id,movement_quantity,
      sum(opening_delta+movement_quantity) OVER(PARTITION BY location_id,batch_id ORDER BY dt ROWS UNBOUNDED PRECEDING) closing_quantity,
      sum(reservation_delta) OVER(PARTITION BY location_id,batch_id ORDER BY dt ROWS UNBOUNDED PRECEDING) reserved_quantity,
      sum(transit_delta) OVER(PARTITION BY location_id,batch_id ORDER BY dt ROWS UNBOUNDED PRECEDING) in_transit_quantity,dt FROM (
      SELECT location_id,batch_id,sum(opening_delta) opening_delta,sum(movement_delta) movement_quantity,sum(reservation_delta) reservation_delta,sum(transit_delta) transit_delta,dt FROM (
      SELECT location_id,batch_id,quantity opening_delta,cast(0 as decimal(18,4)) movement_delta,cast(0 as decimal(18,4)) reservation_delta,cast(0 as decimal(18,4)) transit_delta,cast(as_of as string) dt FROM dwd.sales_inventory_opening
      UNION ALL SELECT location_id,batch_id,0,quantity_delta,0,0,cast(business_date as string) FROM dwd.sales_inventory_movement
      UNION ALL SELECT location_id,batch_id,0,0,quantity_delta,0,cast(business_date as string) FROM dwd.sales_inventory_reservation_event
      UNION ALL SELECT tr.from_location_id,l.batch_id,0,0,0,l.sent_quantity,substr(cast(tr.sent_at+interval '8' hour as string),1,10) FROM dwd.sales_inventory_transfer_line l JOIN dwd.sales_inventory_transfer tr ON tr.id=l.transfer_id
      UNION ALL SELECT tr.from_location_id,l.batch_id,0,0,0,-l.received_quantity-l.difference_quantity,substr(cast(l.received_at+interval '8' hour as string),1,10) FROM dwd.sales_inventory_transfer_line l JOIN dwd.sales_inventory_transfer tr ON tr.id=l.transfer_id WHERE l.received_at IS NOT NULL
      ) e GROUP BY location_id,batch_id,dt) daily) x""" + daily
    queries["dws.hr_month"] = """INSERT OVERWRITE TABLE dws.hr_month PARTITION(dt)
      SELECT organization_code,month_end_headcount,average_headcount,fixed_cost,bonus_cost,employer_cost,total_cost""" + suffix + """ FROM (
      SELECT org.code organization_code,h.month_end_headcount,h.average_headcount,coalesce(c.fixed_cost,0) fixed_cost,coalesce(c.bonus_cost,0) bonus_cost,coalesce(c.employer_cost,0) employer_cost,coalesce(c.total_cost,0) total_cost,coalesce(h.dt,c.dt) dt
      FROM (
       SELECT organization_id,cast(sum(CASE WHEN day=last_day(day) THEN headcount ELSE 0 END) as bigint) month_end_headcount,cast(sum(headcount)/dayofmonth(last_day(max(day))) as decimal(18,6)) average_headcount,concat(substr(cast(day as string),1,7),'-01') dt FROM (
        SELECT a.organization_id,cal.calendar_date day,count(DISTINCT e.id) headcount FROM dim.calendar cal
        JOIN dwd.hr_employee e ON e.hired_on<=cal.calendar_date AND e.left_on>cal.calendar_date
        JOIN dim.hr_assignment a ON a.employee_id=e.id AND a.valid_from<=cal.calendar_date AND a.valid_to>cal.calendar_date
        GROUP BY a.organization_id,cal.calendar_date) hc GROUP BY organization_id,concat(substr(cast(day as string),1,7),'-01')
      ) h FULL OUTER JOIN (
       SELECT organization_id,sum(CASE WHEN component='fixed' THEN amount ELSE 0 END) fixed_cost,sum(CASE WHEN component='bonus' THEN amount ELSE 0 END) bonus_cost,sum(CASE WHEN component='employer' THEN amount ELSE 0 END) employer_cost,sum(amount) total_cost,cast(expense_month as string) dt FROM dwd.hr_payroll_cost GROUP BY organization_id,expense_month
      ) c ON h.organization_id=c.organization_id AND h.dt=c.dt
      JOIN dwd.hr_organization org ON org.id=coalesce(h.organization_id,c.organization_id)) x""" + monthly
    queries["ads.retail_day"] = """INSERT OVERWRITE TABLE ads.retail_day PARTITION(dt)
      SELECT channel_id,payment_amount,refund_amount,payment_amount-refund_amount cash_net_amount,net_revenue,sales_cost_net,direct_expense_net""" + suffix + """ FROM (
      SELECT channel_id,sum(payment_amount) payment_amount,sum(refund_amount) refund_amount,sum(net_revenue) net_revenue,sum(sales_cost_net) sales_cost_net,sum(direct_expense_net) direct_expense_net,dt FROM (
       SELECT channel_id,payment_amount,cast(0 as decimal(18,2)) refund_amount,cast(0 as decimal(18,2)) net_revenue,cast(0 as decimal(18,2)) sales_cost_net,cast(0 as decimal(18,2)) direct_expense_net,dt FROM dws.payment_day
       UNION ALL SELECT channel_id,0,refund_amount,0,0,0,dt FROM dws.refund_day
       UNION ALL SELECT channel_id,0,0,net_revenue,0,0,dt FROM dws.sales_day
       UNION ALL SELECT o.channel_id,0,0,0,sum(a.cost_net),0,cast(a.business_date as string) FROM dwd.sales_sales_batch_allocation a JOIN dwd.sales_sales_order_line l ON l.id=a.order_line_id JOIN dwd.sales_sales_orders o ON o.id=l.order_id GROUP BY o.channel_id,a.business_date
       UNION ALL SELECT o.channel_id,0,0,0,-sum(round(r.quantity*b.unit_cost_net,2)),0,cast(r.business_date as string) FROM dwd.sales_sales_return_inspection r JOIN dwd.sales_sales_batch_allocation a ON a.id=r.batch_allocation_id JOIN dwd.sales_inventory_batch b ON b.id=a.batch_id JOIN dwd.sales_sales_order_line l ON l.id=a.order_line_id JOIN dwd.sales_sales_orders o ON o.id=l.order_id WHERE r.result='restock' GROUP BY o.channel_id,r.business_date
       UNION ALL SELECT channel_id,0,0,0,0,sum(amount_net),cast(expense_month as string) FROM dwd.sales_cost_expense WHERE NOT is_reference_only AND channel_id IS NOT NULL GROUP BY channel_id,expense_month
      ) facts GROUP BY channel_id,dt) x""" + daily
    queries["ads.hr_month"] = "INSERT OVERWRITE TABLE ads.hr_month PARTITION(dt) SELECT organization_code,month_end_headcount,average_headcount,fixed_cost,bonus_cost,employer_cost,total_cost" + suffix + " FROM dws.hr_month x" + monthly
    return queries


def aggregate(work, profile, batch, dates=None):
    if dates is not None and not dates:
        return
    conn = hive_connection(work, profile)
    queries = summary_queries(batch, dates)
    report = work / "reports" / profile / "hql"
    report.mkdir(parents=True, exist_ok=True)
    progress_file = work / ".run" / profile / "sync" / (batch + "-aggregate.json")
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else {}
    try:
        for option in ["SET hive.exec.dynamic.partition=true", "SET hive.exec.dynamic.partition.mode=nonstrict", "SET hive.exec.max.dynamic.partitions=10000", "SET hive.exec.max.dynamic.partitions.pernode=10000", "SET hive.optimize.sort.dynamic.partition.threshold=1"]:
            run_hql(conn, option)
        for table, sql in queries.items():
            checksum = hashlib.sha256(sql.encode()).hexdigest()
            if progress.get(table) == checksum:
                continue
            if dates:
                targets = sorted({d[:7] + "-01" for d in dates}) if table.endswith("hr_month") else sorted(dates)
                clauses = ",".join(f"PARTITION(dt='{d}')" for d in targets)
                if clauses:
                    run_hql(conn, f"ALTER TABLE {table} DROP IF EXISTS " + clauses)
            (report / (batch + "-" + table + ".hql")).write_text(sql + ";\n")
            run_hql(conn, sql)
            progress[table] = checksum
            progress_file.write_text(json.dumps(progress, indent=2) + "\n")
            print(json.dumps({"aggregated_table": table}), flush=True)
    finally:
        conn.close()


def scalar(conn, sql):
    rows = run_hql(conn, sql)
    return rows[0][0]


def verify_layers(work, profile, checks):
    runtime = checks.runtime
    conn = hive_connection(work, profile)
    try:
        source_counts = {x["name"].removeprefix("row_count:"): x["actual"] for x in checks.items if x["name"].startswith("row_count:")}
        typed = []
        ods = []
        # 初装只有主键唯一的 v1 插入快照，无须为每条历史事实排序。
        changed_tables = set()
        for db, table, method in [('postgres', 'prep.change_event', runtime.pg), ('mysql', 'prep_change_event', runtime.mysql)]:
            changed_tables.update(db + ':' + name for name in method('SELECT DISTINCT table_name FROM ' + table + ';').stdout.splitlines())
        for t in contract():
            name = warehouse_name(t)
            layer = "dim" if t["name"] in DIMENSIONS else "dwd"
            typed.append(f"SELECT '{t['database']}:{t['name']}' k,count(*) n FROM {layer}.{name}")
            if t['database'] + ':' + t['name'] not in changed_tables:
                ods.append(f"SELECT '{t['database']}:{t['name']}' k,count(*) n FROM ods.{name} WHERE operation='I' AND source_version=1")
            else:
                ods.append(f"SELECT '{t['database']}:{t['name']}' k,count(*) n FROM (SELECT operation,row_number() OVER(PARTITION BY business_key ORDER BY source_version DESC,batch_id DESC) rn FROM ods.{name}) latest WHERE rn=1 AND operation<>'D'")
        for layer, statements in [("typed", typed), ("ods_latest", ods)]:
            for offset in range(0, len(statements), 8):
                sql = " UNION ALL ".join(statements[offset:offset + 8])
                for key, count in run_hql(conn, sql):
                    checks.value(layer + ":" + key, source_counts[key], count, sql, "Hive")
        metrics = [
            ("payment", "SELECT coalesce(sum(amount),0) FROM sales.payment WHERE status='success' AND NOT is_deleted;", "SELECT coalesce(sum(payment_amount),0) FROM ads.retail_day", "postgres"),
            ("refund", "SELECT coalesce(sum(amount),0) FROM sales.refund WHERE status='success' AND NOT is_deleted;", "SELECT coalesce(sum(refund_amount),0) FROM ads.retail_day", "postgres"),
            ("sales_cost_net", "SELECT coalesce((SELECT sum(cost_net) FROM sales.batch_allocation WHERE NOT is_deleted),0)-coalesce((SELECT sum(round(r.quantity*b.unit_cost_net,2)) FROM sales.return_inspection r JOIN sales.batch_allocation a ON a.id=r.batch_allocation_id JOIN inventory.batch b ON b.id=a.batch_id WHERE r.result='restock' AND NOT r.is_deleted),0);", "SELECT coalesce(sum(sales_cost_net),0) FROM ads.retail_day", "postgres"),
            ("direct_expense_net", "SELECT coalesce(sum(amount_net),0) FROM cost.expense WHERE NOT is_reference_only AND channel_id IS NOT NULL AND NOT is_deleted;", "SELECT coalesce(sum(direct_expense_net),0) FROM ads.retail_day", "postgres"),
            ("hr_total", "SELECT coalesce(sum(amount),0) FROM payroll_cost WHERE NOT is_deleted;", "SELECT coalesce(sum(total_cost),0) FROM ads.hr_month", "mysql"),
        ]
        for name, source_sql, hive_sql, db in metrics:
            actual = Decimal(str(scalar(conn, hive_sql)))
            expected = Decimal((runtime.pg(source_sql) if db == "postgres" else runtime.mysql(source_sql)).stdout.strip())
            checks.value("ads:" + name, expected, actual, "源：" + source_sql + "\nHive：" + hive_sql, db + " → Hive ADS")
        source_sql = "SELECT sum(l.original_amount),sum(l.merchant_discount),sum(l.platform_subsidy),sum(l.paid_goods_amount),sum(CASE WHEN s.order_id IS NOT NULL THEN l.net_revenue ELSE 0 END),sum(CASE WHEN s.order_id IS NOT NULL THEN l.tax_amount ELSE 0 END) FROM sales.order_line l JOIN sales.orders o ON o.id=l.order_id AND NOT o.is_deleted LEFT JOIN (SELECT DISTINCT order_id FROM sales.shipment WHERE NOT is_deleted) s ON s.order_id=o.id WHERE NOT l.is_deleted;"
        expected = [Decimal(value) for value in runtime.pg(source_sql).stdout.strip().split('\t')]
        fields = ['original_amount', 'merchant_discount', 'platform_subsidy', 'paid_goods_amount', 'net_revenue', 'tax_amount']
        sql = 'SELECT sum(order_count),' + ','.join('sum(' + field + ')' for field in fields) + ' FROM dws.sales_day'
        row = run_hql(conn, sql)[0]
        checks.value('dws_sales_order_count', source_counts['postgres:sales.orders'], int(row[0]), sql, 'PostgreSQL → Hive DWS')
        for field, value, actual in zip(fields, expected, row[1:]):
            checks.value('dws_sales:' + field, value, Decimal(str(actual)), '源：' + source_sql + '\nHive：' + sql, 'PostgreSQL → Hive DWS')
        sql = 'SELECT sum(net_revenue) FROM ads.retail_day'
        checks.value('ads:net_revenue', expected[4], Decimal(str(scalar(conn, sql))), '源：' + source_sql + '\nHive：' + sql, 'PostgreSQL → Hive ADS')
        sql = "SELECT count(*) FROM ads.retail_day WHERE cash_net_amount<>payment_amount-refund_amount"
        checks.value("ads_cash_net", 0, scalar(conn, sql), sql, "Hive")
        # 期末数量由源端总账直接聚合；数仓独立取累计流水的最后一条余额。
        source_sql = "SELECT location_id,batch_id,sum(q) FROM (SELECT location_id,batch_id,quantity q FROM inventory.opening WHERE NOT is_deleted UNION ALL SELECT location_id,batch_id,quantity_delta FROM inventory.movement WHERE NOT is_deleted) x GROUP BY location_id,batch_id ORDER BY location_id,batch_id;"
        expected = [(int(v[0]), int(v[1]), Decimal(v[2]).quantize(Decimal('0.0001'))) for v in (line.split('\t') for line in runtime.pg(source_sql).stdout.splitlines())]
        hive_sql = "SELECT location_id,batch_id,closing_quantity FROM (SELECT location_id,batch_id,closing_quantity,row_number() OVER(PARTITION BY location_id,batch_id ORDER BY dt DESC) rn FROM dws.inventory_day) x WHERE rn=1 ORDER BY location_id,batch_id"
        actual = [(int(a), int(b), Decimal(str(q)).quantize(Decimal('0.0001'))) for a, b, q in run_hql(conn, hive_sql)]
        expected_hash = hashlib.sha256(repr(expected).encode()).hexdigest()
        actual_hash = hashlib.sha256(repr(actual).encode()).hexdigest()
        checks.value("inventory_all_location_batch_balances", expected_hash, actual_hash, "源：" + source_sql + "\nHive：" + hive_sql, "PostgreSQL → Hive DWS")
        sql = "SELECT count(*) FROM dwd.sales_sales_order_line l JOIN dwd.sales_sales_orders o ON o.id=l.order_id JOIN dim.sales_core_product_history d ON d.warehouse_key=l.product_history_key WHERE o.business_date<d.valid_from OR o.business_date>=d.valid_to"
        checks.value("dwd_product_history_time", 0, scalar(conn, sql), sql, "Hive")
        sql = "SELECT count(*) FROM dwd.hr_shift s JOIN dim.hr_assignment a ON a.id=s.assignment_id WHERE s.business_date<a.valid_from OR s.business_date>=a.valid_to"
        checks.value("dwd_assignment_time", 0, scalar(conn, sql), sql, "Hive")
        sql = "SELECT count(*) FROM dwd.sales_inventory_batch b JOIN dwd.sales_core_product p ON p.id=b.product_id WHERE p.shelf_life_days IS NOT NULL AND b.expires_on<>date_add(b.produced_on,p.shelf_life_days)"
        checks.value("dwd_food_shelf_life", 0, scalar(conn, sql), sql, "Hive")
        if profile == "full":
            for table, field in [('inventory.transfer', 'sent_at'), ('inventory.transfer_line', 'received_at'), ('inventory.movement', 'occurred_at')]:
                source_sql = f"SELECT id,source_version,to_char({field} AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI:SS') FROM {table} WHERE change_batch='full-transfer-time-fix-v1' ORDER BY id;"
                expected = [(int(a), int(b), dt.datetime.fromisoformat(c).isoformat()) for a, b, c in (line.split('\t') for line in runtime.pg(source_sql).stdout.splitlines())]
                name = 'sales_' + table.replace('.', '_')
                sql = f"SELECT id,source_version,{field} FROM dwd.{name} WHERE change_batch='full-transfer-time-fix-v1' ORDER BY id"
                actual = [(int(a), int(b), dt.datetime.fromisoformat(str(c)).isoformat()) for a, b, c in run_hql(conn, sql)]
                checks.value('dwd_time_repair:' + table, hashlib.sha256(repr(expected).encode()).hexdigest(), hashlib.sha256(repr(actual).encode()).hexdigest(), '源：' + source_sql + '\nHive：' + sql, '修复记录逐行UTC时间及源版本对照')
            source_sql = "SELECT ch.code,to_char(p.business_date,'YYYY-MM'),sum(p.amount) FROM sales.payment p JOIN sales.orders o ON o.id=p.order_id JOIN core.channel ch ON ch.id=o.channel_id WHERE ch.kind<>'store' AND p.status='success' AND p.business_date>='2026-05-01' AND p.business_date<'2026-07-01' GROUP BY 1,2 ORDER BY 1,2;"
            expected = [(a, b, Decimal(c).quantize(Decimal('.01'))) for a, b, c in (line.split('\t') for line in runtime.pg(source_sql).stdout.splitlines())]
            sql = "SELECT ch.code,substr(a.dt,1,7),sum(a.payment_amount) FROM ads.retail_day a JOIN dwd.sales_core_channel ch ON ch.id=a.channel_id WHERE ch.kind<>'store' AND a.dt>='2026-05-01' AND a.dt<'2026-07-01' GROUP BY ch.code,substr(a.dt,1,7) ORDER BY ch.code,substr(a.dt,1,7)"
            actual = [(a, b, Decimal(str(c)).quantize(Decimal('.01'))) for a, b, c in run_hql(conn, sql)]
            checks.value('ads_ecommerce_month_channel', repr(expected), repr(actual), '源：' + source_sql + '\nHive：' + sql, 'PostgreSQL → Hive ADS')
            for month, cost in [("2026-05-01", Decimal(6000000)), ("2026-06-01", Decimal(6600000))]:
                for metric, expected_value in [("month_end_headcount", 600), ("average_headcount", Decimal(600)), ("total_cost", cost)]:
                    sql = f"SELECT sum({metric}) FROM ads.hr_month WHERE dt='{month}'"
                    checks.value("ads_hr:" + metric + ":" + month, expected_value, Decimal(str(scalar(conn, sql))), sql, "Hive ADS")
            for name, where, expected in [("bonus_growth", "", Decimal(600000)), ("hq_bonus_growth", " AND organization_code='HQ-BONUS'", Decimal(450000))]:
                sql = "SELECT sum(CASE WHEN dt='2026-06-01' THEN bonus_cost ELSE -bonus_cost END) FROM ads.hr_month WHERE dt IN ('2026-05-01','2026-06-01')" + where
                checks.value("ads_hr:" + name, expected, Decimal(str(scalar(conn, sql))), sql, "Hive ADS")
    finally:
        conn.close()


def grant_read(work, profile):
    conn = hive_connection(work, profile)
    try:
        tables = ["ods." + warehouse_name(t) for t in contract()]
        tables += [("dim." if t["name"] in DIMENSIONS else "dwd.") + warehouse_name(t) for t in contract()]
        tables += ["dim.calendar", *summary_queries("grant-only")]
        for name in tables:
            for user in ("dev_readonly", "prep_loader"):
                try:
                    run_hql(conn, f"GRANT SELECT ON TABLE {name} TO USER {user}")
                except Exception as error:
                    if "SELECT is already granted on table" not in str(error):
                        raise
    finally:
        conn.close()


def change_plan(work, profile, batch):
    clients = Clients(work, profile)
    changes, changed, dates = [], collections.defaultdict(set), set()
    consumed_file = work / ".run" / profile / "source-batches.json"
    consumed = json.loads(consumed_file.read_text()) if consumed_file.exists() else {}
    seals = {}
    try:
        for db, table in [("postgres", "prep.change_event"), ("mysql", "prep_change_event")]:
            control = "prep.change_batch" if db == "postgres" else "prep_change_batch"
            pending = []
            for group in batches(clients, db, f"SELECT batch_id,sealed_sha256 FROM {control}"):
                for row in group:
                    key = db + ":" + row["batch_id"]
                    if key in consumed:
                        if consumed[key] != row["sealed_sha256"]:
                            raise ValueError("已封存的源批次被修改：" + key)
                        continue
                    if row["batch_id"] == profile + "-base":
                        continue
                    coordinator = work / ".run" / profile / "fixtures" / (row["batch_id"] + ".json")
                    source_file = coordinator.with_name(row["batch_id"] + "-source.json")
                    if source_file.exists() and (not coordinator.exists() or json.loads(coordinator.read_text())["status"] != "COMMITTED"):
                        continue
                    pending.append(row["batch_id"])
                    seals[key] = row["sealed_sha256"]
            if not pending:
                continue
            # 批次名来自当前源批次表；作为 SQL 字面量仍作转义。
            literals = ','.join("'" + x.replace("'", "''") + "'" for x in pending)
            query = f"SELECT * FROM {table} WHERE batch_id IN ({literals}) ORDER BY id"
            for group in batches(clients, db, query):
                for row in group:
                    changes.append({"database": db, **row})
                    changed[db + ":" + row["table_name"]].add(int(row["business_key"]))
                    if row["table_name"] not in DIMENSIONS:
                        for field in ("before_dates", "after_dates"):
                            dates.update(json.loads(row[field] or "[]"))
    finally:
        clients.close()
    if changes:
        begin = dt.date.fromisoformat(PROFILES[profile]["start"])
        stop = max(dt.date.fromisoformat(PROFILES[profile]["end_exclusive"]) - dt.timedelta(days=1), *(dt.date.fromisoformat(x) for x in dates)) if dates else dt.date.fromisoformat(PROFILES[profile]["end_exclusive"]) - dt.timedelta(days=1)
        for event in (x for x in changes if x["table_name"] in DIMENSIONS):
            before, after = json.loads(event["before_payload"] or "null"), json.loads(event["after_payload"] or "null")
            ignored = {"valid_from", "valid_to", "source_version", "change_batch"}
            same_attributes = before and after and {k: v for k, v in before.items() if k not in ignored} == {k: v for k, v in after.items() if k not in ignored}
            intervals = []
            if same_attributes and "valid_from" in before:
                for edge in ("valid_from", "valid_to"):
                    if before[edge] != after[edge]:
                        intervals.append((min(before[edge], after[edge]), max(before[edge], after[edge])))
            else:
                for payload in (before, after):
                    if payload and "valid_from" in payload:
                        intervals.append((payload["valid_from"], payload["valid_to"]))
            for first, exclusive in intervals:
                left, right = max(begin, dt.date.fromisoformat(first)), min(stop + dt.timedelta(days=1), dt.date.fromisoformat(exclusive))
                dates.update((left + dt.timedelta(days=i)).isoformat() for i in range(max(0, (right - left).days)))
        inventory_dates = [d for row in changes if row["table_name"].startswith("inventory.") for field in ("before_dates", "after_dates") for d in json.loads(row[field] or "[]")]
        if inventory_dates:
            inventory_start = dt.date.fromisoformat(min(inventory_dates))
            dates.update((inventory_start + dt.timedelta(days=i)).isoformat() for i in range((stop - inventory_start).days + 1))
    return changes, changed, dates, seals


def seal_changes(work, profile, manifest, changes, seals):
    if manifest.get("source_seals") is not None:
        if manifest["source_seals"] != seals:
            raise ValueError("续跑必须复用同一组已封存源批次")
        return manifest
    root = Runtime(work, profile).directory / "warehouse/releases" / manifest["batch"]
    for t in contract():
        name = warehouse_name(t)
        events = [x for x in changes if x["database"] == t["database"] and x["table_name"] == t["name"]]
        with gzip.open(root / "ods" / name / "rows.jsonl.gz", "wt", encoding="utf-8") as f:
            for event in events:
                payload = json.loads(event["after_payload"])
                days = json.loads(event["after_dates"] or event["before_dates"] or "[]")
                f.write(json.dumps({"business_key": payload["source_key"], "source_version": event["source_version"], "operation": event["operation"], "business_date": days[0] if days else PROFILES[profile]["start"], "raw_payload": event["after_payload"]}, ensure_ascii=False) + "\n")
        manifest["ods_counts"][name] = len(events)
    for item in manifest["files"]:
        if item["path"].startswith("ods/"):
            path = root / item["path"]
            item.update(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    manifest["source_seals"] = seals
    (root / "extract-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def sync(work, profile, mode, batch, *, fail_after_ods=False):
    import re
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", batch):
        raise ValueError("批次标识格式无效")
    marker = work / ".run" / profile / "sync" / (batch + ".json")
    marker.parent.mkdir(parents=True, exist_ok=True)
    if marker.exists() and json.loads(marker.read_text()).get("status") == "SUCCESS":
        saved = json.loads(marker.read_text())
        root = Runtime(work, profile).directory / "warehouse/releases" / batch
        manifest = json.loads((root / "extract-manifest.json").read_text())
        for item in manifest["files"]:
            path = root / item["path"]
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError("已成功批次的封存文件不符：" + item["path"])
        runtime = Runtime(work, profile)
        for key, expected in saved.get("source_seals", {}).items():
            db, source_batch = key.split(':', 1)
            table = "prep.change_batch" if db == "postgres" else "prep_change_batch"
            query = f"SELECT sealed_sha256 FROM {table} WHERE batch_id='" + source_batch.replace("'", "''") + "';"
            actual = (runtime.pg(query) if db == "postgres" else runtime.mysql(query)).stdout.strip()
            if actual != expected:
                raise ValueError("重放源批次校验值不符：" + key)
        return {"status": "ALREADY_SYNCED", "batch": batch, "sealed_files_verified": len(manifest["files"])}
    changes, changed, dates, seals = (None, None, None, {}) if mode == "initial" else change_plan(work, profile, batch)
    if mode != "initial" and not changes:
        return {"status": "NO_CHANGES", "profile": profile, "batch": batch}
    manifest = extract(work, profile, batch, dates, changed)
    if changes is not None:
        manifest = seal_changes(work, profile, manifest, changes, seals)
    marker.write_text(json.dumps({"status": "EXTRACT_SEALED", "batch": batch}) + "\n")
    # 每个文件在封存时有 SHA256；初次登记与故障续跑共用相同目录和清单。
    register(work, profile, manifest)
    marker.write_text(json.dumps({"status": "ODS_REGISTERED", "batch": batch}) + "\n")
    if fail_after_ods:
        if profile != "smoke":
            raise ValueError("故障注入仅允许 smoke")
        raise RuntimeError("按验收要求模拟 ODS 已登记、下游未完成的中断")
    aggregate(work, profile, batch, dates)
    # 只有独立源对账和跨层检查均通过，才登记整批成功。
    from verify import business
    signature = quality_signature(work, profile, batch, dates)
    receipt = work / ".run" / profile / "sync" / (batch + "-quality.json")
    previous = json.loads(receipt.read_text()) if receipt.exists() else {}
    if previous.get("signature") != signature:
        business(work, profile)
        receipt.write_text(json.dumps({"status": "PASS", "signature": signature}) + "\n")
    grant_read(work, profile)
    if mode == "initial":
        seals.update(manifest.get('source_seals', {}))
        runtime = Runtime(work, profile)
        for db, table, method in [("postgres", "prep.change_batch", runtime.pg), ("mysql", "prep_change_batch", runtime.mysql)]:
            for line in method(f"SELECT batch_id,sealed_sha256 FROM {table} WHERE batch_id='{profile}-base';").stdout.splitlines():
                source_batch, checksum = line.split('\t')
                seals[db + ":" + source_batch] = checksum
    watermark = work / ".run" / profile / "source-batches.json"
    consumed = json.loads(watermark.read_text()) if watermark.exists() else {}
    consumed.update(seals)
    watermark.write_text(json.dumps(consumed, indent=2) + "\n")
    result = {"status": "SUCCESS", "profile": profile, "mode": mode, "batch": batch, "source_seals": seals, "affected_dates": sorted(dates) if dates else "initial-history", "finished_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    marker.write_text(json.dumps(result, indent=2) + "\n")
    target = work / "reports" / profile / "sync"
    target.mkdir(parents=True, exist_ok=True)
    (target / (batch + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    return result


def quality_signature(work, profile, batch, dates):
    from verify import source_token
    manifest = Runtime(work, profile).directory / "warehouse/releases" / batch / "extract-manifest.json"
    parts = [manifest.read_text(), json.dumps(summary_queries(batch, dates), sort_keys=True), source_token(work, profile)]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def match_history(index, key, day):
    if key is None:
        return None
    matches = [v for begin, end, v in index[key] if begin <= day < end]
    if len(matches) != 1:
        raise ValueError(f"历史维度匹配非唯一：key={key} date={day} count={len(matches)}")
    return matches[0]


def normalized(record):
    return {k: v.astimezone(dt.timezone.utc).replace(tzinfo=None) if isinstance(v, dt.datetime) and v.tzinfo else v for k, v in record.items()}


def extract_table(work, profile, batch, t, dates, changed, org, hr_org, product, initial_events):
    import pyarrow as pa
    import pyarrow.orc as orc
    runtime = Runtime(work, profile)
    root = runtime.directory / "warehouse/releases" / batch
    p = PROFILES[profile]
    clients = Clients(work, profile)
    clients.pg.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    clients.my.begin()
    try:
        name, db = warehouse_name(t), t["database"]
        key = db + ":" + t["name"]
        dimension = t["name"] in DIMENSIONS
        sql = extraction_sql(t, p["start"])
        if dates is not None and not dimension:
            desired = sorted(set(dates) | {p["start"]}) if t["name"].startswith("core.") or t["name"] in ("organization", "position", "employee", "candidate") else sorted(dates)
            sql = "SELECT * FROM (" + sql + ") src WHERE " + ("__date IN (" + ",".join("'" + d + "'" for d in desired) + ")" if desired else "1=0")
        ods_file = root / "ods" / name / "rows.jsonl.gz"
        ods_file.parent.mkdir(parents=True, exist_ok=True)
        output_layer = "dim" if dimension else "dwd"
        table_root = root / output_layer / name
        table_root.mkdir(parents=True, exist_ok=True)
        schema = arrow_schema(t, dimension)
        actual_dates = set()
        ods_count, dwd_count, sequence = 0, 0, 0
        with gzip.open(ods_file, "wt", encoding="utf-8", compresslevel=3) as raw:
            for group in batches(clients, db, sql):
                groups = collections.defaultdict(list)
                for row in group:
                    date, match_date = row.pop("__date"), row.pop("__match_date")
                    org_id, product_id = row.pop("__org"), row.pop("__product")
                    if isinstance(date, dt.datetime):
                        date = date.date()
                    if isinstance(match_date, dt.datetime):
                        match_date = match_date.date()
                    if changed is None or row["id"] in changed.get(key, set()):
                        events = initial_events.get((db, t['name'], row['id']), [])
                        payloads = []
                        if events:
                            before = json.loads(events[0]['before_payload'] or 'null')
                            if before:
                                days = json.loads(events[0]['before_dates'])
                                payloads.append((before, 'I' if before['source_version'] == 1 else 'U', days[0] if days else date))
                            for event in events:
                                days = json.loads(event['after_dates'] or event['before_dates'])
                                payloads.append((json.loads(event['after_payload']), event['operation'], days[0] if days else date))
                            if payloads[-1][0]['source_version'] != row['source_version']:
                                raise ValueError('初次快照源行与CDC版本不一致：' + key)
                        else:
                            payloads.append((row, 'D' if row['is_deleted'] else 'I' if row['source_version'] == 1 else 'U', date))
                        for payload, operation, source_date in payloads:
                            raw.write(json.dumps({"business_key": payload["source_key"], "source_version": payload["source_version"], "operation": operation, "business_date": source_date, "raw_payload": json.dumps(payload, ensure_ascii=False, default=json_value)}, ensure_ascii=False, default=json_value) + "\n")
                            ods_count += 1
                    if row["is_deleted"]:
                        continue
                    record = normalized(row)
                    for column in t["columns"]:
                        if column["type"] == "boolean":
                            record[column["name"]] = bool(record[column["name"]])
                    record.update(warehouse_batch=batch, warehouse_version=batch)
                    if dimension:
                        record["warehouse_key"] = history_key(t["name"], row)
                    else:
                        record["organization_history_key"] = match_history(hr_org if db == "mysql" else org, org_id, match_date)
                        record["product_history_key"] = match_history(product, product_id, match_date)
                    groups["all" if dimension else date.isoformat()].append(record)
                    dwd_count += 1
                for date_key, records in groups.items():
                    directory = table_root if dimension else table_root / ("dt=" + date_key)
                    directory.mkdir(parents=True, exist_ok=True)
                    path = directory / f"part-{sequence:06}.orc"
                    orc.write_table(pa.Table.from_pylist(records, schema=schema), path, compression="zstd")
                    actual_dates.add(date_key)
                    sequence += 1
        # 更正或删除令分区变空时也生成空 ORC，并明确覆盖旧位置。
        if dates is not None and not dimension:
            for date_key in desired:
                if date_key not in actual_dates:
                    directory = table_root / ("dt=" + date_key)
                    directory.mkdir(parents=True, exist_ok=True)
                    orc.write_table(pa.Table.from_pylist([], schema=schema), directory / "empty.orc", compression="zstd")
                    actual_dates.add(date_key)
        if dimension and not sequence:
            orc.write_table(pa.Table.from_pylist([], schema=schema), table_root / "empty.orc", compression="zstd")
        info = {"layer": output_layer, "dates": sorted(actual_dates), "rows": dwd_count, "root": str(table_root.relative_to(runtime.directory / "warehouse"))}
        print(json.dumps({"extracted_table": key, "ods_rows": ods_count, "typed_rows": dwd_count}), flush=True)
        return name, info, ods_count, dwd_count
    finally:
        clients.close()


def extract(work, profile, batch, dates=None, changed=None):
    runtime = Runtime(work, profile)
    root = runtime.directory / "warehouse/releases" / batch
    sealed = root / "extract-manifest.json"
    if sealed.exists():
        saved = json.loads(sealed.read_text())
        for item in saved['files']:
            path = root / item['path']
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
                raise ValueError('提取封存文件校验失败：' + item['path'])
        return saved
    # 此目录尚未封存、尚未注册；只删除本批自身的可再生中间输出。
    if root.exists():
        import shutil
        shutil.rmtree(root)
    from verify import source_token
    boundary = source_token(work, profile)
    root.mkdir(parents=True, exist_ok=True)
    clients = Clients(work, profile)
    clients.pg.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    clients.my.begin()
    initial_events, initial_seals = collections.defaultdict(list), {}
    if dates is None:
        # 初次快照前已有合法更正时，同时保留原始v1和CDC每一版，当前明细用最新版。
        for db, prefix in [('postgres', 'prep.'), ('mysql', 'prep_')]:
            for group in batches(clients, db, 'SELECT * FROM ' + prefix + 'change_event ORDER BY id'):
                for event in group:
                    initial_events[(db, event['table_name'], int(event['business_key']))].append(event)
            for group in batches(clients, db, 'SELECT batch_id,sealed_sha256 FROM ' + prefix + 'change_batch'):
                for source_batch in group:
                    initial_seals[db + ':' + source_batch['batch_id']] = source_batch['sealed_sha256']
    org = history_lookup(small(clients, "postgres", "core.organization_history"), "organization_id", "core.organization_history")
    hr_org = history_lookup(small(clients, "mysql", "organization_history"), "organization_id", "organization_history")
    product = history_lookup(small(clients, "postgres", "core.product_history"), "product_id", "core.product_history")
    files, partitions, ods_counts, dwd_counts = [], {}, {}, {}
    try:
        arguments = [(work, profile, batch, t, dates, changed, org, hr_org, product, initial_events) for t in contract()]
        if profile == 'full' and dates is None:
            from concurrent.futures import ProcessPoolExecutor
            import multiprocessing
            with ProcessPoolExecutor(max_workers=3, mp_context=multiprocessing.get_context('spawn')) as executor:
                futures = [executor.submit(extract_table, *args) for args in arguments]
                results = [future.result() for future in futures]
        else:
            results = [extract_table(*args) for args in arguments]
        for name, info, ods_count, dwd_count in results:
            partitions[name] = info
            ods_counts[name], dwd_counts[name] = ods_count, dwd_count
        if source_token(work, profile) != boundary:
            raise ValueError('提取期间源批次边界发生变化，不封存混合快照')
    finally:
        clients.close()
    # 文件和元数据注册在同一仓库卷；封存后重跑只复用这一批源输入。
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "extract-manifest.json":
            path.chmod(0o660)
            files.append({"path": str(path.relative_to(root)), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            with path.open('rb') as durable:
                os.fsync(durable.fileno())
        elif path.is_dir():
            path.chmod(0o2770)
    root.chmod(0o2770)
    result = {"batch": batch, "profile": profile, "partitions": partitions, "ods_counts": ods_counts, "typed_counts": dwd_counts, "files": files, "affected_dates": sorted(dates) if dates is not None else None, "source_version_token": boundary}
    if dates is None:
        result['source_seals'] = initial_seals
    # 文件先落盘、目录由深到浅落盘，最后原子发布清单。
    for directory in sorted((p for p in root.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    temporary = sealed.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(result, indent=2) + "\n")
    temporary.chmod(0o660)
    with temporary.open('rb') as durable:
        os.fsync(durable.fileno())
    temporary.replace(sealed)
    for directory in (root, root.parent, root.parent.parent):
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    return result
