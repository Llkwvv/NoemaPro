#!/usr/bin/env python3
"""Generate the approved FDE board, then add project-specific journey grouping."""
import argparse
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CSS = "\n/* Noema project reading groups: keep the approved three-column cards. */\n.journey-nav{display:flex;flex-wrap:wrap;gap:8px 12px;padding:14px 18px;margin:0 0 18px;border:1px solid #e1e5df;border-radius:13px;background:#f5f7f2;color:#3d5845;align-items:center}\n.journey-nav strong{font-size:14px;font-weight:650;margin-right:8px}\n.journey-nav a{font-size:calc(13px * var(--scale));line-height:1.5;color:#355747;text-decoration:none;border-bottom:1px solid #b9cbbd;padding:3px 1px}\n.journey-nav a:focus-visible{outline:2px solid #486d55;outline-offset:4px}\n.journey-group{grid-column:1/-1;margin:13px 10px 0;padding:14px 18px;background:#f0f4ef;border:1px solid #dce6dc;border-radius:11px;scroll-margin-top:16px;color:#243d30}\n.journey-group h2{font-size:calc(19px * var(--scale));line-height:1.4;font-weight:650;margin:0;display:flex;gap:11px;align-items:baseline;flex-wrap:wrap}\n.journey-group h2 span{font-size:calc(13px * var(--scale));font-weight:500;color:#627667}\n.journey-group p{font-size:calc(14px * var(--scale));line-height:1.6;color:#56685b;margin:5px 0 0}\n.journey-group .group-range{margin-left:auto;white-space:nowrap}\n@media(max-width:1050px){.journey-group{margin:12px 0 12px}.journey-nav{padding:12px}.journey-group .group-range{margin-left:0}}\n"
BOARD = "<section class=\"board\" aria-label=\"客户痛点、对应功能与预期效果\">"
ARTICLE = re.compile(r'<article id="([^"]+)" class="requirement-row"[\s\S]*?</article>')

def add_groups(page, data):
    groups = data["groups"]
    rows = [r["id"] for r in data["rows"]]
    ordered = [rid for group in groups for rid in group["row_ids"]]
    if ordered != rows or len(set(ordered)) != len(rows):
        raise ValueError("Group IDs must cover each row exactly once in reading order")
    if len({g["id"] for g in groups}) != len(groups) or any(
        not re.fullmatch(r"[A-Za-z0-9_-]+", g["id"]) or not g["row_ids"] for g in groups
    ):
        raise ValueError("Invalid group IDs or empty group")
    if [m.group(1) for m in ARTICLE.finditer(page)] != rows:
        raise ValueError("Generated row order differs from grouped data")
    esc = html.escape
    nav = '<nav class="journey-nav" aria-label="业务阅读目录"><strong>按业务旅程阅读</strong>'
    headers = {}
    pos = 1
    for i, g in enumerate(groups, 1):
        gid = g["id"]
        title, description = esc(g["title"]), esc(g["description"])
        count = len(g["row_ids"])
        last = pos + count - 1
        nav += f'<a href="#journey-{gid}">{i:02d} {title}</a>'
        headers[g["row_ids"][0]] = (
            f'<header class="journey-group" id="journey-{gid}"><h2><span>{i:02d}</span>'
            f'{title}<span class="group-range">{pos:02d}–{last:02d} · {count} 组</span>'
            f'</h2><p>{description}</p></header>\n'
        )
        pos = last + 1
    nav += '</nav>\n'
    if page.count(BOARD) != 1 or page.count("</style>") != 1:
        raise ValueError("Approved template structure changed; review the adapter")
    page = ARTICLE.sub(lambda m: headers.get(m.group(1), "") + m.group(0), page)
    return page.replace(BOARD, nav + "  " + BOARD, 1).replace("</style>", CSS + "</style>", 1)

def main():
    here = Path(__file__).resolve().parent
    repo = here.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=here / "board-data.json")
    parser.add_argument("--output", type=Path, default=here / "index.html")
    parser.add_argument("--generator", type=Path, default=repo / ".agents/skills/review-project-requirements/scripts/build_board.py")
    args = parser.parse_args()
    source = args.input.resolve()
    data = json.loads(source.read_text(encoding="utf-8"))
    output = args.output.resolve()
    protected = {source, *((source.parent / s["path"]).resolve() for s in data["sources"])}
    if output in protected:
        raise ValueError("Output must not overwrite source files")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "board.html"
        subprocess.run([sys.executable, str(args.generator.resolve()), "--input", str(source), "--output", str(base)], check=True)
        page = add_groups(base.read_text(encoding="utf-8"), data)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(f"Generated {len(data['rows'])} rows in {len(data['groups'])} groups: {output}")

if __name__ == "__main__":
    main()
