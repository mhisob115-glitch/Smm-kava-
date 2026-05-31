#!/usr/bin/env python3
"""Pure-Python Markdown -> PDF converter (no external libraries).

Tailored for KAVA_Voronka_Tizimi_2.0.md. Supports:
- H1/H2/H3 headings
- paragraphs with word wrapping
- bullet and numbered lists
- blockquotes
- tables (| ... |)
- horizontal rules (---)
- **bold** (rendered as bold runs)

Uses the 14 standard PDF fonts (Helvetica family) with WinAnsi encoding,
so no font embedding is needed.
"""

import re

# ---------------------------------------------------------------------------
# Helvetica / Helvetica-Bold character widths (units per 1000, from AFM).
# Index = byte value (WinAnsi). We fill the printable ASCII + common latin-1.
# ---------------------------------------------------------------------------
HELV = {
    ' ':278,'!':278,'"':355,'#':556,'$':556,'%':889,'&':667,"'":191,'(':333,
    ')':333,'*':389,'+':584,',':278,'-':333,'.':278,'/':278,'0':556,'1':556,
    '2':556,'3':556,'4':556,'5':556,'6':556,'7':556,'8':556,'9':556,':':278,
    ';':278,'<':584,'=':584,'>':584,'?':556,'@':1015,'A':667,'B':667,'C':722,
    'D':722,'E':667,'F':611,'G':778,'H':722,'I':278,'J':500,'K':667,'L':556,
    'M':833,'N':722,'O':778,'P':667,'Q':778,'R':722,'S':667,'T':611,'U':722,
    'V':667,'W':944,'X':667,'Y':667,'Z':611,'[':278,'\\':278,']':278,'^':469,
    '_':556,'`':333,'a':556,'b':556,'c':500,'d':556,'e':556,'f':278,'g':556,
    'h':556,'i':222,'j':222,'k':500,'l':222,'m':833,'n':556,'o':556,'p':556,
    'q':556,'r':333,'s':500,'t':278,'u':556,'v':500,'w':722,'x':500,'y':500,
    'z':500,'{':334,'|':260,'}':334,'~':584,
}
HELVB = {
    ' ':278,'!':333,'"':474,'#':556,'$':556,'%':889,'&':722,"'":238,'(':333,
    ')':333,'*':389,'+':584,',':278,'-':333,'.':278,'/':278,'0':556,'1':556,
    '2':556,'3':556,'4':556,'5':556,'6':556,'7':556,'8':556,'9':556,':':333,
    ';':333,'<':584,'=':584,'>':584,'?':611,'@':975,'A':722,'B':722,'C':722,
    'D':722,'E':667,'F':611,'G':778,'H':722,'I':278,'J':556,'K':722,'L':611,
    'M':833,'N':722,'O':778,'P':667,'Q':778,'R':722,'S':667,'T':611,'U':722,
    'V':667,'W':944,'X':667,'Y':667,'Z':611,'[':333,'\\':278,']':333,'^':584,
    '_':556,'`':333,'a':556,'b':611,'c':556,'d':611,'e':556,'f':333,'g':611,
    'h':611,'i':278,'j':278,'k':556,'l':278,'m':889,'n':611,'o':611,'p':611,
    'q':611,'r':389,'s':556,'t':333,'u':611,'v':556,'w':778,'x':556,'y':556,
    'z':500,'{':389,'|':280,'}':389,'~':584,
}
DEFAULT_W = 556

def char_width(ch, bold):
    table = HELVB if bold else HELV
    return table.get(ch, DEFAULT_W)

def text_width(s, size, bold):
    return sum(char_width(c, bold) for c in s) * size / 1000.0

# ---------------------------------------------------------------------------
# Unicode cleanup: map characters not in WinAnsi to safe equivalents.
# ---------------------------------------------------------------------------
REPLACEMENTS = {
    '\u2014':'-', '\u2013':'-', '\u2018':"'", '\u2019':"'",
    '\u201c':'"', '\u201d':'"', '\u2026':'...', '\u2192':'->',
    '\u2193':'|', '\u2191':'^', '\u2265':'>=', '\u2264':'<=',
    '\u00a0':' ', '\u2022':'-', '\u02bb':"'", '\u02bc':"'",
    '\u2b50':'*', '\u2705':'[v]',
}

def clean(s):
    # strip emoji / pictographs and unsupported chars
    out = []
    for ch in s:
        if ch in REPLACEMENTS:
            out.append(REPLACEMENTS[ch])
            continue
        o = ord(ch)
        if o < 0x100:  # latin-1 range OK
            out.append(ch)
        else:
            # drop everything else (emoji, box drawing, etc.)
            pass
    return ''.join(out)

