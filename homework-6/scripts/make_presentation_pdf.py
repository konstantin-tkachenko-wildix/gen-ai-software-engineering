#!/usr/bin/env python3
"""Render docs/presentation.md to docs/presentation.pdf.

A deliberately small Markdown-to-PDF converter covering the subset a slide deck needs: headings,
bullets, fenced code, simple tables, and `---` as a slide break. Not a general Markdown engine —
anything outside that subset is rendered as plain text rather than silently dropped.

Requires reportlab (pure pip, no system dependencies)::

    python scripts/make_presentation_pdf.py
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOURCE = DOCS / "presentation.md"
TARGET = DOCS / "presentation.pdf"

INK = colors.HexColor("#1a1a2e")
ACCENT = colors.HexColor("#0f6fc5")
MUTED = colors.HexColor("#5a6472")
CODE_BG = colors.HexColor("#f4f6f8")
RULE = colors.HexColor("#d9dee5")


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontSize=26, leading=31,
                             textColor=INK, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=18, leading=23,
                             textColor=ACCENT, spaceBefore=10, spaceAfter=7),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontSize=13, leading=17,
                             textColor=INK, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("body", parent=base["BodyText"], fontSize=10.5, leading=15,
                               textColor=INK, alignment=TA_LEFT, spaceAfter=5),
        "bullet": ParagraphStyle("bullet", parent=base["BodyText"], fontSize=10.5, leading=15,
                                 textColor=INK, leftIndent=12, bulletIndent=3, spaceAfter=3),
        "code": ParagraphStyle("code", fontName="Courier", fontSize=8.4, leading=11,
                               textColor=INK, backColor=CODE_BG, borderPadding=6,
                               leftIndent=4, spaceBefore=4, spaceAfter=6),
        "cell": ParagraphStyle("cell", fontSize=9, leading=12, textColor=INK),
        "cellhead": ParagraphStyle("cellhead", fontSize=9, leading=12, textColor=colors.white),
    }


def inline(text: str) -> str:
    """Markdown inline emphasis to reportlab markup. Escapes first so source markup can't inject."""
    out = html.escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", out)
    out = re.sub(r"`(.+?)`", r'<font face="Courier" size="9.5">\1</font>', out)
    out = re.sub(r"\[(.+?)\]\((.+?)\)", r'<link href="\2" color="#0f6fc5">\1</link>', out)
    return out


def build_table(rows: list[str], st: dict) -> Table | None:
    parsed = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    # Drop the |---|---| separator row.
    parsed = [r for r in parsed if not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c)]
    if len(parsed) < 2:
        return None

    width = max(len(r) for r in parsed)
    data = []
    for i, row in enumerate(parsed):
        row = row + [""] * (width - len(row))
        style = st["cellhead"] if i == 0 else st["cell"]
        data.append([Paragraph(inline(c), style) for c in row])

    table = Table(data, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
        ("GRID", (0, 0), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def convert(markdown: str, st: dict) -> list:
    flow: list = []
    lines = markdown.splitlines()
    i = 0
    first_slide = True

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Slide break
        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", stripped):
            flow.append(PageBreak())
            i += 1
            continue

        # Fenced code
        if stripped.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            if block:
                body = "<br/>".join(
                    html.escape(b).replace(" ", "&nbsp;") or "&nbsp;" for b in block
                )
                flow.append(Paragraph(body, st["code"]))
            continue

        # Table
        if stripped.startswith("|") and stripped.endswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            table = build_table(rows, st)
            if table is not None:
                flow.append(Spacer(1, 3 * mm))
                flow.append(table)
                flow.append(Spacer(1, 3 * mm))
            continue

        # Headings
        heading = re.match(r"^(#{1,6})\s+(.*)", stripped)
        if heading:
            level = len(heading.group(1))
            text = inline(heading.group(2))
            if level == 1:
                if not first_slide:
                    flow.append(PageBreak())
                flow.append(Paragraph(text, st["h1"]))
                first_slide = False
            else:
                flow.append(Paragraph(text, st["h2" if level == 2 else "h3"]))
            i += 1
            continue

        # Bullets and numbered items
        bullet = re.match(r"^\s*([-*+]|\d+\.)\s+(.*)", line)
        if bullet:
            marker = "•" if bullet.group(1) in "-*+" else bullet.group(1)
            indent = (len(line) - len(line.lstrip())) // 2
            style = ParagraphStyle(
                f"b{indent}", parent=st["bullet"], leftIndent=12 + indent * 12,
                bulletIndent=3 + indent * 12,
            )
            flow.append(Paragraph(inline(bullet.group(2)), style, bulletText=marker))
            i += 1
            continue

        if not stripped:
            flow.append(Spacer(1, 2.5 * mm))
            i += 1
            continue

        flow.append(Paragraph(inline(stripped), st["body"]))
        i += 1

    return flow


def footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.4)
    canvas.line(18 * mm, 14 * mm, doc.pagesize[0] - 18 * mm, 14 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 9 * mm, "Transaction Processing Pipeline — Konstantin Tkachenko")
    canvas.drawRightString(doc.pagesize[0] - 18 * mm, 9 * mm, str(doc.page))
    canvas.restoreState()


def main() -> int:
    if not SOURCE.exists():
        print(f"missing source: {SOURCE}", file=sys.stderr)
        print("The doc-writer agent produces docs/presentation.md.", file=sys.stderr)
        return 1

    st = styles()
    flow = convert(SOURCE.read_text(encoding="utf-8"), st)
    if not flow:
        print("source produced no content", file=sys.stderr)
        return 1

    SimpleDocTemplate(
        str(TARGET),
        pagesize=landscape(A4),
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=15 * mm, bottomMargin=18 * mm,
        title="Transaction Processing Pipeline",
        author="Konstantin Tkachenko",
    ).build(flow, onFirstPage=footer, onLaterPages=footer)

    print(f"wrote {TARGET} ({TARGET.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
