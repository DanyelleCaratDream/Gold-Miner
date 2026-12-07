# -*- coding: utf-8 -*-
"""把 技术文档.md 转成排版好的 技术文档.docx（python-docx）。"""
import re
import sys
import unicodedata
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SRC = r"D:\Gold-Miner\技术文档.md"
DST = r"D:\Gold-Miner\技术文档.docx"

EA_BODY = "宋体"
EA_HEAD = "微软雅黑"
MONO = "Consolas"
MONO_EA = "NSimSun"

INK = "1F1F1F"
INK_SOFT = "3C3C3C"
MUTED = "6B6B6B"
ACCENT = "B45309"      # 琥珀，呼应项目配色，仅用于少量强调
RULE = "D8D2C8"
CODE_BG = "F6F4EF"
QUOTE_BG = "FBF7EE"
HEAD_BG = "EFEAE1"

P_PR_BEFORE = ("w:tabs", "w:spacing", "w:ind", "w:contextualSpacing",
               "w:jc", "w:rPr", "w:sectPr", "w:pPrChange")


# ---------------------------------------------------------------- xml helpers
def _insert(parent, el, before_tags):
    for tag in before_tags:
        found = parent.find(qn(tag))
        if found is not None:
            found.addprevious(el)
            return
    parent.append(el)


def set_font(run, ascii_font, ea_font, size, bold=False, italic=False, color=INK):
    run.font.name = ascii_font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:cs"), ascii_font)
    rFonts.set(qn("w:eastAsia"), ea_font)


def shade_run(run, fill):
    rPr = run._element.get_or_add_rPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    rPr.append(shd)


def shade_para(par, fill):
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    _insert(pPr, shd, P_PR_BEFORE)


def para_border(par, edge, color=RULE, sz=6, space=6):
    pPr = par._p.get_or_add_pPr()
    pBdr = pPr.find(qn("w:pBdr"))
    if pBdr is None:
        pBdr = OxmlElement("w:pBdr")
        _insert(pPr, pBdr, P_PR_BEFORE)
    el = OxmlElement("w:" + edge)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    pBdr.append(el)


def shade_cell(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    _insert(tcPr, shd, ("w:noWrap", "w:tcMar", "w:vAlign", "w:hideMark"))


def cell_borders(cell, color="DCD6CB", sz=4):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    _insert(tcPr, borders, ("w:shd", "w:noWrap", "w:tcMar", "w:vAlign"))


def keep_with_next(par):
    pPr = par._p.get_or_add_pPr()
    el = OxmlElement("w:keepNext")
    _insert(pPr, el, ("w:pBdr", "w:shd", "w:tabs", "w:spacing", "w:ind",
                      "w:jc", "w:rPr", "w:sectPr"))


def add_page_field(par):
    run = par.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), " PAGE ")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    run._element.addprevious(fld)


# ---------------------------------------------------------------- inline md
TOKEN = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def add_inline(par, text, size=10.5, color=INK, ea=EA_BODY, mono_color="8A3B00"):
    for piece in TOKEN.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            r = par.add_run(piece[2:-2])
            set_font(r, EA_HEAD, ea, size, bold=True, color=color)
        elif piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
            r = par.add_run(piece[1:-1])
            set_font(r, MONO, MONO_EA, size - 0.8, color=mono_color)
            shade_run(r, "F1EDE4")
        elif piece.startswith("[") and "](" in piece:
            label = piece[1:piece.index("](")]
            r = par.add_run(label)
            set_font(r, EA_HEAD, ea, size, color=color)
        else:
            r = par.add_run(piece)
            set_font(r, EA_HEAD, ea, size, color=color)


def body_para(doc, space_after=5, indent=0.0, line=17):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = Pt(line)
    if indent:
        pf.left_indent = Cm(indent)
    return p


# ---------------------------------------------------------------- blocks
def display_width(s):
    w = 0
    for ch in s:
        w += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return w