def pdf_escape(s):
    return s.replace('\\', r'\\').replace('(', r'\(').replace(')', r'\)')

# ---------------------------------------------------------------------------
# Page / layout configuration
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = 595.0, 842.0          # A4
MARGIN_L, MARGIN_R = 56.0, 56.0
MARGIN_T, MARGIN_B = 64.0, 56.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

# colors
COL_TEXT = (0.13, 0.13, 0.13)
COL_H1   = (0.55, 0.27, 0.07)   # warm brown
COL_H2   = (0.10, 0.10, 0.10)
COL_H3   = (0.30, 0.30, 0.30)
COL_QUOTE= (0.40, 0.40, 0.40)
COL_RULE = (0.80, 0.80, 0.80)
COL_TBL_HEADER_BG = (0.93, 0.90, 0.86)
COL_TBL_LINE = (0.75, 0.72, 0.68)
COL_ACCENT = (0.55, 0.27, 0.07)

class Page:
    def __init__(self):
        self.ops = []
    def add(self, s):
        self.ops.append(s)

class PDF:
    def __init__(self):
        self.pages = []
        self.page = None
        self.y = 0
        self.new_page()

    def new_page(self):
        self.page = Page()
        self.pages.append(self.page)
        self.y = PAGE_H - MARGIN_T

    def ensure(self, h):
        if self.y - h < MARGIN_B:
            self.new_page()

    # -- primitive draws -----------------------------------------------------
    def draw_text(self, x, y, s, size, bold, color=COL_TEXT):
        s = pdf_escape(clean(s))
        if not s.strip():
            return
        font = 'F2' if bold else 'F1'
        r, g, b = color
        self.page.add(
            f"{r:.3f} {g:.3f} {b:.3f} rg BT /{font} {size} Tf "
            f"1 0 0 1 {x:.2f} {y:.2f} Tm ({s}) Tj ET"
        )

    def draw_rect_fill(self, x, y, w, h, color):
        r, g, b = color
        self.page.add(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def draw_line(self, x1, y1, x2, y2, color, width=0.7):
        r, g, b = color
        self.page.add(
            f"{r:.3f} {g:.3f} {b:.3f} RG {width:.2f} w "
            f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"
        )

    # -- word wrapping -------------------------------------------------------
    def wrap(self, text, size, bold, max_w):
        words = text.split()
        lines, cur = [], ''
        for w in words:
            trial = (cur + ' ' + w).strip()
            if text_width(clean(trial), size, bold) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines or ['']

    # -- block writers -------------------------------------------------------
    def heading(self, text, level):
        sizes = {1: 22, 2: 15.5, 3: 12.5}
        colors = {1: COL_H1, 2: COL_H2, 3: COL_H3}
        gap_before = {1: 14, 2: 16, 3: 10}
        gap_after = {1: 10, 2: 7, 3: 5}
        size = sizes[level]
        self.y -= gap_before[level]
        for ln in self.wrap(text, size, True, CONTENT_W):
            self.ensure(size + 4)
            self.draw_text(MARGIN_L, self.y, ln, size, True, colors[level])
            self.y -= size + 4
        if level == 1:
            self.y -= 4
            self.draw_line(MARGIN_L, self.y, PAGE_W - MARGIN_R, self.y, COL_H1, 1.2)
        self.y -= gap_after[level]

    def paragraph(self, runs, indent=0, color=COL_TEXT, size=10.5, leading=14.5,
                  bullet=None):
        x0 = MARGIN_L + indent
        maxw = CONTENT_W - indent
        # Flatten runs to plain text for wrapping (bold handled per word approx).
        plain = ''.join(t for t, _ in runs)
        # we wrap on plain text but redraw with bold segments by simple approach:
        lines = self.wrap(plain, size, False, maxw - (16 if bullet else 0))
        first = True
        for ln in lines:
            self.ensure(leading)
            bx = x0
            if bullet and first:
                self.draw_text(x0, self.y, bullet, size, False, color)
                bx = x0 + 16
            elif bullet:
                bx = x0 + 16
            self._draw_line_with_bold(bx, self.y, ln, runs, size, color)
            self.y -= leading
            first = False

    def _draw_line_with_bold(self, x, y, line_text, runs, size, color):
        """Render a wrapped line, applying bold to substrings that were bold."""
        # Build a quick map: does a given word index fall in a bold run?
        # Simpler: reconstruct bold spans by scanning original runs text.
        bold_spans = []
        pos = 0
        full = ''.join(t for t, _ in runs)
        for t, b in runs:
            if b:
                bold_spans.append((pos, pos + len(t)))
            pos += len(t)
        # find where line_text starts in full (search from a moving cursor)
        start = full.find(line_text)
        if start < 0:
            # fallback: draw plain
            self.draw_text(x, y, line_text, size, False, color)
            return
        cx = x
        i = 0
        n = len(line_text)
        while i < n:
            abs_i = start + i
            is_bold = any(s <= abs_i < e for s, e in bold_spans)
            j = i + 1
            while j < n:
                abs_j = start + j
                jb = any(s <= abs_j < e for s, e in bold_spans)
                if jb != is_bold:
                    break
                j += 1
            seg = line_text[i:j]
            self.draw_text(cx, y, seg, size, is_bold, color)
            cx += text_width(clean(seg), size, is_bold)
            i = j

    def rule(self):
        self.y -= 6
        self.ensure(8)
        self.draw_line(MARGIN_L, self.y, PAGE_W - MARGIN_R, self.y, COL_RULE, 0.8)
        self.y -= 10

    def blockquote(self, runs):
        self.y -= 4
        size, leading = 10.5, 14.5
        plain = ''.join(t for t, _ in runs)
        lines = self.wrap(plain, size, False, CONTENT_W - 22)
        bar_top = self.y + 2
        start_y = self.y
        for ln in lines:
            self.ensure(leading)
            self._draw_line_with_bold(MARGIN_L + 16, self.y, ln, runs, size, COL_QUOTE)
            self.y -= leading
        # left accent bar
        self.draw_rect_fill(MARGIN_L, self.y + leading - 3, 3, bar_top - (self.y + leading - 3), COL_ACCENT)
        self.y -= 4

    def table(self, header, rows):
        size = 9.0
        leading = 12.0
        pad = 5.0
        ncol = len(header)
        # column widths proportional to max content length (clamped)
        raw = []
        for c in range(ncol):
            cells = [header[c]] + [r[c] if c < len(r) else '' for r in rows]
            raw.append(max(text_width(clean(x), size, False) for x in cells) + 2 * pad)
        total = sum(raw)
        if total > CONTENT_W:
            scale = CONTENT_W / total
            raw = [w * scale for w in raw]
        widths = raw
        xs = [MARGIN_L]
        for w in widths:
            xs.append(xs[-1] + w)

        def row_height(cells, bold):
            maxlines = 1
            for c in range(ncol):
                txt = cells[c] if c < len(cells) else ''
                lines = self.wrap(txt, size, bold, widths[c] - 2 * pad)
                maxlines = max(maxlines, len(lines))
            return maxlines * leading + 2 * pad

        def draw_row(cells, bold, header_bg=False):
            h = row_height(cells, bold)
            self.ensure(h)
            top = self.y
            if header_bg:
                self.draw_rect_fill(MARGIN_L, top - h, sum(widths), h, COL_TBL_HEADER_BG)
            # text
            for c in range(ncol):
                txt = cells[c] if c < len(cells) else ''
                lines = self.wrap(txt, size, bold, widths[c] - 2 * pad)
                ty = top - pad - size
                for ln in lines:
                    self.draw_text(xs[c] + pad, ty, ln, size, bold, COL_TEXT)
                    ty -= leading
            # horizontal bottom line
            self.draw_line(MARGIN_L, top - h, MARGIN_L + sum(widths), top - h, COL_TBL_LINE, 0.6)
            self.y = top - h

        self.y -= 4
        # top line
        self.ensure(2)
        self.draw_line(MARGIN_L, self.y, MARGIN_L + sum(widths), self.y, COL_TBL_LINE, 0.6)
        draw_row(header, True, header_bg=True)
        for r in rows:
            draw_row(r, False)
        # vertical lines across the whole table is complex with pagination;
        # keep it clean with horizontal separators only.
        self.y -= 8

    # -- assembly ------------------------------------------------------------
    def build(self):
        objs = []
        # 1 catalog, 2 pages, 3 font F1, 4 font F2, then pages + contents
        n_pages = len(self.pages)
        first_page_obj = 5
        kids = []
        for i in range(n_pages):
            kids.append(f"{first_page_obj + i*2} 0 R")
        catalog = "<< /Type /Catalog /Pages 2 0 R >>"
        pages = f"<< /Type /Pages /Count {n_pages} /Kids [{' '.join(kids)}] >>"
        font1 = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        font2 = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        objs = [catalog, pages, font1, font2]
        for i, pg in enumerate(self.pages):
            content = "\n".join(pg.ops).encode('latin-1', 'replace')
            content_obj_num = first_page_obj + i*2 + 1
            page_dict = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_obj_num} 0 R >>"
            )
            objs.append(('page', page_dict))
            objs.append(('stream', content))
        return self._serialize(objs)

    def _serialize(self, objs):
        out = bytearray()
        out += b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
        offsets = [0]
        num = 0
        for obj in objs:
            num += 1
            offsets.append(len(out))
            if isinstance(obj, str):
                out += f"{num} 0 obj\n{obj}\nendobj\n".encode('latin-1', 'replace')
            else:
                kind, data = obj
                if kind == 'page':
                    out += f"{num} 0 obj\n{data}\nendobj\n".encode('latin-1', 'replace')
                else:  # stream
                    out += f"{num} 0 obj\n<< /Length {len(data)} >>\nstream\n".encode('latin-1')
                    out += data
                    out += b"\nendstream\nendobj\n"
        xref_pos = len(out)
        total = num + 1
        out += f"xref\n0 {total}\n".encode('latin-1')
        out += b"0000000000 65535 f \n"
        for i in range(1, total):
            out += f"{offsets[i]:010d} 00000 n \n".encode('latin-1')
        out += f"trailer\n<< /Size {total} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode('latin-1')
        return bytes(out)


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------
def parse_inline(text):
    """Return list of (segment, is_bold). Handles **bold**."""
    runs = []
    parts = re.split(r'(\*\*)', text)
    bold = False
    for p in parts:
        if p == '**':
            bold = not bold
            continue
        if p:
            runs.append((p, bold))
    if not runs:
        runs = [('', False)]
    return runs


