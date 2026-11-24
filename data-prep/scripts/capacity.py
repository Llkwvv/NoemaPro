import json
import math
import shutil
from decimal import Decimal
from model import contract
from runtime import Runtime


def estimate(work):
    runtime = Runtime(work, "smoke")
    generation = json.loads((work / "reports/smoke/generation.json").read_text())
    factor = Decimal(4745000) / 150
    static = {"core.enterprise": 1, "core.organization": 37, "core.organization_history": 37, "core.location": 31, "core.channel": 33, "core.category": 4, "core.brand": 4, "core.supplier": 4, "core.unit": 1, "core.product": 4000, "core.product_history": 4000, "core.customer": 10000, "core.platform_account": 300, "core.customer_binding": 201, "inventory.opening": 248000, "inventory.batch": 108000, "inventory.purchase_order": 100000, "inventory.purchase_line": 100000, "inventory.receipt": 100000, "cost.expense": 45000}
    tables, projected_heap = [], 0
    projected_rows = 0
    for t in (t for t in contract() if t["database"] == "postgres"):
        key, name = "postgres:" + t["name"], t["name"]
        sql = "SELECT count(*),coalesce(sum(pg_column_size(t)),0) FROM " + name + " t;"
        count, size = map(int, runtime.pg(sql).stdout.strip().split('\t'))
        expected = static.get(name, math.ceil(generation["rows_by_table"].get(key, 0) * factor))
        if name.startswith("inventory.") and name not in static and name != "inventory.reservation_event":
            expected = math.ceil(expected * 1.5)
        width = max(160, size // max(1, count))
        projected_heap += expected * width
        projected_rows += expected
        tables.append({"table": name, "measured_rows": count, "measured_tuple_bytes": size, "budget_rows": expected, "budget_row_bytes": width})
    # 分别计入行和索引、MySQL、五层/分块、备份及独立恢复的同时占用。
    pg_bytes = int(projected_heap * 1.25 + projected_rows * 48)
    mysql_bytes = 1024**3
    hive_and_generated = max(4 * 1024**3, int(projected_rows * 100))
    backup_bytes = int((pg_bytes + mysql_bytes + hive_and_generated) * 0.25)
    restore_peak = pg_bytes + mysql_bytes + int(hive_and_generated * 0.7)
    working_margin = 8 * 1024**3
    total = pg_bytes + mysql_bytes + hive_and_generated + backup_bytes + restore_peak + working_margin
    free = shutil.disk_usage(work).free
    report = {"status": "BUDGET_PASS" if total < free else "BUDGET_BLOCKED", "method": "smoke逐表实测行宽；按精确订单目标和分对象保守行数外推，含索引、五层、分块、备份、独立恢复和工作余量；并非已测全量占用", "available_bytes": free, "budget_peak_additional_bytes": total, "postgres_bytes": pg_bytes, "mysql_bytes": mysql_bytes, "warehouse_and_generated_bytes": hive_and_generated, "backup_bytes": backup_bytes, "restore_peak_bytes": restore_peak, "working_margin_bytes": working_margin, "tables": tables}
    (work / "reports/capacity.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if total >= free:
        raise RuntimeError(f"全量保守峰值预算{total/1024**3:.1f} GiB，大于可用{free/1024**3:.1f} GiB；需先复核预算或存储")
    return {"status": report["status"], "budget_peak_GiB": round(total / 1024**3, 2), "available_GiB": round(free / 1024**3, 2)}
