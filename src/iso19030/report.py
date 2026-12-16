"""report.html: the markdown report of a run as one self-contained page.

The page has the figures embedded, so it can be sent on its own and opened in
any browser. Only the markdown that Result.report writes is handled: headings,
paragraphs, lists, tables, images and italic captions.
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path

CSS = """
body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #191919; background: #ffffff;
       max-width: 1100px; margin: 2rem auto; padding: 0 1.5rem; line-height: 1.5; font-size: 15px; }
h1 { font-size: 1.6rem; margin-bottom: 0.2rem; }
h2 { font-size: 1.2rem; margin-top: 2.2rem; border-bottom: 1px solid #e6e6e6; padding-bottom: 0.3rem; }
p.caption { color: #666666; font-size: 0.85rem; margin-top: 0.2rem; }
img { max-width: 100%; height: auto; display: block; margin-top: 1rem; }
table { border-collapse: collapse; margin: 0.8rem 0; font-size: 0.85rem; width: 100%; }
th, td { border-bottom: 1px solid #e6e6e6; padding: 0.35rem 0.6rem; text-align: left; vertical-align: top; }
th { background: #f6f6f6; font-weight: 600; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
li { margin: 0.2rem 0; }
"""

_IMAGE = re.compile(r"^!\[(?P<alt>[^\]]*)\]\((?P<src>[^)]+)\)$")


def _inline(text: str) -> str:
    out = html.escape(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def _table(rows: list[str]) -> str:
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, align, body = cells[0], cells[1], cells[2:]
    right = [a.endswith(":") for a in align]
    th = "".join(f'<th class="num">{_inline(h)}</th>' if r else f"<th>{_inline(h)}</th>" for h, r in zip(head, right))
    trs = []
    for row in body:
        tds = "".join(f'<td class="num">{_inline(c)}</td>' if r else f"<td>{_inline(c)}</td>"
                      for c, r in zip(row, right))
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def _image(alt: str, src: str, base: Path) -> str:
    path = base / src
    if path.is_file():
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        src = f"data:image/png;base64,{data}"
    return f'<img alt="{html.escape(alt)}" src="{src}">'


def markdown_to_html(markdown: str, base: str | Path, title: str = "ISO 19030 report") -> str:
    """Render the report's markdown as a standalone HTML page; images under ``base`` are embedded."""
    base = Path(base)
    lines = markdown.splitlines()
    parts: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
        elif line.startswith("## "):
            parts.append(f"<h2>{_inline(line[3:])}</h2>")
            i += 1
        elif line.startswith("# "):
            parts.append(f"<h1>{_inline(line[2:])}</h1>")
            i += 1
        elif line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            parts.append(_table(block))
        elif line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{_inline(lines[i][2:])}</li>")
                i += 1
            parts.append(f"<ul>{''.join(items)}</ul>")
        elif _IMAGE.match(line):
            m = _IMAGE.match(line)
            parts.append(_image(m["alt"], m["src"], base))
            i += 1
        elif line.startswith("*") and line.endswith("*") and len(line) > 2:
            parts.append(f'<p class="caption">{_inline(line[1:-1])}</p>')
            i += 1
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "- ", "![")):
                para.append(lines[i].strip())
                i += 1
            parts.append(f"<p>{_inline(' '.join(para))}</p>")
    body = "\n".join(parts)
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n")
