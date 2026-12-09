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
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True, locale="zh-CN", timezone_id="Asia/Singapore")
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
        expect(page.locator('label[for="home-source"]')).to_contain_text("业务领域")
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
        completed = json.loads(json.dumps(current()["layers"][0]["versions"]))
        click("finish-goal", id=current()["layers"][0]["id"])
        assert current()["layers"][0]["goalClosed"] is True
        assert current()["layers"][0]["versions"] == completed
        click("reopen-goal", id=current()["layers"][0]["id"])
        assert current()["layers"][0]["goalClosed"] is False
        assert current()["layers"][0]["versions"] == completed
        record("P05 independently finish and reopen a goal without changing successful executions")


        click("save-component", id=current()["layers"][0]["id"])
        click("save-plan", id=current()["layers"][0]["id"])
        saved_count = len(state()["assets"])
        click("save-component", id=current()["layers"][0]["id"])
        click("save-plan", id=current()["layers"][0]["id"])
        assert len(state()["assets"]) == saved_count
        expect(page.locator("#toast")).to_contain_text("该结果已保存")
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

        grouping = page.locator("details").filter(has=page.locator("#group-first")).first
        grouping.evaluate("element => element.open = true")
        page.locator("#group-first").select_option("type")
        page.locator("#group-measure").select_option("amount")
        click("dataset-grouped")
        wait_query()
        grouped = result(2)
        assert grouped["kpis"][0]["value"] == "24"
        original_grouped = json.loads(json.dumps(grouped))
        detail(2)
        page.locator("#drill-value").select_option("销售")
        page.locator("#drill-dimension").select_option("product")
        click("dataset-drill")
        wait_query()
        drilled = result(3)
        assert drilled["conditions"]["filterValue"] == "销售"
        assert drilled["conditions"]["groupB"] == "product"
        assert sum(row["count"] for row in drilled["rows"]) == 12
        detail(3)
        click("dataset-rollup")
        wait_query()
        assert len(current()["layers"]) == 4
        assert result(2)["kpis"] == grouped["kpis"]
        assert current()["layers"][2]["versions"][0]["result"] == original_grouped
        assert len(current()["layers"][2]["versions"]) == 2
        record("P03 explicit drill-down and roll-up preserve fixed version and previous result")
        detail(2)
        click("save-component", id=current()["layers"][2]["id"])
        click("save-plan", id=current()["layers"][2]["id"])
        dataset_plan = next(a for a in state()["assets"] if a["kind"] == "plan" and a.get("dataset"))
        dataset_component = next(a for a in state()["assets"] if a["kind"] == "component" and a.get("dataset"))
        click("assets-home")
        click("asset-open", id=dataset_plan["id"])
        page.locator("#replay-input").select_option(json.dumps({"id": dataset["id"], "version": 2}, separators=(",", ":")))
        page.locator("#dataset-replay button[type=submit]").click()
        wait_query()
        assert current()["dataset"] == {"id": dataset["id"], "version": 2}
        assert result()["kpis"] == original_grouped["kpis"]
        click("assets-home")
        click("asset-open", id=dataset_component["id"])
        page.locator("#replay-input").select_option(json.dumps({"id": dataset["id"], "version": 2}, separators=(",", ":")))
        page.locator("#dataset-replay button[type=submit]").click()
        new_component = state()["assets"][0]
        assert new_component["id"] != dataset_component["id"]
        assert new_component["dataset"]["version"] == 2
        assert next(a for a in state()["assets"] if a["id"] == dataset_component["id"]) == dataset_component
        record("P06 dataset plan input replacement and independent component migration preserve originals")


        click("data-home")
        click("browse-source", space="retail")
        click("quality-demo")
        action("quality-export").locator("xpath=ancestor::details[1]").locator("summary").click()
        handoff = download("quality-export", "quality-handoff.txt")
        assert "独立异常演示" in handoff.read_text(encoding="utf-8")
        assert "来源行号" in handoff.read_text(encoding="utf-8")
        click("connection-fail")
        expect(page.locator("#app")).to_contain_text("失败")

        click("connection-file")
        expect(page.locator("#app")).to_contain_text("复用")
        page.locator("#prep-scope").select_option("1109")
        page.locator("#prep-merge").select_option("1110")
        page.locator("#prep-normalize").check()
        page.locator("#prep-name").fill("同源两门店")
        click("dataset-save")
        merged = state()["datasets"][0]
        assert merged["scope"] == "1109|1110"
        assert len(merged["versions"][0]["rows"]) == 48
        original_count = len(state()["datasets"])
        page.locator("#prep-merge").select_option("1109")
        click("dataset-save")
        assert len(state()["datasets"]) == original_count
        page.locator("#dataset-cadence").locator("xpath=ancestor::details[1]").locator("summary").click()
        page.locator("#dataset-cadence").select_option("weekly")
        click("dataset-refresh-plan")
        scheduled = next(d for d in state()["datasets"] if d["id"] == merged["id"])
        assert scheduled["refreshPlan"]["mode"] == "candidate-only"
        click("dataset-diff")
        expect(page.locator("#app")).to_contain_text("新增 0 · 移除 0 · 字段变化 0")
        record("P02/P07 simulated source reuse, disjoint merge, strict conversion, refresh candidate and snapshot diff")
        click("forecast-demo")
        forecast_dataset = state()["datasets"][0]
        assert forecast_dataset["demo"]
        click("dataset-start")
        page.locator("#dataset-field").select_option("value")
        page.locator("details").filter(has=page.locator("#professional-method")).first.evaluate("e => e.open = true")
        page.locator("#professional-method").select_option("forecast")
        click("dataset-professional")
        wait_query()
        forecast = result()
        assert len(forecast["rows"]) == 7
        assert forecast["rows"][-1]["kind"] == "预测"
        assert all(row["kind"] == "观察" for row in forecast["rows"][:-1])
        detail()
        inspect_view("09-forecast")
        record("P04/P07 actual forecast observations, estimate, backtest and quality handoff download")

        click("data-home")
        click("dataset-open", id=dataset["id"])
        page.locator("#dataset-version").select_option("1")
        click("dataset-start")
        page.locator("#dataset-field").select_option("amount")
        page.locator("details").filter(has=page.locator("#professional-method")).first.evaluate("e => e.open = true")
        page.locator("#professional-method").select_option("correlation")
        page.locator("#professional-second").select_option("amountYuan")
        click("dataset-professional")
        wait_query()
        correlation = result()
        assert correlation["conditions"]["method"] == "correlation"
        assert float(correlation["kpis"][1]["value"]) == 1
        assert "因果" in " ".join(correlation["notes"])
        record("P04 paired Pearson correlation with explicit inference limits")
        page.locator("details").filter(has=page.locator("#professional-method")).first.evaluate("e => e.open = true")
        page.locator("#professional-method").select_option("regression")
        click("dataset-professional")
        wait_query()
        assert result(1)["conditions"]["method"] == "regression"
        assert result(1)["kpis"][2]["value"] == "1"
        assert "因果" in " ".join(result(1)["notes"])
        record("P04 actual regression parameters, in-sample evaluation and limits")

        successful = json.loads(json.dumps(current()["layers"][0]))
        for method, required in [("funnel", "有序阶段"), ("retention", "稳定主体"), ("hypothesis", "研究假设")]:
            page.locator("details").filter(has=page.locator("#professional-method")).first.evaluate("e => e.open = true")
            page.locator("#professional-method").select_option(method)
            click("dataset-professional")
            wait_query()
            expect(page.locator(".messages")).to_contain_text(required)
            assert current()["layers"][0] == successful
        record("P04 unmet funnel, retention and hypothesis prerequisites retain successful correlation")


        click("assets-home")
        page.locator("#compose-name").fill("月度专题")
        page.locator("#compose-kind").select_option("project")
        page.locator('input[name=component][value="' + component["id"] + '"]').check()
        page.locator("#compose-asset button[type=submit]").click()
        project = next(a for a in state()["assets"] if a["kind"] == "project")
        click("asset-open", id=project["id"])
        page.locator('input[name=project-reference][value="analysis:' + sid + '"]').check()
        page.locator('input[name=project-reference][value="dataset:' + dataset["id"] + ':2"]').check()
        sessions_before = json.loads(json.dumps(state()["sessions"]))
        page.locator("#project-references button[type=submit]").click()
        revised_project = next(a for a in state()["assets"] if a["id"] == project["id"])
        assert len(revised_project["versions"]) == 2
        assert len(revised_project["versions"][-1]["references"]) == 2
        assert "references" not in revised_project["versions"][0]
        assert state()["sessions"] == sessions_before
        click("project-dataset", id=dataset["id"])
        expect(page.locator("#dataset-version")).to_have_value("2")
        record("P06 project organizes existing analysis and fixed dataset without reexecution")



        click("home")
        click("browse-source", space="retail")
        click("browse-start")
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
        click("report")
        goal_report = json.loads(json.dumps(current()["reports"][-1]))
        detail(0)
        click("edit-result", id=current()["layers"][0]["id"])
        page.locator('#confirm-form [name="scope"]').select_option("1110")
        page.locator("#confirm-form button.primary").click()
        wait_query()
        assert current()["layers"][2]["status"] == "stale"
        assert current()["layers"][1]["status"] == "ready"
        assert current()["reports"][-1] == goal_report
        click("report")
        assert len(current()["reports"][-1]["results"]) == 2
        assert current()["reports"][-1]["summary"]["limits"]
        record("P05/P06 dependency-local invalidation excludes stale net from new report and retains old snapshot")


        click("home")
        click("browse-source", space="retail")
        click("browse-start")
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

        def confirmed_question(text, intent):
            home_ask(text)
            if page.locator("#confirm-form").count():
                expect(page.locator("#confirm-form")).to_contain_text("问题中指定")
                page.locator("#confirm-form button.primary").click()
            wait_query()
            assert result()["intent"] == intent, (text, current())
            assert result()["status"] == "ok"
            if intent == "performance":
                expect(page.locator("#confirm-form")).to_have_count(0)
                assert result()["conditions"]["metric"] == "考核人数"
                assert result()["conditions"]["compare"] == ""
                assert any(key == "rate" for key, label in result()["columns"])
                ask("新增2026年6月全部部门绩效分布")
                expect(page.locator('#confirm-form [name="metric"]')).to_have_value("考核人数")
                expect(page.locator('#confirm-form [name="compare"]')).to_have_value("")
                page.locator("#confirm-form button.primary").click()
                wait_query()
                assert result()["conditions"]["metric"] == "考核人数"

            return result()

        contribution = confirmed_question("比较2026年3月与2026年2月门店1109净记录金额商品变化贡献", "contribution")
        assert sum(row["deltaValue"] for row in contribution["rows"]) == -308480
        confirmed_question("2026年3月门店1109净记录金额每日趋势", "trend")
        inventory = confirmed_question("门店1109库存历史", "inventory")
        assert inventory["conditions"]["inventoryStart"] == ""
        detail()
        inventory_csv = download("csv", "inventory.csv")
        assert len(list(csv.reader(io.StringIO(inventory_csv.read_text(encoding="utf-8-sig")))))-1 == len(inventory["rows"])
        record("P03/P09 retail contribution reconciliation, daily trend and independent inventory CSV")

        click("assets-home")
        plan = next(a for a in state()["assets"] if a["kind"] == "plan" and not a.get("dataset"))
        click("asset-open", id=plan["id"])
        page.locator("#rerun-period").select_option("2026-02")
        page.locator("#asset-rerun button[type=submit]").click()
        wait_query()
        assert result()["kpis"][0]["value"] == "41,235.00"
        assert current()["id"] != sid
        record("P06 reusable retail plan executes new parameters into a new analysis")
        stable = json.loads(json.dumps(current()["layers"][0]["versions"]))
        ask("更新第一个问题，连接失败")
        page.locator("#confirm-form button.primary").click()
        wait_query()
        assert current()["layers"][0]["versions"] == stable
        click("retry")
        wait_query()
        assert len(current()["layers"][0]["versions"]) == len(stable) + 1
        detail()
        click("edit-result", id=current()["layers"][0]["id"])
        page.locator("#confirm-form button.primary").click()
        click("stop")
        page.wait_for_timeout(800)
        assert len(current()["layers"][0]["versions"]) == len(stable) + 1
        session_before_reload = current()
        page.reload(wait_until="networkidle")
        assert current() == session_before_reload
        record("P05 failure retry, stop and late response protection, persisted browser reload")

        click("home")
        click("browse-source", space="retail")
        click("browse-start")
        click("new")
        page.locator("#execution-mode").select_option("dynamic")
        page.locator("#batch-questions").fill("2026年3月门店1109销售金额；2026年3月门店1109退货冲减")
        page.locator("#batch-form button[type=submit]").click()
        wait_batch()
        assert all(task["state"] == "done" for task in current()["workflow"]["tasks"])
        record("P05 dynamic read-only batch executes explicit tasks without a second authorization")


        click("assets-home")
        click("asset-open", id=component["id"])
        page.locator("#asset-recipient").select_option("sales-zhou")
        page.locator("#asset-permissions").select_option("view,edit")
        page.locator("#asset-grant button[type=submit]").click()
        shared_component = next(a for a in state()["assets"] if a["id"] == component["id"])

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
        click("assets-home")
        click("asset-open", id=component["id"])
        expect(page.locator('[data-action="asset-export"]')).to_have_count(0)
        expect(page.locator('[data-action="asset-copy"]')).to_have_count(0)
        expect(page.locator('[data-action="asset-delete"]')).to_have_count(0)
        page.locator("#asset-title").fill("协作复核标题")
        page.locator("#asset-rename button[type=submit]").click()
        edited_component = next(a for a in state()["assets"] if a["id"] == component["id"])
        assert len(edited_component["versions"]) == len(shared_component["versions"]) + 1
        assert edited_component["versions"][:-1] == shared_component["versions"]
        assert edited_component["owner"] == "sales-chen"
        record("P06/P08 explicit shared edit creates version while export, copy and delete stay denied")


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

        for question, intent in [
            ("比较2026年6月与2026年5月全部部门成本构成", "costParts"),
            ("比较2026年6月与2026年5月全部部门组织调整流动", "movements"),
            ("2026年6月全部部门绩效分布", "performance"),
            ("比较2026年6月与2026年5月全部部门人员配置是否合理", "staffing"),
        ]:
            confirmed_question(question, intent)
        click("suggest", index="0")
        page.locator('#confirm-form [name="threshold"]').fill("7")
        page.locator('#confirm-form [name="criteriaText"]').fill("人均成本变动超过7%需要复核，并结合工作量判断")
        page.locator("#confirm-form button.primary").click()
        wait_query()
        assert result(1)["intent"] == "criteria"
        assert result(1)["criteria"]["threshold"] == 7
        assert any(k["label"] == "本期人均综合成本" for k in result(1)["kpis"])
        record("P09 HR cost components, historical organization, performance and editable per-person standard")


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
        admin = ctx.new_page()
        admin.on("pageerror", lambda error: errors.append(str(error)))
        admin.goto(BASE, wait_until="networkidle")
        admin.locator('[data-action="login"][data-id="sales-lin"]').click()
        admin.locator('[data-action="permissions-home"]').click()
        admin.locator("#source-member").select_option("sales-chen")
        admin.locator("#source-permission").select_option("ecommerce")
        admin.locator("#source-enable").select_option("revoke")
        detail()
        baseline_versions = json.loads(json.dumps(current()["layers"][0]["versions"]))
        page.clock.install()
        page.clock.pause_at((page.evaluate("Date.now()") + 1000) / 1000)
        click("edit-result", id=current()["layers"][0]["id"])
        page.locator("#confirm-form button.primary").click()
        expect(page.locator('[data-action="stop"]')).to_have_count(1)
        admin.locator("#source-config button[type=submit]").click()
        expect(page.locator(".denied")).to_be_visible()
        expect(page.locator('[data-action="report"]')).to_have_count(0)
        admin.locator("#source-enable").select_option("restore")
        admin.locator("#source-config button[type=submit]").click()
        expect(page.locator(".denied")).to_have_count(0)
        page.clock.run_for(1500)
        assert current()["layers"][0]["versions"] == baseline_versions
        assert current()["layers"][0]["status"] == "ready"
        admin.close()
        record("P08 live cross-tab revocation removes cached results and report export entry")


        page.clock.resume()
        confirmed_question("2026年3月门店1109销售记录", "records")
        expect(page.locator("#confirm-form")).to_have_count(0)
        assert result()["conditions"]["compare"] == ""

        context_id = current()["id"]
        detail()
        click("next")
        expect(page.locator(".pagination").last).to_contain_text("第 2/")
        page.locator("#question").fill("待继续核查的草稿")
        click("data-home")
        click("home")
        click("open", id=context_id)
        page.wait_for_load_state("networkidle")
        expect(page.locator("#question")).to_have_value("待继续核查的草稿")
        expect(page.locator(".result-heading h2")).to_have_text("问题详情")
        expect(page.locator(".pagination").last).to_contain_text("第 2/")
        click("new")
        expect(page.locator("#question")).to_have_value("")
        click("home")
        click("open", id=context_id)
        page.wait_for_load_state("networkidle")
        expect(page.locator("#question")).to_have_value("待继续核查的草稿")
        switch("sales-zhou")
        page.goto(BASE + "/?workspace=retail&analysis=" + context_id)
        expect(page.locator("#question")).to_be_disabled()
        expect(page.locator("#question")).to_have_value("")
        switch("sales-chen")
        page.goto(BASE + "/?workspace=retail&analysis=" + context_id)
        expect(page.locator("#question")).to_have_value("待继续核查的草稿")
        expect(page.locator(".pagination").last).to_contain_text("第 2/")
        capture("10-context-restored")
        record("P01/P03 cross-page draft, selected detail and page restore with identity and analysis isolation")

        versions_before_reload = json.loads(json.dumps(current()["layers"][0]["versions"]))
        page.clock.pause_at((page.evaluate("Date.now()") + 1000) / 1000)
        click("edit-result", id=current()["layers"][0]["id"])
        page.locator("#confirm-form button.primary").click()
        expect(page.locator('[data-action="stop"]')).to_have_count(1)
        page.reload(wait_until="networkidle")
        assert current()["layers"][0]["status"] == "ready"
        assert current()["layers"][0]["versions"] == versions_before_reload
        expect(page.locator('[data-action="stop"]')).to_have_count(0)
        page.clock.run_for(1500)
        assert current()["layers"][0]["versions"] == versions_before_reload
        page.clock.resume()
        page.evaluate("""() => {
            const db = JSON.parse(localStorage.getItem('noema-prototype-v3'));
            const id = new URLSearchParams(location.search).get('analysis');
            const layer = db.sessions.find(s => s.id === id).layers[0];
            layer.status = 'running';
            delete layer.runningPreviousStatus;
            localStorage.setItem('noema-prototype-v3', JSON.stringify(db));
        }""")
        page.reload(wait_until="networkidle")
        assert current()["layers"][0]["status"] == "stale"
        assert current()["layers"][0]["versions"] == versions_before_reload
        page.clock.pause_at((page.evaluate("Date.now()") + 1000) / 1000)
        click("new")
        ask("2026年3月门店1109净记录金额")
        expect(page.locator('[data-action="stop"]')).to_have_count(1)
        page.reload(wait_until="networkidle")
        assert current()["layers"][0]["status"] == "stopped"
        assert current()["layers"][0]["versions"] == []
        page.clock.resume()
        record("P05 single-query reload recovers the prior successful state and drops interrupted execution")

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
