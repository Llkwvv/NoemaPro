"""Exercise the real CLI and templates with generic, source-backed inputs."""
import copy
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GENERATOR = Path(__file__).resolve().parents[1] / "build_board.py"


class BoardHTML(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.rows, self.groups, self.links, self.ids, self.numbers = [], [], [], [], []
        self.number = False
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "article" and attrs.get("class") == "requirement-row":
            self.rows.append((attrs["id"], attrs["data-position"]))
        if tag == "header" and attrs.get("class") == "journey-group":
            self.groups.append(attrs["id"])
        if tag == "a" and attrs.get("href", "").startswith("#journey-"):
            self.links.append(attrs["href"])
        if tag == "span" and attrs.get("class") == "row-number":
            self.number = True

    def handle_data(self, data):
        if self.number:
            self.numbers.append(data)
            self.number = False


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.md"
        self.source.write_bytes(b"Generic evidence: R1, R2, R3")
        self.input = self.root / "board-data.json"
        self.output = self.root / "index.html"
        self.data = {
            "schema_version": 1,
            "project": {"title": "Example", "scope": "Scope", "boundary": "Boundary",
                        "effect_note": "Expected only"},
            "sources": [{"id": "S", "path": "source.md",
                         "sha256": hashlib.sha256(self.source.read_bytes()).hexdigest()}],
            "rows": [
                {"id": rid, "pain": {"title": rid + " pain", "description": "Problem"},
                 "feature": {"title": rid + " feature", "actions": ["Action"]},
                 "effect": {"title": rid + " effect", "description": "Expected"},
                 "references": [{"source": "S", "location": "R" + str(i)}]}
                for i, rid in enumerate(("stable-a", "stable-b", "stable-c"), 1)
            ],
        }
        self.groups = [
            {"id": "work", "title": "Work <&>", "description": "Start & proceed",
             "row_ids": ["stable-a", "stable-b"]},
            {"id": "shared", "title": "Shared", "description": "Across stages",
             "row_ids": ["stable-c"]},
        ]

    def run_board(self, data, ok=True, output=None):
        self.input.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        before = self.input.read_bytes()
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--input", str(self.input),
             "--output", str(output or self.output)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        self.assertEqual(before, self.input.read_bytes())
        if ok:
            return self.output.read_text(encoding="utf-8")
        return result

    def test_legacy_and_grouped_repeat_preserve_rows_sources(self):
        old = self.run_board(self.data)
        legacy = BoardHTML(old)
        self.assertFalse(legacy.groups or legacy.links)
        self.assertIn('class="reading-controls"', old)
        grouped = copy.deepcopy(self.data)
        grouped["groups"] = self.groups
        page = self.run_board(grouped)
        parsed = BoardHTML(page)
        self.assertEqual(parsed.rows, legacy.rows)
        self.assertEqual(parsed.numbers, ["01", "02", "03"])
        self.assertEqual(parsed.groups, ["journey-work", "journey-shared"])
        self.assertEqual(parsed.links, ["#" + gid for gid in parsed.groups])
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        self.assertIn("Work &lt;&amp;&gt;", page)
        self.assertIn("Start &amp; proceed", page)
        self.assertIn("第 01–02 条", page)
        self.assertIn("第 03–03 条", page)
        self.assertIn("不代表产品建设优先级或研发实施依赖", page)
        for row in self.data["rows"]:
            for key in ("pain", "feature", "effect"):
                self.assertIn(row[key]["title"], page)
        self.assertEqual(page, self.run_board(grouped))
        saved = json.loads(self.input.read_text(encoding="utf-8"))
        self.assertEqual(saved["rows"], self.data["rows"])
        self.assertEqual(saved["sources"], self.data["sources"])
        self.assertEqual(saved["groups"], self.groups)

    def test_reorder_uses_same_stable_ids_and_continuous_numbers(self):
        data = copy.deepcopy(self.data)
        data["rows"].reverse()
        data["groups"] = [
            {"id": "one", "title": "Only group", "description": "Read",
             "row_ids": [r["id"] for r in data["rows"]]}
        ]
        data["reading_controls"] = False
        page = self.run_board(data)
        parsed = BoardHTML(page)
        self.assertEqual(parsed.rows, [("stable-c", "1"), ("stable-b", "2"), ("stable-a", "3")])
        self.assertEqual(parsed.numbers, ["01", "02", "03"])
        self.assertNotIn('class="reading-controls"', page)
        self.assertEqual(len(parsed.groups), 1)

    def test_invalid_groups_do_not_overwrite_output(self):
        self.output.write_text("sentinel", encoding="utf-8")
        variants = [None, [], {}, "bad"]
        for key, value in [("row_ids", []), ("row_ids", ["stable-a"]),
                           ("row_ids", ["stable-b", "stable-a"]),
                           ("row_ids", ["stable-a", "stable-a"]),
                           ("row_ids", ["stable-a", "unknown"]),
                           ("row_ids", ["stable-a", {}]),
                           ("id", "bad id"), ("id", "shared"),
                           ("title", " "), ("description", None)]:
            groups = copy.deepcopy(self.groups)
            groups[0][key] = value
            variants.append(groups)
        for groups in variants:
            with self.subTest(groups=groups):
                data = copy.deepcopy(self.data)
                data["groups"] = groups
                self.run_board(data, ok=False)
                self.assertEqual(self.output.read_text(encoding="utf-8"), "sentinel")

    def test_source_validation_and_protection_still_apply(self):
        data = copy.deepcopy(self.data)
        data["groups"] = self.groups
        self.run_board(data)
        original = self.output.read_bytes()
        before = self.source.read_bytes()
        self.run_board(data, ok=False, output=self.source)
        self.assertEqual(self.source.read_bytes(), before)
        self.run_board(data, ok=False, output=self.input)
        broken = copy.deepcopy(data)
        broken["rows"][0]["references"][0]["source"] = "unknown"
        self.run_board(broken, ok=False)
        self.source.write_bytes(b"changed")
        self.run_board(data, ok=False)
        self.assertEqual(self.output.read_bytes(), original)

    def test_reference_body_and_stable_identity_checked_before_output(self):
        data = copy.deepcopy(self.data)
        data["rows"] = [data["rows"][0]]
        data["rows"][0]["references"][0]["location"] = "REQ-001-02 AC-03"
        self.output.write_text("sentinel", encoding="utf-8")
        for body in ("", "来源定位：原文 1 页\n", "[原文](raw.md)\n", "TODO\n", "待补充正文\n",
                     "详见 [原文](raw.md)\n", "../raw.md\n", "## Subheading\n",
                     "| Rule | Value |\n| --- | --- |\n| REQ-001-02 | TODO |\n"):
            with self.subTest(body=body):
                self.source.write_text("# Source\n## REQ-001-01 A\n禁止删除。\n"
                                       "## REQ-001-02 B\n" + body, encoding="utf-8")
                data["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
                p = self.run_board(data, ok=False)
                self.assertIn("referenced entry has no substantive body", p.stderr)
                self.assertEqual(self.output.read_text(encoding="utf-8"), "sentinel")
        self.source.write_text("# Source\n## REQ-001-01 A\n禁止删除。\n"
                               "## REQ-001-02 B\n待确认：是否允许撤回？\n", encoding="utf-8")
        data["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.run_board(data)
        self.source.write_text("# Source\n## REQ-001-02 B\n| Condition | Action |\n| --- | --- |\n| 已取消 | 禁止删除。 |\n", encoding="utf-8")
        data["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.run_board(data)
        data["rows"][0]["references"][0]["location"] = "REQ-001-99"
        self.assertIn("referenced stable entry not found", self.run_board(data, ok=False).stderr)
        data["rows"][0]["references"][0]["location"] = "REQ-001-02"
        self.source.write_text("# Source\n## REQ-001-02 A\n允许撤回。\n## REQ-001-02 B\n禁止删除。\n", encoding="utf-8")
        data["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.assertIn("ambiguous referenced stable entry", self.run_board(data, ok=False).stderr)

    def test_reference_title_only_document_rejected(self):
        self.source.write_text("---\nid: R1\n---\n# Only title\n来源定位：原文\n[原文](raw.md)\n", encoding="utf-8")
        self.data["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.assertIn("referenced Markdown has no substantive body", self.run_board(self.data, ok=False).stderr)
        self.assertFalse(self.output.exists())

    def test_group_anchor_collision(self):
        data = copy.deepcopy(self.data)
        data["rows"][0]["id"] = "journey-work"
        data["groups"] = copy.deepcopy(self.groups)
        data["groups"][0]["row_ids"][0] = "journey-work"
        self.run_board(data, ok=False)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