def align_diagram(lines):
    """把以 │ 结尾的行补空格到所在方框的宽度，修正框线错位。"""
    out = []
    box_w = None
    for line in lines:
        raw = line.rstrip()
        stripped = raw.strip()
        if stripped.startswith("┌") or stripped.startswith("╔"):
            box_w = display_width(raw)
            out.append(raw)
            continue
        if box_w and raw.endswith("│") and display_width(raw) < box_w:
            raw = raw[:-1] + " " * (box_w - display_width(raw)) + "│"
        out.append(raw)
    return out


def add_code_block(doc, lines):
    if any("│" in ln for ln in lines):
        lines = align_diagram(lines)
    last = len(lines) - 1
    keep_all = len(lines) <= 20
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = Pt(13)
        pf.left_indent = Cm(0.2)
        pf.right_indent = Cm(0.1)
        if keep_all:
            pf.keep_together = True
        pf.keep_with_next = i < 2 or (keep_all and i < last)
        shade_para(p, CODE_BG)
        if i == 0:
            para_border(p, "top", color="E4DDD1", sz=6, space=4)
        if i == last:
            para_border(p, "bottom", color="E4DDD1", sz=6, space=4)
        r = p.add_run(line if line else " ")
        set_font(r, MONO_EA, MONO_EA, 9.5, color="33302B")
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 1.0
    spacer.add_run("").font.size = Pt(4)


