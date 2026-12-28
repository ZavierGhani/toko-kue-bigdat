from pathlib import Path
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "data" / "raw_sources"
OUTPUT = PROJECT / "dokumentasi" / "01_profil_dataset"
OUTPUT.mkdir(parents=True, exist_ok=True)

sumber = [
    ("Stok harian", "Data_harian.csv", "Tanggal"),
    ("Master SKU", "Master_sku.csv", None),
    (
        "Cuaca",
        "cuaca_banjarbaru_visualcrossing_2025-01-01_2026-10-31.csv",
        "datetime",
    ),
    (
        "Kalender",
        "kalender_nasional_2025-01-01_2026-10-31.csv",
        "tanggal",
    ),
]

hasil = []

for nama, filename, kolom_tanggal in sumber:
    path = DATA / filename

    # Baca sebagai teks agar SKU dan nilai asli tidak berubah.
    df = pd.read_csv(path, dtype=str, keep_default_na=False)

    awal = akhir = "-"
    if kolom_tanggal:
        tanggal = pd.to_datetime(
            df[kolom_tanggal], format="%Y-%m-%d", errors="raise"
        )
        awal = tanggal.min().strftime("%Y-%m-%d")
        akhir = tanggal.max().strftime("%Y-%m-%d")

    hasil.append({
        "Sumber": nama,
        "Baris": len(df),
        "Kolom": len(df.columns),
        "Ukuran_KB": round(path.stat().st_size / 1024, 2),
        "Awal": awal,
        "Akhir": akhir,
    })

    pd.DataFrame({"Nama_Kolom": df.columns}).to_csv(
        OUTPUT / f"{path.stem}_kolom.csv",
        index=False,
        encoding="utf-8-sig",
    )

profil = pd.DataFrame(hasil)

profil.to_csv(
    OUTPUT / "profil_dataset.csv",
    index=False,
    encoding="utf-8-sig",
)

teks = profil.to_string(index=False)
(OUTPUT / "profil_dataset.txt").write_text(teks, encoding="utf-8")

print(teks)
print(f"\nHasil tersimpan di: {OUTPUT}")

