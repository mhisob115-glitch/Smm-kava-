#!/usr/bin/env python3
"""Pure-Python Markdown -> premium PDF converter (no external libraries).

Tailored for KAVA_Voronka_Tizimi_2.0.md. Produces a polished, branded PDF:
- Cover page with brand band and confidential badge
- Running header + footer with page numbers on every content page
- H2 section bands, H3 accent headings
- Professional tables (dark header row, zebra rows, full grid)
- Callout boxes for blockquotes (manifesto, key notes)
- Numbered "funnel step" circle badges and colored bullets
- Down-flow chevrons between funnel stages

Uses the 14 standard PDF fonts (Helvetica family) with WinAnsi encoding,
so no font embedding is needed. Run:  python3 make_pdf.py
"""

import re

# ---------------------------------------------------------------------------
# Helvetica / Helvetica-Bold character widths (units per 1000, from AFM).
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
    return (HELVB if bold else HELV).get(ch, DEFAULT_W)

def text_width(s, size, bold):
    return sum(char_width(c, bold) for c in s) * size / 1000.0

# ---------------------------------------------------------------------------
# Unicode cleanup -> WinAnsi-safe text.
# ---------------------------------------------------------------------------
REPLACEMENTS = {
    '\u2014':'-', '\u2013':'-', '\u2018':"'", '\u2019':"'",
    '\u201c':'"', '\u201d':'"', '\u2026':'...', '\u2192':'->',
    '\u2193':'', '\u2191':'^', '\u2265':'>=', '\u2264':'<=',
    '\u00a0':' ', '\u2022':'-', '\u02bb':"'", '\u02bc':"'",
    '\u2b50':'', '\u2705':'', '\u00ab':'"', '\u00bb':'"',
}

def clean(s):
    out = []
    for ch in s:
        if ch in REPLACEMENTS:
            out.append(REPLACEMENTS[ch]); continue
        o = ord(ch)
        if o < 0x100:
            out.append(ch)
    return ''.join(out)

def pdf_escape(s):
    return s.replace('\\', r'\\').replace('(', r'\(').replace(')', r'\)')

# ---------------------------------------------------------------------------
# Layout config + brand palette
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = 595.0, 842.0
MARGIN_L, MARGIN_R = 58.0, 58.0
MARGIN_T, MARGIN_B = 86.0, 64.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

ESPRESSO = (0.24, 0.15, 0.09)   # dark brown
CARAMEL  = (0.60, 0.40, 0.18)   # accent bronze
CREAM    = (0.96, 0.93, 0.88)
CREAM2   = (0.98, 0.96, 0.93)
BAND     = (0.93, 0.89, 0.83)
TEXT     = (0.16, 0.14, 0.12)
MUTED    = (0.46, 0.42, 0.38)
WHITE    = (1.0, 1.0, 1.0)
RULE     = (0.82, 0.78, 0.73)
RED      = (0.74, 0.22, 0.18)
AMBER    = (0.78, 0.55, 0.12)
GREEN    = (0.27, 0.52, 0.30)

class Page:
    def __init__(self): self.ops = []
    def add(self, s): self.ops.append(s)