def add_table(doc, rows):
    header, body = rows[0], rows[1:]
    table = doc.add_table(rows=1 + len(body), cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = True
    for j, text in enumerate(header):
        cell = table.rows[0].cells[j]
        cell.text = ""
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = Pt(14)
        add_inline(p, text, size=9.5, color=INK)
        for r in p.runs:
            r.font.bold = True
        shade_cell(cell, HEAD_BG)
        cell_borders(cell)
    for i, row in enumerate(body, start=1):
        for j in range(len(header)):
            text = row[j] if j < len(row) else ""
            cell = table.rows[i].cells[j]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.line_spacing = Pt(14)
            add_inline(p, text, size=9.5, color=INK_SOFT)
            cell_borders(cell)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_quote(doc, lines):
    p = body_para(doc, space_after=6, indent=0.35, line=16)
    shade_para(p, QUOTE_BG)
    para_border(p, "left", color="D9A24A", sz=12, space=8)
    add_inline(p, " ".join(lines), size=10, color=MUTED)
    for r in p.runs:
        r.font.italic = True


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing = Pt(17)
    add_inline(p, text, size=10.5)


def add_numbered(doc, marker, text):
    p = body_para(doc, space_after=2, indent=0.0, line=17)
    pf = p.paragraph_format
    pf.left_indent = Cm(0.9)
    pf.first_line_indent = Cm(-0.55)
    r = p.add_run(marker + " ")
    set_font(r, EA_HEAD, EA_HEAD, 10.5, bold=True, color=INK)
    add_inline(p, text, size=10.5)


def add_heading(doc, text, level):
    text = re.sub(r"^[\U0001F000-\U0001FAFF\u2190-\u2BFF\uFE0F\u2600-\u27BF]+\s*", "", text)
    p = doc.add_paragraph()
    pf = p.paragraph_format
    if level == 1:
        pf.space_before = Pt(20)
        pf.space_after = Pt(9)
        pf.line_spacing = Pt(21)
        keep_with_next(p)
        para_border(p, "bottom", color=RULE, sz=6, space=4)
        size, color = 15, INK
    elif level == 2:
        pf.space_before = Pt(13)
        pf.space_after = Pt(5)
        pf.line_spacing = Pt(18)
        keep_with_next(p)
        size, color = 12, "2A2A2A"
    else:
        pf.space_before = Pt(9)
        pf.space_after = Pt(3)
        pf.line_spacing = Pt(16)
        keep_with_next(p)
        size, color = 10.5, ACCENT
    add_inline(p, text, size=size, color=color)
    for r in p.runs:
        r.font.bold = True
        set_font(r, EA_HEAD, EA_HEAD, size, bold=True, color=color)
    return p


# ---------------------------------------------------------------- driver
def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_sep(line):
    s = line.strip()
    return bool(re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?", s))


def main():
    with open(SRC, encoding="utf-8") as f:
        raw = f.read()
    lines = raw.split("\n")

    doc = Document()

    # page setup
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.3)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.4)
    sec.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.size = Pt(10.5)
    normal.font.name = EA_HEAD
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), EA_BODY)

    # footer: title + page number
    footer = sec.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    tab_stops = fp.paragraph_format.tab_stops
    tab_stops.clear_all()
    tab_stops.add_tab_stop(Cm(16.2), WD_TAB_ALIGNMENT.RIGHT)
    r = fp.add_run("黄金矿工大逃亡 · 技术文档")
    set_font(r, EA_HEAD, EA_HEAD, 8.5, color="9A9384")
    r2 = fp.add_run("\t")
    set_font(r2, EA_HEAD, EA_HEAD, 8.5, color="9A9384")
    add_page_field(fp)
    for run in fp.runs:
        if run.text == "1":
            set_font(run, EA_HEAD, EA_HEAD, 8.5, color="9A9384")

    i = 0
    title_done = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            i += 1
            continue

        if stripped.startswith("# ") and not title_done:
            text = stripped[2:].strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(30)
            p.paragraph_format.space_after = Pt(4)
            add_inline(p, text, size=22, color=INK)
            for r in p.runs:
                set_font(r, EA_HEAD, EA_HEAD, 22, bold=True, color=INK)
            sub = doc.add_paragraph()
            sub.paragraph_format.space_before = Pt(0)
            sub.paragraph_format.space_after = Pt(16)
            r = sub.add_run("Gold Mine Escape  ·  Python + HTML 双版本实现")
            set_font(r, EA_HEAD, EA_HEAD, 10, color=MUTED)
            para_border(sub, "bottom", color="C89B4A", sz=8, space=10)
            title_done = True
            i += 1
            continue

        if stripped.startswith("```"):
            fence = stripped[:3]
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i].rstrip())
                i += 1
            i += 1
            while block and not block[0].strip():
                block.pop(0)
            while block and not block[-1].strip():
                block.pop()
            add_code_block(doc, block)
            continue

        if stripped.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            rows = []
            for tl in table_lines:
                if is_sep(tl):
                    continue
                rows.append(split_row(tl))
            if rows:
                add_table(doc, rows)
            continue

        if stripped.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            add_quote(doc, [q for q in quote if q])
            continue

        if stripped.startswith("#### "):
            add_heading(doc, stripped[5:].strip(), 3)
            i += 1
            continue
        if stripped.startswith("### "):
            add_heading(doc, stripped[4:].strip(), 2)
            i += 1
            continue
        if stripped.startswith("## "):
            add_heading(doc, stripped[3:].strip(), 1)
            i += 1
            continue

        m = re.match(r"^(\d+\.)\s+(.*)$", stripped)
        if m:
            add_numbered(doc, m.group(1), m.group(2))
            i += 1
            continue

        if stripped.startswith("- "):
            add_bullet(doc, stripped[2:].strip())
            i += 1
            continue

        if stripped.startswith("*") and stripped.endswith("*") and len(stripped) > 2:
            p = body_para(doc, space_after=4, line=1.4)
            para_border(p, "top", color=RULE, sz=4, space=8)
            add_inline(p, stripped.strip("*"), size=9, color=MUTED)
            for r in p.runs:
                r.font.italic = True
            i += 1
            continue

        # ordinary paragraph: merge consecutive plain lines
        buf = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith(("#", "|", ">", "```", "- ", "---"))
                    or re.match(r"^\d+\.\s", nxt)):
                break
            buf.append(nxt)
            i += 1
        p = body_para(doc)
        add_inline(p, "".join(buf))

    doc.core_properties.title = "黄金矿工大逃亡 — 技术文档"
    doc.core_properties.subject = "Gold Mine Escape 技术文档（Python + HTML 双版本）"
    doc.save(DST)
    print("saved:", DST)


if __name__ == "__main__":
    main()
