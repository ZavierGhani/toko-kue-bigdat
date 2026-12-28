"""Pustaka kecil penyusun laporan di atas template UTS (python-docx)."""
import copy, re
import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

FONT = 'Times New Roman'


def _set_font(rpr_owner, name=FONT, size=None, bold=None, italic=None, color=None):
    f = rpr_owner.font
    f.name = name
    rpr = rpr_owner.element.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); rpr.insert(0, rf)
    for a in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        rf.set(qn(a), name)
    if size: f.size = Pt(size)
    if bold is not None: f.bold = bold
    if italic is not None: f.italic = italic
    if color: f.color.rgb = RGBColor.from_string(color)


def _outline(style, level):
    ppr = style.element.get_or_add_pPr()
    o = OxmlElement('w:outlineLvl'); o.set(qn('w:val'), str(level)); ppr.append(o)


class Laporan:
    def __init__(self, template):
        self.d = docx.Document(template)
        self.nbab = 0; self.sub = 0; self.subsub = 0
        self.n_gambar = 0; self.n_tabel = 0
        self.placeholder = []
        self._gaya()
        self._numbering_init()
        sec = self.d.sections[-1]
        sec.bottom_margin = Cm(2.2); sec.footer_distance = Cm(1.0)
        self.lebar = sec.page_width - sec.left_margin - sec.right_margin
        ft = sec.footer; ft.is_linked_to_previous = False
        p = ft.paragraphs[0] if ft.paragraphs else ft.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._field(p, 'PAGE', '1', size=11)

    # ---------- gaya
    def _gaya(self):
        st = self.d.styles
        def buat(nama, size=12, bold=False, italic=False, align=None, before=0, after=6, line=1.5,
                 indent_first=None, keep_next=False, page_break=False, outline=None, left=None, hanging=None):
            try: s = st[nama]
            except KeyError: s = st.add_style(nama, 1)
            s.base_style = st['Normal']
            _set_font(s, size=size, bold=bold, italic=italic, color='000000')
            pf = s.paragraph_format
            pf.space_before = Pt(before); pf.space_after = Pt(after); pf.line_spacing = line
            if align is not None: pf.alignment = align
            if indent_first is not None: pf.first_line_indent = Cm(indent_first)
            if left is not None: pf.left_indent = Cm(left)
            if hanging is not None: pf.first_line_indent = Cm(-hanging)
            pf.keep_with_next = keep_next; pf.page_break_before = page_break
            pf.widow_control = True
            if outline is not None: _outline(s, outline)
            return s
        J, C, L = WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT
        buat('LapBab', 14, True, align=C, before=0, after=18, line=1.15, keep_next=True, page_break=True, outline=0)
        buat('LapBabTanpaNomor', 14, True, align=C, before=0, after=18, line=1.15, keep_next=True, page_break=True, outline=0)
        buat('LapH2', 12, True, align=L, before=12, after=6, line=1.15, keep_next=True, outline=1)
        buat('LapH3', 12, True, italic=False, align=L, before=8, after=4, line=1.15, keep_next=True, outline=2)
        buat('LapIsi', 12, align=J, after=6, line=1.5, indent_first=1.0)
        buat('LapIsiRata', 12, align=J, after=6, line=1.5)
        buat('LapPoin', 12, align=J, after=3, line=1.5)
        buat('LapKetGambar', 11, True, align=C, before=4, after=12, line=1.15)
        buat('LapKetTabel', 11, True, align=C, before=10, after=4, line=1.15, keep_next=True)
        buat('LapTabel', 10, align=L, after=0, line=1.0)
        buat('LapTabelKepala', 10, True, align=C, after=0, line=1.0)
        buat('LapSumber', 9, italic=True, align=L, before=2, after=10, line=1.0)
        buat('LapPustaka', 12, align=WD_ALIGN_PARAGRAPH.LEFT, after=6, line=1.15, left=1.0, hanging=1.0)
        buat('LapKode', 9.5, align=L, after=0, line=1.0)
        _set_font(st['LapKode'], name='Courier New', size=9.5)

    # ---------- penomoran daftar
    def _numbering_init(self):
        self.numbering = self.d.part.numbering_part.element
        def abstrak(aid, fmt, teks):
            a = OxmlElement('w:abstractNum'); a.set(qn('w:abstractNumId'), str(aid))
            for lv in range(2):
                l = OxmlElement('w:lvl'); l.set(qn('w:ilvl'), str(lv))
                s = OxmlElement('w:start'); s.set(qn('w:val'), '1'); l.append(s)
                nf = OxmlElement('w:numFmt'); nf.set(qn('w:val'), fmt if lv == 0 else 'lowerLetter' if fmt == 'decimal' else 'bullet'); l.append(nf)
                lt = OxmlElement('w:lvlText'); lt.set(qn('w:val'), (teks if lv == 0 else ('%2.' if fmt == 'decimal' else '-'))); l.append(lt)
                jc = OxmlElement('w:lvlJc'); jc.set(qn('w:val'), 'left'); l.append(jc)
                ppr = OxmlElement('w:pPr'); ind = OxmlElement('w:ind')
                ind.set(qn('w:left'), str(567 * (lv + 1) + 100)); ind.set(qn('w:hanging'), '360'); ppr.append(ind); l.append(ppr)
                if fmt == 'bullet' and lv == 0:
                    rpr = OxmlElement('w:rPr'); rf = OxmlElement('w:rFonts')
                    rf.set(qn('w:ascii'), 'Symbol'); rf.set(qn('w:hAnsi'), 'Symbol'); rpr.append(rf); l.append(rpr)
                a.append(l)
            first_num = self.numbering.find(qn('w:num'))
            if first_num is not None: first_num.addprevious(a)
            else: self.numbering.append(a)
        abstrak(9001, 'bullet', '\uf0b7'); abstrak(9002, 'decimal', '%1.')
        self._next_num = 9100

    def _num_baru(self, abstrak_id):
        n = OxmlElement('w:num'); n.set(qn('w:numId'), str(self._next_num))
        a = OxmlElement('w:abstractNumId'); a.set(qn('w:val'), str(abstrak_id)); n.append(a)
        ov = OxmlElement('w:lvlOverride'); ov.set(qn('w:ilvl'), '0')
        so = OxmlElement('w:startOverride'); so.set(qn('w:val'), '1'); ov.append(so); n.append(ov)
        self.numbering.append(n); self._next_num += 1
        return self._next_num - 1

    # ---------- teks berformat ringan: **tebal**, *miring*, `kode`
    def _isi_run(self, p, teks, size=None, bold=False):
        for bagian in re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)', teks):
            if not bagian: continue
            if bagian.startswith('**'):
                r = p.add_run(bagian[2:-2]); r.bold = True
            elif bagian.startswith('*'):
                r = p.add_run(bagian[1:-1]); r.italic = True
            elif bagian.startswith('`'):
                r = p.add_run(bagian[1:-1]); _set_font(r, name='Courier New', size=(size or 12) - 1.5)
                continue
            else:
                r = p.add_run(bagian)
            if bold: r.bold = True
            if size: r.font.size = Pt(size)
        return p

    def _field(self, p, instr, hasil='', size=None):
        def run_el(): r = p.add_run(); return r
        r = run_el(); fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), 'begin'); fc.set(qn('w:dirty'), 'true'); r._r.append(fc)
        r = run_el(); it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = f' {instr} '; r._r.append(it)
        r = run_el(); fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), 'separate'); r._r.append(fc)
        r = p.add_run(hasil)
        if size: r.font.size = Pt(size)
        r2 = run_el(); fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), 'end'); r2._r.append(fc)

    # ---------- blok
    def bab(self, judul):
        self.nbab += 1; self.sub = 0; self.n_gambar = 0; self.n_tabel = 0
        romawi = ['I', 'II', 'III', 'IV', 'V', 'VI'][self.nbab - 1]
        p = self.d.add_paragraph(style='LapBab')
        p.add_run(f'BAB {romawi}'); p.add_run().add_break(); p.add_run(judul.upper())

    def bab_tanpa_nomor(self, judul):
        self.d.add_paragraph(judul.upper(), style='LapBabTanpaNomor')

    def h2(self, judul):
        self.sub += 1; self.subsub = 0
        self.d.add_paragraph(f'{self.nbab}.{self.sub}  {judul}', style='LapH2')

    def h3(self, judul):
        self.subsub += 1
        self.d.add_paragraph(f'{self.nbab}.{self.sub}.{self.subsub}  {judul}', style='LapH3')

    def p(self, teks, gaya='LapIsi'):
        return self._isi_run(self.d.add_paragraph(style=gaya), teks)

    def poin(self, daftar, bernomor=False):
        num = self._num_baru(9002 if bernomor else 9001)
        for item in daftar:
            q = self.d.add_paragraph(style='LapPoin')
            ppr = q._p.get_or_add_pPr(); npr = OxmlElement('w:numPr')
            il = OxmlElement('w:ilvl'); il.set(qn('w:val'), '0'); ni = OxmlElement('w:numId'); ni.set(qn('w:val'), str(num))
            npr.append(il); npr.append(ni); ppr.append(npr)
            self._isi_run(q, item)

    def _ket(self, jenis, teks):
        if jenis == 'Gambar':
            self.n_gambar += 1; n = self.n_gambar; gaya = 'LapKetGambar'
        else:
            self.n_tabel += 1; n = self.n_tabel; gaya = 'LapKetTabel'
        return self.d.add_paragraph(f'{jenis} {self.nbab}.{n}. {teks}', style=gaya)

    def gambar(self, path, ket, lebar_cm=15.5, sumber=None):
        im = Image.open(path); rasio = im.height / im.width
        lebar = min(Cm(lebar_cm), self.lebar)
        if lebar * rasio > Cm(19): lebar = int(Cm(19) / rasio)
        p = self.d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True; p.paragraph_format.space_before = Pt(6)
        p.add_run().add_picture(path, width=lebar)
        self._ket('Gambar', ket)

    def tempat_gambar(self, petunjuk, ket, tinggi_cm=7):
        """Kotak kosong bertanda untuk screenshot yang harus diambil dari laptop pengguna."""
        self.placeholder.append(f'Gambar {self.nbab}.{self.n_gambar + 1}: {ket}')
        t = self.d.add_table(rows=1, cols=1); t.alignment = WD_TABLE_ALIGNMENT.CENTER
        c = t.cell(0, 0); c.width = Cm(15)
        tcpr = c._tc.get_or_add_tcPr()
        b = OxmlElement('w:tcBorders')
        for sisi in ('top', 'left', 'bottom', 'right'):
            e = OxmlElement(f'w:{sisi}'); e.set(qn('w:val'), 'dashed'); e.set(qn('w:sz'), '12'); e.set(qn('w:color'), '7F7F7F'); b.append(e)
        tcpr.append(b)
        sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), 'F2F2F2'); tcpr.append(sh)
        tr = t.rows[0]._tr; trpr = tr.get_or_add_trPr(); h = OxmlElement('w:trHeight')
        h.set(qn('w:val'), str(int(tinggi_cm * 567))); h.set(qn('w:hRule'), 'atLeast'); trpr.append(h)
        va = OxmlElement('w:vAlign'); va.set(qn('w:val'), 'center'); tcpr.append(va)
        q = c.paragraphs[0]; q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = q.add_run('[ TEMPAT GAMBAR ]'); _set_font(r, size=12, bold=True, color='7F7F7F')
        q2 = c.add_paragraph(); q2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = q2.add_run(petunjuk); _set_font(r, size=10.5, italic=True, color='595959')
        for para in c.paragraphs: para.paragraph_format.keep_with_next = True
        q3 = c.add_paragraph(); q3.alignment = WD_ALIGN_PARAGRAPH.CENTER; q3.paragraph_format.keep_with_next = True
        r = q3.add_run('Ganti kotak ini dengan screenshot, lalu hapus kotaknya.'); _set_font(r, size=9, color='8C8C8C')
        self._ket('Gambar', ket)

    def tabel(self, kepala, baris, ket, lebar=None, sumber=None, rata=None):
        self._ket('Tabel', ket)
        t = self.d.add_table(rows=1, cols=len(kepala)); t.style = self.d.styles['Table Grid']
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        total = self.lebar
        lebar = lebar or [1] * len(kepala)
        w = [int(total * x / sum(lebar)) for x in lebar]
        for i, h in enumerate(kepala):
            c = t.rows[0].cells[i]; c.width = w[i]
            c.paragraphs[0].style = self.d.styles['LapTabelKepala']; self._isi_run(c.paragraphs[0], h)
            tcpr = c._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
            sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), 'D9E2F3'); tcpr.append(sh)
        trpr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement('w:tblHeader'); trpr.append(th)
        for r in baris:
            cells = t.add_row().cells
            for i, v in enumerate(r):
                cells[i].width = w[i]
                para = cells[i].paragraphs[0]; para.style = self.d.styles['LapTabel']
                if rata and rata[i] == 'c': para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if rata and rata[i] == 'r': para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._isi_run(para, str(v))
        # tabel kecil dijaga tetap utuh dan menempel pada keterangannya
        semua = t.rows
        for i, row in enumerate(semua):
            trp = row._tr.get_or_add_trPr(); cs = OxmlElement('w:cantSplit'); trp.append(cs)
            if len(semua) <= 16 and i < len(semua) - 1:
                for c in row.cells:
                    for para in c.paragraphs: para.paragraph_format.keep_with_next = True
        # lebar kolom tegas di grid tabel
        grid = t._tbl.tblGrid
        for gc, wi in zip(grid.findall(qn('w:gridCol')), w): gc.set(qn('w:w'), str(int(wi / 635)))
        if sumber: self.d.add_paragraph(sumber, style='LapSumber')
        else: self.d.add_paragraph(style='LapSumber').paragraph_format.space_after = Pt(4)

    def kode(self, baris_kode):
        for b in baris_kode.strip('\n').split('\n'):
            q = self.d.add_paragraph(style='LapKode'); r = q.add_run(b if b else ' ')
        self.d.add_paragraph(style='LapSumber')

    def daftar_field(self, judul, instr, isi_awal):
        self.bab_tanpa_nomor(judul)
        p = self.d.add_paragraph(style='LapIsiRata')
        self._field(p, instr, isi_awal)

    def pustaka(self, entri):
        for e in entri:
            self._isi_run(self.d.add_paragraph(style='LapPustaka'), e)

    def simpan(self, path):
        # minta Word memperbarui daftar isi, gambar, dan tabel saat dibuka
        st = self.d.settings.element
        u = OxmlElement('w:updateFields'); u.set(qn('w:val'), 'true')
        sesudah = ['hdrShapeDefaults', 'footnotePr', 'endnotePr', 'compat', 'docVars', 'rsids', 'mathPr',
                   'attachedSchema', 'themeFontLang', 'clrSchemeMapping', 'doNotIncludeSubdocsInStats',
                   'doNotAutoCompressPictures', 'forceUpgrade', 'captions', 'readModeInkLockDown', 'smartTagType',
                   'schemaLibrary', 'shapeDefaults', 'doNotEmbedSmartTags', 'decimalSymbol', 'listSeparator']
        posisi = next((c for c in st if c.tag.split('}')[1] in sesudah), None)
        if posisi is not None: posisi.addprevious(u)
        else: st.append(u)
        self.d.save(path)
