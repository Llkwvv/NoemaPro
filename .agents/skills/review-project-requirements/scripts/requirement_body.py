"""Conservative Markdown evidence checks; never infer business meaning or approval."""
import re
from pathlib import Path

# Stable heading IDs in the documented normalization format; compact IDs such
# as N01/R1 are also supported. Arbitrary prose/section/page locators stay manual.
ID = r"[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*"
TOKEN = re.compile(r"(?<![A-Za-z0-9_-])(" + ID + r")(?![A-Za-z0-9_-])")
HEADING = re.compile(r"^[ ]{0,3}(#{1,6})[ \t]+(.+?)\s*#*\s*$")
PLACEHOLDER = re.compile(
    r"(?:todo|tbd|tbc|n/?a|placeholder|待补充(?:正文|内容|规则|需求|细节)?|"
    r"待填写|待完善|待整理|待确认|待核实|未填写|未补充|暂无(?:正文|内容|资料)?|"
    r"占位(?:符|内容|正文)?|略|同上|见原文|详见原文|详见|参见|参考|见|原文|来源|链接|"
    r"see(?: source| original| reference| link)?|to be (?:added|filled|confirmed|determined))",
    re.I,
)
SOURCE_META = re.compile(
    r"^(?:来源(?:定位|路径|链接|文件|编号|说明)?|原文(?:定位|链接|路径)?|"
    r"直接来源|上游来源|引用(?:定位|链接|路径)?|证据(?:定位|链接|路径)|"
    r"条目编号|文档编号|稳定编号|编号|source(?:[_ -](?:sha256|date|location|path|url|id))?|"
    r"reference(?: location)?|id|sha-?256)\s*[:：]", re.I,
)
STATUS_META = re.compile(
    r"^(?:性质|状态|确认状态|status|type)\s*[:：]\s*"
    r"(?:已确认|已批准|未确认|待确认|待核实|未标注|建议|讨论稿|草案|"
    r"客户需求|业务约定|沟通记录|confirmed|approved|pending|draft|unknown)\s*[。.!！]?$", re.I,
)
LINK = re.compile(r"!?\[[^\]\n]*\]\([^\n]*?\)|!?\[[^\]\n]*\]\[[^\]\n]*\]|<https?://[^>]+>|https?://\S+", re.I)
ANCHOR = re.compile(r"<a\b[^>]*>\s*</a\s*>", re.I)
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
BARE_SOURCE = re.compile(r"(?:[.]{0,2}[/\\])?[^\s]+\.(?:md|markdown|pdf|docx?|xlsx?|pptx?|txt)(?:#[^\s]+)?", re.I)


def stable_id(value):
    return bool(re.fullmatch(ID, value) and any(c.isdigit() for c in value))


def heading_id(title):
    # Recognize only a leading whole token, not an ID buried in heading prose.
    title = title.strip().lstrip("\x60*")
    match = re.match(ID + r"(?=$|[\s:：、.）)\x60*])", title)
    return match.group(0).casefold() if match and stable_id(match.group(0)) else None


def markdown_lines(text):
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                lines = [""] * (i + 1) + lines[i + 1:]
                break
    # Remove comments while preserving the number of lines for diagnostics.
    return re.sub(r"<!--[\s\S]*?-->", lambda m: "\n" * m.group(0).count("\n"),
                  "\n".join(lines)).splitlines()


def has_body_line(line):
    line = ANCHOR.sub("", line).strip()
    if not line or HEADING.match(line) or re.fullmatch(r"[\s|:_*~#=.\-—…·\x60]+", line):
        return False
    if re.match(r"^\s*(?:\[[^\]]+\]:|</?[A-Za-z][^>]*>\s*$)", line):
        return False
    line = re.sub(r"^(?:>\s*|[-+*]\s+|\d+[.)、]\s*|\[[ xX]\]\s*)+", "", line)
    line = line.replace("**", "").replace("__", "").strip()
    if SOURCE_META.match(line) or STATUS_META.fullmatch(line):
        return False
    # Strip pure citation links, HTML tags and naked IDs, not surrounding prose.
    line = LINK.sub("", line)
    line = re.sub(r"<[^>]*>", "", line).strip()
    line = re.sub(r"^[\s\x60*_\[\]{}()（）:：;；,.，。!?！？\-—…]+|[\s\x60*_\[\]{}()（）:：;；,.，。!?！？\-—…]+$", "", line)
    if not line or PLACEHOLDER.fullmatch(line) or BARE_SOURCE.fullmatch(line):
        return False
    pieces = re.split(r"[\s,，、;；/]+", line)
    if all(stable_id(p) for p in pieces if p):
        return False
    return any(c.isalnum() for c in line)


