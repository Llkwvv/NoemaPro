"""v3 prototype representative browser regression, not formal REVIEW evidence.

Run from Noema/ with an isolated Chromium and local HTTP server. All records
are synthetic. No existing browser profile, production service or real data.
"""
import csv
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("NOEMA_PREVIEW_URL", "http://127.0.0.1:5198").rstrip("/")
BROWSER = os.environ["NOEMA_BROWSER"]
CAPTURE = Path(os.environ.get("NOEMA_CAPTURE_DIR", tempfile.mkdtemp(prefix="noema-v3-")))
CAPTURE.mkdir(parents=True, exist_ok=True)
checks, errors = [], []


def record(name):
    checks.append(name)
    print("PASS: " + name, flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=BROWSER, headless=True, args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))

    def action(name, **attrs):
        selector = '[data-action="' + name + '"]'
        for key, value in attrs.items():
            selector += '[data-' + key + '="' + str(value) + '"]'
        return page.locator(selector).first

    def click(name, **attrs):
        action(name, **attrs).click()

    def login(identity):
        click("login", id=identity)

    def switch(identity):
        click("logout")
        login(identity)
        click("home")

    def state():
        return page.evaluate("()=>JSON.parse(localStorage.getItem('noema-prototype-v3'))")

    def current():
        identity = page.evaluate("()=>new URLSearchParams(location.search).get('analysis')")
        return next(s for s in state()["sessions"] if s["id"] == identity)

    def result(index=0):
        return current()["layers"][index]["versions"][-1]["result"]

    def wait_query():
        expect(page.locator('[data-action="stop"]')).to_have_count(0, timeout=12000)

    def wait_batch():
        page.wait_for_function("""()=>{const id=new URLSearchParams(location.search).get('analysis');
          return JSON.parse(localStorage.getItem('noema-prototype-v3')).sessions.find(s=>s.id===id)
            ?.workflow?.state==='finished'}""", timeout=20000)

    def ask(text):
        page.locator("#question").fill(text)
        page.locator("#chat-form button").click()

    def home_ask(text):
        click("home")
        page.locator("#home-question").fill(text)
        page.locator("#home-query button[type=submit]").click()

    def detail(index=0):
        click("detail", id=current()["layers"][index]["id"])

    def capture(name):
        page.screenshot(path=str(CAPTURE / (name + ".png")))

    def download(name, filename):
        with page.expect_download(timeout=15000) as info:
            click(name)
        path = CAPTURE / filename
        info.value.save_as(str(path))
        return path

    def inspect_view(name):
        for width, height in [(1440, 1000), (1280, 800), (390, 844)]:
            page.set_viewport_size({"width": width, "height": height})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (name, width)
            capture(name + "-" + str(width))
        page.set_viewport_size({"width": 1440, "height": 1000})

    try:
        page.goto(BASE, wait_until="networkidle")
        capture("01-login")
        login("sales-chen")
        inspect_view("02-workbench")
        home_ask("2026年3月门店1109净记录金额")
        wait_query()
        sid = current()["id"]
        assert result()["kpis"][0]["value"] == "38,150.20"
        assert result()["conditions"]["compare"] == ""
        expect(page.locator("#confirm-form")).to_have_count(0)
        detail()
        click("evidence")
        expect(page.locator("#evidence[open]")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#evidence[open]")).to_have_count(0)
        data = download("csv", "overview.csv")
        assert len(list(csv.reader(io.StringIO(data.read_text(encoding="utf-8-sig"))))) == 2
        inspect_view("03-analysis")
        record("P01 direct question, actual result, evidence, Escape and CSV")

        click("save-component", id=current()["layers"][0]["id"])
        click("save-plan", id=current()["layers"][0]["id"])
        component = next(a for a in state()["assets"] if a["kind"] == "component")
        click("report")
        pdf = download("pdf", "overview.pdf")
        docx = download("docx", "overview.docx")
        assert pdf.read_bytes().startswith(b"%PDF-")
        with zipfile.ZipFile(docx) as archive:
            for file in archive.namelist():
                if file.endswith((".xml", ".rels")):
                    ET.fromstring(archive.read(file))
            document = archive.read("word/document.xml").decode()
            assert "38,150.20" in document and "<w:tbl>" in document
        original_report = current()["reports"][-1]
        record("P06 actual PDF/DOCX bytes and editable Word table")

        click("assets-home")
        page.locator("#compose-name").fill("销售复盘")
        page.locator("#compose-kind").select_option("dashboard")
        page.locator('input[name=component][value="' + component["id"] + '"]').check()
        page.locator("#compose-asset button[type=submit]").click()
        dash = next(a for a in state()["assets"] if a["kind"] == "dashboard")
        click("asset-open", id=component["id"])
        page.locator("#component-period").select_option("2026-02")
        page.locator("#component-recompute button[type=submit]").click()
        new = next(a for a in state()["assets"] if a["id"] == component["id"])
        assert len(new["versions"]) == 2
        assert new["versions"][0]["result"]["kpis"][0]["value"] == "38,150.20"
        assert new["versions"][1]["result"]["kpis"][0]["value"] == "41,235.00"
        click("asset-open", id=dash["id"])
        assert next(a for a in state()["assets"] if a["id"] == dash["id"]) == dash
        click("asset-refresh")
        refreshed = next(a for a in state()["assets"] if a["id"] == dash["id"])
        assert len(refreshed["versions"]) == 2
        assert refreshed["versions"][0]["components"][0]["version"] == 1
        assert refreshed["versions"][1]["components"][0]["version"] == 2
        assert next(s for s in state()["sessions"] if s["id"] == sid)["reports"][-1] == original_report
        inspect_view("04-assets")
        record("P06 component recompute, versioned dashboard refresh and immutable report")

        click("data-home")
        click("relation-cross")
        expect(page.locator("#app")).to_contain_text("期间不重合")
        click("relation-joint-demo")
        expect(page.locator("#app")).to_contain_text("18000")
        expect(page.locator("#app")).to_contain_text("13000")
        click("browse-source", space="retail")
        page.locator("#browse-term").fill("1109")
        page.locator("#data-search button[type=submit]").click()
        expect(page.locator(".pagination").first).to_contain_text("24 / 48")
        click("browse-next")
        expect(page.locator(".pagination").first).to_contain_text("2/2")
        page.locator("#prep-scope").select_option("1109")
        page.locator("#prep-compute").check()
        page.locator("#prep-name").fill("门店样例准备")
        click("dataset-save")
        dataset = state()["datasets"][0]
        assert len(dataset["versions"][0]["rows"]) == 24
        click("dataset-refresh")
        click("dataset-fail")
        updated = next(d for d in state()["datasets"] if d["id"] == dataset["id"])
        assert len(updated["versions"]) == 2 and updated["versions"][0] == dataset["versions"][0]
        assert "失败" in updated["refresh"]
        inspect_view("05-data")
        page.locator("#dataset-version").select_option("1")
        click("dataset-start")
        assert current()["dataset"] == {"id": dataset["id"], "version": 1}
        page.locator("#dataset-field").select_option("product")
        click("dataset-distribution")
        wait_query()
        assert result()["intent"] == "datasetDistribution"
        page.locator("#dataset-field").select_option("amount")
        page.locator("details").filter(has=page.locator("#professional-method")).first.evaluate("(e)=>e.open=true")
        page.locator("#professional-method").select_option("stats")
        click("dataset-professional")
        wait_query()
        assert result(1)["intent"] == "datasetProfessional"
        assert result(1)["rows"][0]["value"] == "24"
        record("P02/P04/P07 source preview, preparation, immutable dataset version and statistics")

        click("home")
        click("space", space="retail")
        click("new")
        page.locator("#execution-mode").select_option("goal")
        page.locator("#batch-goal").fill("复核门店当月销售与退货")
        page.locator("#batch-period").select_option("2026-03")
        page.locator("#batch-scope").select_option("1109")
        page.locator("#batch-form button[type=submit]").click()
        assert current()["workflow"]["state"] == "prepared"
        assert len(current()["layers"]) == 0
        assert len(current()["workflow"]["tasks"]) == 3
        click("batch-run")
        wait_batch()
        assert all(t["state"] == "done" for t in current()["workflow"]["tasks"])
        assert result(2)["chart"][0]["current"] == 3815020
        assert len(result(2)["workflowEvidence"]) == 2
        assert len(current()["layers"][2]["dependencies"]) == 2
        capture("06-goal")
        record("P05 goal-derived plan, explicit authorization and real dependency reconciliation")

        click("home")
        click("space", space="retail")
        click("new")
        page.locator("#execution-mode").select_option("plan")
        page.locator("#batch-questions").fill("2026年3月门店1109销售金额；2026年3月门店1109退货冲减")
        page.locator("#batch-form button[type=submit]").click()
        click("batch-run")
        click("batch-pause")
        assert current()["workflow"]["state"] == "paused"
        click("batch-resume")
        wait_batch()
        assert all(t["state"] == "done" for t in current()["workflow"]["tasks"])
        record("P05 pause and resume without losing the queued tasks")

        switch("sales-zhou")
        click("data-home")
        click("relation-joint-demo")
        expect(page.locator("#app")).to_contain_text("没有独立合成联合样例许可")
        page.goto(BASE + "/?workspace=retail&analysis=" + sid)
        expect(page.locator("#question")).to_be_disabled()
        expect(page.locator('[data-action="report"]')).to_have_count(0)
        detail()
        expect(page.locator('[data-action="csv"]')).to_have_count(0)
        click("overview")
        click("reuse")
        page.wait_for_load_state("networkidle")
        assert current()["owner"] == "sales-zhou" and current()["id"] != sid
        record("P07/P08 missing joint disclosure, shared read-only and independent copy")

        switch("hr-xu")
        page.goto(BASE + "/?workspace=retail&analysis=" + sid)
        expect(page.locator("#app")).to_contain_text("无权访问")
        page.goto(BASE + "/?view=data&source=retail")
        expect(page.locator("#app")).to_contain_text("无权查看此数据")
        home_ask("2026年6月全部部门综合人力成本")
        wait_query()
        assert result()["status"] == "ok"
        before = len(current()["layers"])
        ask("新增查看员工姓名薪资明细")
        expect(page.locator(".messages")).to_contain_text("个人")
        assert len(current()["layers"]) == before
        record("P08/P09 denied direct URLs and individual fields, aggregate HR remains allowed")

        switch("sales-lin")
        click("permissions-home")
        page.locator("#source-member").select_option("sales-chen")
        page.locator("#source-permission").select_option("ecommerce")
        page.locator("#source-enable").select_option("revoke")
        page.locator("#source-config button[type=submit]").click()
        inspect_view("07-permissions")
        switch("sales-chen")
        click("data-home")
        click("relation-joint-demo")
        expect(page.locator("#app")).to_contain_text("两类来源均需有效查看许可")
        page.goto(BASE + "/?view=data&source=ecommerce")
        expect(page.locator("#app")).to_contain_text("无权查看此数据")
        switch("sales-lin")
        click("permissions-home")
        page.locator("#source-member").select_option("sales-chen")
        page.locator("#source-permission").select_option("ecommerce")
        page.locator("#source-enable").select_option("restore")
        page.locator("#source-config button[type=submit]").click()
        switch("sales-chen")
        home_ask("2026年6月全部渠道支付金额")
        wait_query()
        assert result()["status"] == "ok" and result()["conditions"]["period"] == "2026-06"
        record("P08/P09 source revoke and restore, independent ecommerce event query")

        page.goto(BASE + "/history.html")
        expect(page.locator(".history-card").first).to_be_visible()
        capture("08-history")
        assert not errors, errors
        record("History and no unhandled browser errors")
        (CAPTURE / "results.json").write_text(
            json.dumps({"status": "PASS", "checks": checks, "browser_errors": errors},
                       ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as error:
        capture("failure")
        (CAPTURE / "results.json").write_text(
            json.dumps({"status": "FAIL", "checks": checks, "error": repr(error),
                        "browser_errors": errors}, ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    finally:
        browser.close()

print("Browser evidence directory: " + str(CAPTURE), flush=True)