class PDF:
    def __init__(self):
        self.pages = []
        self.page = None
        self.y = 0
        self.section_no = 0

    def new_page(self):
        self.page = Page()
        self.pages.append(self.page)
        self.y = PAGE_H - MARGIN_T

    def ensure(self, h):
        if self.y - h < MARGIN_B:
            self.new_page()

    # -- primitives ----------------------------------------------------------
    def text(self, x, y, s, size, bold=False, color=TEXT, page=None):
        s = pdf_escape(clean(s))
        if not s:
            return
        pg = page or self.page
        font = 'F2' if bold else 'F1'
        r, g, b = color
        pg.add(f"{r:.3f} {g:.3f} {b:.3f} rg BT /{font} {size} Tf "
               f"1 0 0 1 {x:.2f} {y:.2f} Tm ({s}) Tj ET")

    def text_center(self, cx, y, s, size, bold=False, color=TEXT, page=None):
        w = text_width(clean(s), size, bold)
        self.text(cx - w/2.0, y, s, size, bold, color, page)

    def rect(self, x, y, w, h, color, page=None):
        pg = page or self.page
        r, g, b = color
        pg.add(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def line(self, x1, y1, x2, y2, color, width=0.7, page=None):
        pg = page or self.page
        r, g, b = color
        pg.add(f"{r:.3f} {g:.3f} {b:.3f} RG {width:.2f} w "
               f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def circle(self, cx, cy, rad, color, page=None):
        pg = page or self.page
        k = 0.5523 * rad
        r, g, b = color
        pg.add(f"{r:.3f} {g:.3f} {b:.3f} rg "
               f"{cx+rad:.2f} {cy:.2f} m "
               f"{cx+rad:.2f} {cy+k:.2f} {cx+k:.2f} {cy+rad:.2f} {cx:.2f} {cy+rad:.2f} c "
               f"{cx-k:.2f} {cy+rad:.2f} {cx-rad:.2f} {cy+k:.2f} {cx-rad:.2f} {cy:.2f} c "
               f"{cx-rad:.2f} {cy-k:.2f} {cx-k:.2f} {cy-rad:.2f} {cx:.2f} {cy-rad:.2f} c "
               f"{cx+k:.2f} {cy-rad:.2f} {cx+rad:.2f} {cy-k:.2f} {cx+rad:.2f} {cy:.2f} c f")

    # -- word wrapping -------------------------------------------------------
    def wrap(self, text, size, bold, max_w):
        words = clean(text).split()
        lines, cur = [], ''
        for w in words:
            trial = (cur + ' ' + w).strip()
            if text_width(trial, size, bold) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur); cur = w
        if cur:
            lines.append(cur)
        return lines or ['']

    # -- cover ---------------------------------------------------------------
    def cover(self):
        self.new_page()
        pg = self.page
        # full cream background
        self.rect(0, 0, PAGE_W, PAGE_H, CREAM2, pg)
        # top espresso band
        band_h = 250
        self.rect(0, PAGE_H - band_h, PAGE_W, band_h, ESPRESSO, pg)
        # thin caramel strip under band
        self.rect(0, PAGE_H - band_h - 6, PAGE_W, 6, CARAMEL, pg)
        # brand
        self.text_center(PAGE_W/2, PAGE_H - 120, "KAVA", 58, True, WHITE, pg)
        self.text_center(PAGE_W/2, PAGE_H - 150, "I N T E R I O R   D E S I G N", 11, False, CREAM, pg)
        self.text_center(PAGE_W/2, PAGE_H - 200, "Interyer dizayn va ta'mirlash", 12, False, BAND, pg)
        # title block
        self.text_center(PAGE_W/2, 470, "SOTUVGA OLIB BORUVCHI", 26, True, ESPRESSO, pg)
        self.text_center(PAGE_W/2, 436, "VORONKA TIZIMI", 26, True, ESPRESSO, pg)
        self.text_center(PAGE_W/2, 398, "2.0", 30, True, CARAMEL, pg)
        self.text_center(PAGE_W/2, 360, "Sales & Nurturing Qo'llanmasi - SMM Jamoasi uchun", 12, False, MUTED, pg)
        # confidential badge
        bw, bh = 250, 30
        bx = (PAGE_W - bw)/2
        self.rect(bx, 295, bw, bh, ESPRESSO, pg)
        self.text_center(PAGE_W/2, 304, "MAXFIY  -  FAQAT JAMOA UCHUN", 10.5, True, WHITE, pg)
        # platforms
        self.text_center(PAGE_W/2, 150, "Instagram   -   YouTube   -   LinkedIn   -   Telegram   -   CRM",
                         11, True, CARAMEL, pg)
        self.line(PAGE_W/2 - 110, 135, PAGE_W/2 + 110, 135, RULE, 0.8, pg)
        self.text_center(PAGE_W/2, 70, "(c) Kava Interior Design", 9.5, False, MUTED, pg)

    # -- headings ------------------------------------------------------------
    def h1(self, text):
        # used only if a non-title H1 appears; render like a big accent line
        self.y -= 10
        for ln in self.wrap(text, 20, True, CONTENT_W):
            self.ensure(28)
            self.text(MARGIN_L, self.y, ln, 20, True, ESPRESSO)
            self.y -= 26
        self.y -= 6

    def h2(self, text):
        size = 15
        lines = self.wrap(text, size, True, CONTENT_W - 18)
        h = len(lines) * (size + 5) + 12
        self.ensure(h + 12)
        self.y -= 14
        top = self.y + 4
        # band background
        self.rect(MARGIN_L, top - h + 6, CONTENT_W, h, BAND)
        # left accent bar
        self.rect(MARGIN_L, top - h + 6, 5, h, CARAMEL)
        ty = top - size
        for ln in lines:
            self.text(MARGIN_L + 16, ty, ln, size, True, ESPRESSO)
            ty -= size + 5
        self.y = top - h + 2
        self.y -= 10

    def h3(self, text):
        size = 12.5
        self.y -= 10
        lines = self.wrap(text, size, True, CONTENT_W - 14)
        for i, ln in enumerate(lines):
            self.ensure(size + 8)
            if i == 0:
                self.rect(MARGIN_L, self.y + 1, 7, 7, CARAMEL)
            self.text(MARGIN_L + 14, self.y, ln, size, True, ESPRESSO)
            self.y -= size + 4
        self.line(MARGIN_L + 14, self.y + 4, PAGE_W - MARGIN_R, self.y + 4, RULE, 0.6)
        self.y -= 8

    # -- paragraphs / lists --------------------------------------------------
    def _bold_spans(self, runs):
        spans, pos = [], 0
        full = ''.join(t for t, _ in runs)
        for t, b in runs:
            if b:
                spans.append((pos, pos + len(t)))
            pos += len(t)
        return full, spans

    def _draw_runs_line(self, x, y, line_text, full, spans, size, color):
        start = full.find(line_text)
        if start < 0:
            self.text(x, y, line_text, size, False, color); return
        cx, i, n = x, 0, len(line_text)
        while i < n:
            isb = any(s <= start + i < e for s, e in spans)
            j = i + 1
            while j < n and (any(s <= start + j < e for s, e in spans) == isb):
                j += 1
            seg = line_text[i:j]
            self.text(cx, y, seg, size, isb, color)
            cx += text_width(clean(seg), size, isb)
            i = j

    def paragraph(self, runs, indent=0, color=TEXT, size=10.5, leading=15):
        x0 = MARGIN_L + indent
        full, spans = self._bold_spans(runs)
        for ln in self.wrap(full, size, False, CONTENT_W - indent):
            self.ensure(leading)
            self._draw_runs_line(x0, self.y, ln, full, spans, size, color)
            self.y -= leading

    def bullet(self, runs):
        size, leading, indent = 10.5, 15, 16
        x0 = MARGIN_L + indent
        full, spans = self._bold_spans(runs)
        lines = self.wrap(full, size, False, CONTENT_W - indent - 4)
        for i, ln in enumerate(lines):
            self.ensure(leading)
            if i == 0:
                self.rect(MARGIN_L + 4, self.y + 3, 4, 4, CARAMEL)
            self._draw_runs_line(x0, self.y, ln, full, spans, size, color=TEXT)
            self.y -= leading

    def numbered(self, num, runs):
        size, leading, indent = 10.5, 15.5, 26
        x0 = MARGIN_L + indent
        full, spans = self._bold_spans(runs)
        lines = self.wrap(full, size, False, CONTENT_W - indent)
        need = max(len(lines) * leading, 20)
        self.ensure(need)
        # circle badge aligned to first line
        cy = self.y + size * 0.32
        self.circle(MARGIN_L + 9, cy, 8.5, CARAMEL)
        self.text_center(MARGIN_L + 9, self.y, str(num), 9.5, True, WHITE)
        for i, ln in enumerate(lines):
            self.ensure(leading)
            self._draw_runs_line(x0, self.y, ln, full, spans, size, TEXT)
            self.y -= leading
        self.y -= 1

    def chevron(self):
        self.ensure(14)
        cx = MARGIN_L + 9
        y = self.y + 6
        self.line(cx - 5, y + 4, cx, y, CARAMEL, 1.4)
        self.line(cx, y, cx + 5, y + 4, CARAMEL, 1.4)
        self.y -= 14

    def rule(self):
        self.y -= 6
        self.ensure(8)
        self.line(MARGIN_L, self.y, PAGE_W - MARGIN_R, self.y, RULE, 0.8)
        self.y -= 12

    def callout(self, runs, accent=CARAMEL):
        size, leading = 10.5, 15
        pad = 12
        full, spans = self._bold_spans(runs)
        lines = self.wrap(full, size, False, CONTENT_W - 2*pad - 6)
        h = len(lines) * leading + 2*pad - 4
        self.ensure(h + 8)
        self.y -= 6
        top = self.y
        self.rect(MARGIN_L, top - h, CONTENT_W, h, CREAM)
        self.rect(MARGIN_L, top - h, 4, h, accent)
        ty = top - pad - size + 4
        for ln in lines:
            self._draw_runs_line(MARGIN_L + pad + 6, ty, ln, full, spans, size, ESPRESSO)
            ty -= leading
        self.y = top - h - 8

    # -- tables --------------------------------------------------------------
    def table(self, header, rows):
        size, leading, pad = 9.0, 12.0, 5.0
        ncol = len(header)
        raw = []
        for c in range(ncol):
            cells = [header[c]] + [r[c] if c < len(r) else '' for r in rows]
            raw.append(max(text_width(clean(x), size, True) for x in cells) + 2*pad)
        total = sum(raw)
        if total > CONTENT_W:
            raw = [w * CONTENT_W / total for w in raw]
        # distribute leftover to widest column
        widths = raw
        xs = [MARGIN_L]
        for w in widths:
            xs.append(xs[-1] + w)
        tot_w = sum(widths)

        def row_h(cells, bold):
            m = 1
            for c in range(ncol):
                txt = cells[c] if c < len(cells) else ''
                m = max(m, len(self.wrap(txt, size, bold, widths[c] - 2*pad)))
            return m * leading + 2*pad

        def draw_row(cells, bold, bg=None):
            h = row_h(cells, bold)
            if self.y - h < MARGIN_B:
                self.new_page()
            top = self.y
            if bg:
                self.rect(MARGIN_L, top - h, tot_w, h, bg)
            for c in range(ncol):
                txt = cells[c] if c < len(cells) else ''
                col = WHITE if bg == ESPRESSO else TEXT
                ty = top - pad - size + 2
                for ln in self.wrap(txt, size, bold, widths[c] - 2*pad):
                    self.text(xs[c] + pad, ty, ln, size, bold, col)
                    ty -= leading
            # grid: bottom + verticals
            self.line(MARGIN_L, top - h, MARGIN_L + tot_w, top - h, RULE, 0.5)
            for c in range(ncol + 1):
                self.line(xs[c], top, xs[c], top - h, RULE, 0.5)
            self.y = top - h

        self.y -= 6
        self.ensure(row_h(header, True) + 4)
        # top border
        self.line(MARGIN_L, self.y, MARGIN_L + tot_w, self.y, RULE, 0.5)
        draw_row(header, True, bg=ESPRESSO)
        for idx, r in enumerate(rows):
            draw_row(r, False, bg=(CREAM2 if idx % 2 else None))
        self.y -= 10

    # -- header / footer on content pages -----------------------------------
    def finalize(self):
        # page index 0 == cover; content pages start at index 1
        content_no = 0
        for idx, pg in enumerate(self.pages):
            if idx == 0:
                continue
            content_no += 1
            head = []
            tmp = self.page
            self.page = pg
            # header
            self.text(MARGIN_L, PAGE_H - 52, "KAVA - Voronka Tizimi 2.0", 8.5, True, MUTED)
            self.text(PAGE_W - MARGIN_R - text_width("Maxfiy. Faqat jamoa uchun.", 8.5, False),
                      PAGE_H - 52, "Maxfiy. Faqat jamoa uchun.", 8.5, False, MUTED)
            self.line(MARGIN_L, PAGE_H - 60, PAGE_W - MARGIN_R, PAGE_H - 60, RULE, 0.6)
            # footer
            self.line(MARGIN_L, 50, PAGE_W - MARGIN_R, 50, RULE, 0.6)
            self.text(MARGIN_L, 36, "(c) Kava Interior Design", 8.5, False, MUTED)
            self.text_center(PAGE_W/2, 36, f"- {content_no} -", 9, False, MUTED)
            # move header/footer ops to front so content draws over nothing
            new_ops = pg.ops[-7:]  # the 7 ops we just added
            pg.ops = new_ops + pg.ops[:-7]
            self.page = tmp

    # -- assembly ------------------------------------------------------------
    def build(self):
        self.finalize()
        n = len(self.pages)
        first = 5
        kids = ' '.join(f"{first + i*2} 0 R" for i in range(n))
        objs = [
            "<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Count {n} /Kids [{kids}] >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        ]
        for i, pg in enumerate(self.pages):
            cnum = first + i*2 + 1
            objs.append(('page',
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cnum} 0 R >>"))
            objs.append(('stream', "\n".join(pg.ops).encode('latin-1', 'replace')))
        return self._serialize(objs)

    def _serialize(self, objs):
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]; num = 0
        for obj in objs:
            num += 1; offsets.append(len(out))
            if isinstance(obj, str):
                out += f"{num} 0 obj\n{obj}\nendobj\n".encode('latin-1', 'replace')
            else:
                kind, data = obj
                if kind == 'page':
                    out += f"{num} 0 obj\n{data}\nendobj\n".encode('latin-1', 'replace')
                else:
                    out += f"{num} 0 obj\n<< /Length {len(data)} >>\nstream\n".encode('latin-1')
                    out += data + b"\nendstream\nendobj\n"
        xref = len(out); total = num + 1
        out += f"xref\n0 {total}\n".encode('latin-1') + b"0000000000 65535 f \n"
        for i in range(1, total):
            out += f"{offsets[i]:010d} 00000 n \n".encode('latin-1')
        out += f"trailer\n<< /Size {total} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode('latin-1')
        return bytes(out)


def parse_inline(text):
    runs, bold = [], False
    for p in re.split(r'(\*\*)', text):
        if p == '**':
            bold = not bold; continue
        if p:
            runs.append((p, bold))
    return runs or [('', False)]


def render(md, pdf):
    pdf.cover()
    pdf.new_page()
    lines = md.split('\n')
    i, seen_h1 = 0, False
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s:
            pdf.y -= 5; i += 1; continue
        if s == '\u2193':
            pdf.chevron(); i += 1; continue
        if re.fullmatch(r'-{3,}', s):
            pdf.rule(); i += 1; continue
        m = re.match(r'^(#{1,3})\s+(.*)', s)
        if m:
            lvl = len(m.group(1)); txt = re.sub(r'\*\*', '', m.group(2))
            if lvl == 1:
                if not seen_h1:   # skip the title H1 (cover already shows it)
                    seen_h1 = True
                else:
                    pdf.h1(txt)
            elif lvl == 2:
                pdf.h2(txt)
            else:
                pdf.h3(txt)
            i += 1; continue
        if s.startswith('|') and i+1 < len(lines) and re.search(r'\|\s*:?-{2,}', lines[i+1]):
            header = [re.sub(r'\*\*','',c.strip()) for c in s.strip('|').split('|')]
            j = i + 2; rows = []
            while j < len(lines) and lines[j].strip().startswith('|'):
                rows.append([re.sub(r'\*\*','',c.strip()) for c in lines[j].strip().strip('|').split('|')])
                j += 1
            pdf.table(header, rows); i = j; continue
        if s.startswith('>'):
            q = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                q.append(lines[i].strip()[1:].strip()); i += 1
            txt = ' '.join(x for x in q if x)
            accent = CARAMEL
            up = txt.upper()
            if 'HOT LEAD' in up: accent = RED
            elif 'WARM LEAD' in up: accent = AMBER
            elif 'COLD LEAD' in up: accent = GREEN
            pdf.callout(parse_inline(txt), accent); continue
        m = re.match(r'^(\d+)\.\s+(.*)', s)
        if m:
            pdf.numbered(m.group(1), parse_inline(m.group(2))); i += 1; continue
        m = re.match(r'^[-*]\s+(.*)', s)
        if m:
            pdf.bullet(parse_inline(m.group(1))); i += 1; continue
        # paragraph
        para = [s]; i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith('#') or nxt.startswith('|') or nxt.startswith('>')
                    or nxt == '\u2193' or re.fullmatch(r'-{3,}', nxt)
                    or re.match(r'^[-*]\s+', nxt) or re.match(r'^\d+\.\s+', nxt)):
                break
            para.append(nxt); i += 1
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