def render(md_text, pdf):
    lines = md_text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i].rstrip('\n')
        stripped = line.strip()

        # blank
        if not stripped:
            pdf.y -= 5
            i += 1
            continue

        # horizontal rule
        if re.fullmatch(r'-{3,}', stripped):
            pdf.rule()
            i += 1
            continue

        # headings
        m = re.match(r'^(#{1,3})\s+(.*)', stripped)
        if m:
            level = len(m.group(1))
            txt = re.sub(r'\*\*', '', m.group(2))
            pdf.heading(txt, level)
            i += 1
            continue

        # table: a line with | and next line is separator
        if stripped.startswith('|') and i + 1 < len(lines) and re.search(r'\|\s*:?-{2,}', lines[i+1]):
            header = [c.strip() for c in stripped.strip('|').split('|')]
            j = i + 2
            rows = []
            while j < len(lines) and lines[j].strip().startswith('|'):
                cells = [re.sub(r'\*\*', '', c.strip()) for c in lines[j].strip().strip('|').split('|')]
                rows.append(cells)
                j += 1
            pdf.table([re.sub(r'\*\*', '', h) for h in header], rows)
            i = j
            continue

        # blockquote
        if stripped.startswith('>'):
            qlines = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                qlines.append(lines[i].strip()[1:].strip())
                i += 1
            qtext = ' '.join(x for x in qlines if x)
            pdf.blockquote(parse_inline(qtext))
            continue

        # numbered list
        m = re.match(r'^(\d+)\.\s+(.*)', stripped)
        if m:
            pdf.paragraph(parse_inline(m.group(2)), indent=10,
                          bullet=f"{m.group(1)}.")
            i += 1
            continue

        # bullet list
        m = re.match(r'^[-*]\s+(.*)', stripped)
        if m:
            pdf.paragraph(parse_inline(m.group(1)), indent=10, bullet='-')
            i += 1
            continue

        # normal paragraph (gather consecutive non-special lines)
        para = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith('#') or nxt.startswith('|')
                    or nxt.startswith('>') or re.fullmatch(r'-{3,}', nxt)
                    or re.match(r'^[-*]\s+', nxt) or re.match(r'^\d+\.\s+', nxt)):
                break
            para.append(nxt)
            i += 1
        pdf.paragraph(parse_inline(' '.join(para)))


def main():
    with open('KAVA_Voronka_Tizimi_2.0.md', 'r', encoding='utf-8') as f:
        md = f.read()
    pdf = PDF()
    render(md, pdf)
    data = pdf.build()
    with open('KAVA_Voronka_Tizimi_2.0.pdf', 'wb') as f:
        f.write(data)
    print(f"PDF yaratildi: {len(data)} bayt, {len(pdf.pages)} sahifa")


if __name__ == '__main__':
    main()
