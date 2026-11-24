import datetime as dt
import hashlib
import json
from warehouse import hive_connection, run_hql, json_value
from verify import Checks


def snapshot(work, profile, name):
    conn = hive_connection(work, profile)
    try:
        sql = "SELECT dt,channel_id,payment_amount,refund_amount,cash_net_amount,net_revenue,sales_cost_net,direct_expense_net FROM ads.retail_day ORDER BY dt,channel_id"
        values = run_hql(conn, sql)
        raw = {}
        for table in ("ods.sales_sales_orders", "ods.hr_payroll_cost", "dim.sales_core_customer_binding"):
            expression = "count(*),sum(source_version)" if table.startswith("dim.") else "count(*)"
            raw[table] = run_hql(conn, "SELECT " + expression + " FROM " + table)
    finally:
        conn.close()
    serialized = json.dumps({"retail": values, "raw_counts": raw}, default=json_value, sort_keys=True)
    result = {"name": name, "profile": profile, "business_sha256": hashlib.sha256(serialized.encode()).hexdigest(), "values": json.loads(serialized), "captured_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    directory = work / "reports" / profile / "replay"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (name + ".json")).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def verify(work, profile):
    if profile != "smoke":
        raise ValueError("回放用例在隔离 smoke 中验收")
    c = Checks(work, profile, "replay")
    before = json.loads((work / "reports/smoke/replay-before-historical.json").read_text())
    conn = hive_connection(work, profile)
    try:
        sql = "SELECT dt,channel_id,payment_amount,refund_amount,cash_net_amount,net_revenue,sales_cost_net,direct_expense_net FROM ads.retail_day WHERE dt='2026-05-30' ORDER BY channel_id"
        rows = run_hql(conn, sql)
        actual = json.loads(json.dumps(rows, default=json_value))
        c.value("unrelated_retail_partition_unchanged", before["unrelated_partition"], actual, sql, "Hive ADS")
        sql = "SELECT count(*) FROM ads.retail_day WHERE dt='2026-04-01'"
        c.value("old_nonempty_partition_fixture", 1, before["old_partition"][0][0])
        c.value("deleted_partition_is_empty", 0, run_hql(conn, sql)[0][0], sql, "Hive ADS")
    finally:
        conn.close()
    first = json.loads((work / "reports/smoke/replay/before-repeat.json").read_text())
    second = json.loads((work / "reports/smoke/replay/after-repeat.json").read_text())
    c.value("repeat_no_added_rows_or_changed_metrics", first["business_sha256"], second["business_sha256"], source="实际前后 SQL 快照；含 ODS 行数与 DIM 版本")
    failures = []
    for path in (work / "reports/runs").glob("*.json"):
        report = json.loads(path.read_text())
        if report.get("batch") == "smoke-correction-20260605" and report.get("fail_after_ods") and report.get("exit_code") != 0 and "ODS 已登记" in report.get("error", ""):
            failures.append(str(path))
    c.value("failure_after_ods_recorded", True, bool(failures), source=";".join(failures))
    for batch in ("smoke-daily-20260604", "smoke-correction-20260605"):
        result = json.loads((work / ".run/smoke/sync" / (batch + ".json")).read_text())
        c.value("batch_success:" + batch, "SUCCESS", result["status"])
    daily = [json.loads(p.read_text()) for p in (work / "reports/smoke/daily").glob("*.json")]
    passed = [r for r in daily if r.get("status") == "PASS" and r.get("processing_date") == "2026-06-04" and r.get("exit_code") == 0]
    c.value("real_daily_service_entry", True, bool(passed), source="用户 systemd noema-data-prep@smoke.service，处理日期2026-06-04")
    return c.save()
