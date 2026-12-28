from pathlib import Path
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]

sumber = (
    PROJECT / "data" / "raw_sources"
    / "kalender_nasional_2025-01-01_2026-10-31.csv"
)

tujuan = PROJECT / "data" / "prepared_sources"
tujuan.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(sumber, dtype=str, keep_default_na=False)
sebelum = df.copy()
kolom_lama = list(df.columns)

tanggal = pd.to_datetime(
    df["tanggal"], format="%Y-%m-%d", errors="raise"
)

# Rentang Ramadan berdasarkan penetapan pemerintah Indonesia.
ramadhan = (
    tanggal.between("2025-03-01", "2025-03-30")
    | tanggal.between("2026-02-19", "2026-03-20")
)

df["is_ramadhan"] = ramadhan.astype(int)

# Pastikan seluruh kolom lama, termasuk libur sekolah, tetap sama.
assert df[kolom_lama].equals(sebelum)
assert len(df) == 669
assert int(ramadhan.sum()) == 60

output = tujuan / "kalender_dengan_ramadhan.csv"
df.to_csv(output, index=False, encoding="utf-8-sig")

libur_sekolah = df["is_libur_sekolah"].eq("1")

print("KALENDER_PERSIAPAN_OK")
print("Jumlah tanggal:", len(df))
print("Hari Ramadan:", int(ramadhan.sum()))
print("Hari libur sekolah diketahui:", int(libur_sekolah.sum()))
print("Ramadan sekaligus libur sekolah:",
      int((ramadhan & libur_sekolah).sum()))
print("Seluruh kolom lama tetap sama.")
print("Sumber aktif dan database tidak diubah.")
print("Salinan tersimpan:", output)