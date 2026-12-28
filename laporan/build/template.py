"""Siapkan template dari dokumen UTS: pertahankan sampul, halaman validasi, dan riwayat revisi;
buang isi lama; perbarui judul, header, dan tabel revisi; kosongkan tanda tangan."""
import copy, docx
from docx.oxml.ns import qn

JUDUL_LAMA = 'Perancangan Data Warehouse untuk Mendukung Optimalisasi Produksi dan Pengelolaan Stok Olilacakes di Banjarbaru'
JUDUL = 'Implementasi Big Data dan Machine Learning untuk Optimalisasi Produksi dan Pengelolaan Stok Toko Kue di Banjarbaru'

def teks(el): return ''.join(t.text or '' for t in el.iter(qn('w:t')))

def ganti_paragraf(p_el, lama, baru):
    """Ganti teks dalam satu paragraf walau terpecah ke beberapa run; format run pertama dipakai."""
    # hanya teks milik paragraf ini sendiri; paragraf di dalam kotak teks diproses terpisah
    ts = [t for t in p_el.iter(qn('w:t')) if next(a for a in t.iterancestors(qn('w:p'))) is p_el]
    full = ''.join(t.text or '' for t in ts)
    if lama not in full or not ts: return False
    ts[0].text = full.replace(lama, baru); ts[0].set(qn('xml:space'), 'preserve')
    for t in ts[1:]: t.text = ''
    return True

def siapkan(src, dst):
    d = docx.Document(src)
    body = d.element.body
    kids = list(body)
    awal_buang = next(i for i, el in enumerate(kids) if teks(el).strip() == 'TABLE OF CONTENTS')
    sect_akhir = kids[-1]
    for el in kids[awal_buang:-1]:
        body.remove(el)
    assert sect_akhir.tag == qn('w:sectPr')

    # judul di sampul dan halaman kedua, serta seluruh header
    for p in body.iter(qn('w:p')):
        ganti_paragraf(p, JUDUL_LAMA, JUDUL)
    for rel in d.part.rels.values():
        if 'header' in rel.reltype or 'footer' in rel.reltype:
            part = rel.target_part
            for p in part.element.iter(qn('w:p')):
                ganti_paragraf(p, JUDUL_LAMA, JUDUL)
                ganti_paragraf(p, 'BI-DW-001', 'BI-BD-002')
                if ''.join(t.text or '' for t in p.iter(qn('w:t')) if next(a for a in t.iterancestors(qn('w:p'))) is p).strip() == '1.2':
                    ganti_paragraf(p, '1.2', '2.3')
    # judul mata kuliah di sampul
    for p in body.iter(qn('w:p')):
        if teks(p).strip() == 'KECERDASAN BISNIS':
            ganti_paragraf(p, 'KECERDASAN BISNIS', 'LAPORAN UJIAN AKHIR SEMESTER KECERDASAN BISNIS (BIDANG BIG DATA)')
            break

    # halaman validasi: tanda tangan dosen pada dokumen UTS dihapus, karena laporan ini belum ditandatangani
    for tbl in body.iter(qn('w:tbl')):
        if 'Signature' in teks(tbl):
            for dr in list(tbl.iter(qn('w:drawing'))):
                r = dr.getparent(); r.getparent().remove(r)

    # riwayat revisi: tambah baris UAS di bawah baris UTS, kolom persetujuan dikosongkan
    tabel_rev = next(t for t in body.iter(qn('w:tbl')) if 'Revision' in teks(t) and 'Description' in teks(t))
    baris = tabel_rev.findall(qn('w:tr'))
    contoh = baris[-1]
    entri = [('2.0', '15 Desember 2026', 'Implementasi ingestion, data lake, ETL, dan quality gate'),
             ('2.1', '21 Desember 2026', 'Implementasi DWH, backup dan restore, serta model machine learning'),
             ('2.2', '22 Desember 2026', 'Dashboard, audit sistem, dan uji fallback API'),
             ('2.3', '23 Desember 2026', 'Uji skala, argumen 5V, insight, dan rekomendasi')]
    for kode, tgl, ket in entri:
        tr = copy.deepcopy(contoh)
        sel = tr.findall(qn('w:tc'))
        isi = [kode, 'Zavier Putra Nata Ghani', tgl, '', ket, '']
        for tc, nilai in zip(sel, isi):
            ps = tc.findall(qn('w:p'))
            for p in ps[1:]: tc.remove(p)
            ts = list(ps[0].iter(qn('w:t')))
            if ts:
                ts[0].text = nilai; ts[0].set(qn('xml:space'), 'preserve')
                for t in ts[1:]: t.text = ''
        tabel_rev.append(tr)
    d.save(dst)

if __name__ == '__main__':
    siapkan('/tmp/lap/uts.docx', '/tmp/lap/build/template.docx')
    print('template ok')