def inspect_markdown(text):
    """Return explicit entry spans, structural body flags and source line numbers.

    A parent entry can contain substantive nested subsections. Empty child
    entries are still reported separately. No minimum length or word count.
    """
    lines = markdown_lines(text)
    # Markdown table headings and separators describe schema, not business data.
    table_headers = {i for i in range(1, len(lines)) if "|" in lines[i - 1] and TABLE_RULE.fullmatch(lines[i])}
    headings = []
    body_lines = []
    fence = None
    for number, line in enumerate(lines, 1):
        marker = re.match(r"^[ ]{0,3}(\x60{3,}|~{3,})", line)
        if marker:
            run = marker.group(1)
            if fence is None:
                fence = run
            elif run[0] == fence[0] and len(run) >= len(fence) and not line[marker.end():].strip():
                fence = None
            continue
        if fence is None:
            h = HEADING.match(line)
            if h:
                headings.append((number, len(h.group(1)), heading_id(h.group(2))))
                continue
        if fence is None and (number in table_headers or TABLE_RULE.fullmatch(line)):
            continue
        if fence is None and line.strip().startswith("|") and line.strip().endswith("|"):
            cells = line.strip().strip("|").split("|")
            if any(has_body_line(cell) for cell in cells):
                body_lines.append(number)
        elif has_body_line(line):
            body_lines.append(number)
    entries = {}
    for i, (number, level, key) in enumerate(headings):
        if key is None:
            continue
        end = next((n for n, lev, _ in headings[i + 1:] if lev <= level), len(lines) + 1)
        entries.setdefault(key, []).append({"line": number, "has_body": any(number < b < end for b in body_lines)})
    return {"has_body": bool(body_lines), "entries": entries}


def inspect_file(path):
    return inspect_markdown(Path(path).read_text(encoding="utf-8-sig"))


def verify_document(path):
    result = inspect_file(path)
    if not result["has_body"]:
        raise ValueError(f"normalization Markdown has no substantive body: {path}")
    for key, occurrences in result["entries"].items():
        if len(occurrences) != 1:
            raise ValueError(f"duplicate stable entry {key}: {path}")
        entry = occurrences[0]
        if not entry["has_body"]:
            raise ValueError(f"empty or placeholder-only entry {key} at line {entry['line']}: {path}")
    return result


def verify_reference(path, location, inspected):
    """Check actual Markdown and machine-resolvable stable entry references.

    For legacy free-text locators, PDF/page references and nonstandard IDs the
    Agent must inspect the actual referenced passage; success is structural.
    """
    if inspected is None:
        return
    if not inspected["has_body"]:
        raise ValueError(f"referenced Markdown has no substantive body: {path}")
    entries = inspected["entries"]
    tokens = [m.group(1).casefold() for m in TOKEN.finditer(location) if stable_id(m.group(1))]
    selected = [key for key in tokens if key in entries]
    # A leading stable identifier in the same document-ID family must exist.
    # Secondary labels such as AC-03 inside a section are not heading IDs.
    leading = re.match(r"^\s*(?:#)?(" + ID + r")(?=$|[\s:：,，、.;；])", location)
    if leading and stable_id(leading.group(1)) and entries:
        key = leading.group(1).casefold()
        def family(value):
            return re.sub(r"\d+$", "", value)
        if key not in entries and any(family(e) == family(key) for e in entries):
            raise ValueError(f"referenced stable entry not found {key}: {path}")
    for key in set(selected):
        occurrences = entries[key]
        if len(occurrences) != 1:
            raise ValueError(f"ambiguous referenced stable entry {key}: {path}")
        if not occurrences[0]["has_body"]:
            raise ValueError(f"referenced entry has no substantive body {key} at line {occurrences[0]['line']}: {path}")
