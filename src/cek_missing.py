from pathlib import Path
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "data" / "raw_sources"
OUTPUT = PROJECT / "dokumentasi" / "02_missing_value"
OUTPUT.mkdir(parents=True, exist_ok=True)

sumber = {
    "Stok": "Data_harian.csv",
    "Master": "Master_sku.csv",
    "Cuaca": "cuaca_banjarbaru_visualcrossing_2025-01-01_2026-10-31.csv",
    "Kalender": "kalender_nasional_2025-01-01_2026-10-31.csv",
}

hasil = []

for nama, filename in sumber.items():
    df = pd.read_csv(
        DATA / filename,
        dtype=str,
        keep_default_na=False,
    )

    for kolom in df.columns:
        # Hitung sel kosong atau hanya berisi spasi.
        kosong = df[kolom].str.strip().eq("").sum()

        hasil.append({
            "Sumber": nama,
            "Kolom": kolom,
            "Jumlah_Kosong": int(kosong),
            "Persen_Kosong": round(kosong / len(df) * 100, 2),
        })

laporan = pd.DataFrame(hasil)

laporan.to_csv(
    OUTPUT / "missing_value.csv",
    index=False,
    encoding="utf-8-sig",
)

bermasalah = laporan[laporan["Jumlah_Kosong"] > 0]

teks = (
    bermasalah.to_string(index=False)
    if not bermasalah.empty
    else "Tidak ditemukan sel kosong."
)

(OUTPUT / "missing_value.txt").write_text(teks, encoding="utf-8")

print("KOLOM DENGAN NILAI KOSONG")
print(teks)
print(f"\nLaporan lengkap: {OUTPUT}")