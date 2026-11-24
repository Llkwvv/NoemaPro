import datetime as dt
import json
import os
from zoneinfo import ZoneInfo
from warehouse import sync


def run(work, profile, date=None, batch=None):
    started = dt.datetime.now(dt.timezone.utc)
    override = date or (os.environ.get("NOEMA_PREP_DATE") if profile == "smoke" else None)
    day = dt.date.fromisoformat(override) if override else dt.datetime.now(ZoneInfo("Asia/Shanghai")).date() - dt.timedelta(days=1)
    batch = batch or profile + "-daily-" + day.strftime("%Y%m%d")
    report = {"profile": profile, "processing_date": day.isoformat(), "business_timezone": "Asia/Shanghai", "batch": batch, "started_at": started.isoformat(), "date_override": bool(override)}
    try:
        result = sync(work, profile, "daily", batch)
        report.update(status="PASS", exit_code=0, result=result)
    except Exception as error:
        report.update(status="FAIL", exit_code=1, error=str(error))
        raise
    finally:
        report["finished_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        root = work / "reports" / profile / "daily"
        root.mkdir(parents=True, exist_ok=True)
        (root / (started.strftime("%Y%m%dT%H%M%S%fZ") + ".json")).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report
