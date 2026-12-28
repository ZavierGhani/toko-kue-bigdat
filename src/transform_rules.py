"""Aturan transform, validasi kualitas, dan pelacakan sumber data."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re


RULE_VERSION = "clean-v1.3.0"

TABLES = {
    "stok": "staging_stok_clean",
    "master_sku": "staging_master_sku_clean",
    "cuaca": "staging_cuaca_clean",
    "kalender": "staging_kalender_clean",
}

DAY_NAMES = [
    "Senin", "Selasa", "Rabu", "Kamis",
    "Jumat", "Sabtu", "Minggu",
]


class RuleError(ValueError):
    def __init__(self, code, reason):
        self.code = code
        self.reason = reason
        super().__init__(reason)


def string(row, key, maximum=None, optional=False):
    raw = row.get(key)
    value = str(raw if raw is not None else "").strip()

    if not value and not optional:
        raise RuleError("REQ", f"{key}: wajib diisi")

    if maximum and len(value) > maximum:
        raise RuleError(
            "LENGTH",
            f"{key}: melebihi {maximum} karakter",
        )

    return value or None


def integer(
    row,
    key,
    optional=False,
    minimum=None,
    maximum=2147483647,
):
    value = string(row, key, optional=optional)

    if value is None:
        return None

    if not re.fullmatch(r"[+-]?\d+", value):
        raise RuleError(
            "INTEGER",
            f"{key}: harus integer tanpa pemisah ribuan",
        )

    result = int(value)

    if (
        result < -2147483648
        or result > maximum
        or (minimum is not None and result < minimum)
    ):
        raise RuleError(
            "RANGE",
            f"{key}: di luar rentang yang diperbolehkan",
        )

    return result


def number(row, key, low, high, precision):
    value = string(row, key)

    try:
        result = Decimal(value)
    except InvalidOperation:
        raise RuleError(
            "DECIMAL",
            f"{key}: angka tidak valid",
        )

    if (
        not result.is_finite()
        or not Decimal(str(low)) <= result <= Decimal(str(high))
    ):
        raise RuleError(
            "RANGE",
            f"{key}: angka di luar batas validasi",
        )

    if result != result.quantize(Decimal(precision)):
        raise RuleError(
            "PRECISION",
            f"{key}: presisi melampaui tipe clean",
        )

    return result


def boolean(row, key, optional=False):
    value = string(row, key, optional=optional)

    if value is None:
        return None

    lookup = {
        "1": True,
        "0": False,
        "true": True,
        "false": False,
        "ya": True,
        "tidak": False,
    }

    if value.lower() not in lookup:
        raise RuleError(
            "BOOLEAN",
            f"{key}: boolean tidak dikenal",
        )

    return lookup[value.lower()]


def day(row, key):
    value = string(row, key)

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise RuleError(
            "DATE",
            f"{key}: wajib YYYY-MM-DD",
        )

    try:
        return date.fromisoformat(value)
    except ValueError:
        raise RuleError(
            "DATE",
            f"{key}: tanggal tidak valid",
        )


def condition(precip):
    # Kelompok analitik internal sesuai 04_seed.sql.
    # Bukan klasifikasi cuaca resmi.
    if precip < Decimal("0.01"):
        return "Tidak hujan"
    if precip < 5:
        return "Gerimis"
    if precip < 20:
        return "Hujan ringan"
    if precip < 50:
        return "Hujan sedang"
    return "Hujan lebat"


def master(row):
    r = {
        key: string(row, key, maximum)
        for key, maximum in [
            ("sku", 50),
            ("nama_produk", 255),
            ("kategori_produk", 100),
            ("lokasi_simpan", 20),
        ]
    }

    r["lokasi_simpan"] = r["lokasi_simpan"].lower()

    if r["lokasi_simpan"] not in ("etalase", "chiller"):
        raise RuleError(
            "STORAGE",
            "Lokasi simpan tidak dikenal",
        )

    r["ukuran_varian"] = string(
        row,
        "ukuran_varian",
        100,
        optional=True,
    )

    r["daya_tahan"] = string(row, "daya_tahan")

    r["batas_simpan_hari"] = integer(
        row,
        "batas_simpan_hari",
        minimum=1,
        maximum=32767,
    )

    match = re.fullmatch(
        r"(\d+)\s+hari",
        r["daya_tahan"].lower(),
    )

    if (
        not match
        or int(match[1]) != r["batas_simpan_hari"]
    ):
        raise RuleError(
            "SHELF",
            "Daya tahan berbeda dari batas simpan hari",
        )

    r["harga_jual"] = number(
        row,
        "harga_jual",
        0,
        "9999999999.99",
        ".01",
    )

    # Kategori lainnya belum otomatis dianggap kue basah,
    # karena sumber juga mencakup minuman dan bahan baku.
    r["jenis_kue"] = (
        "kering"
        if r["kategori_produk"].lower() == "kue kering"
        else None
    )

    # Diisi dari satuan stok setelah pemeriksaan konsistensi.
    r["satuan"] = None

    return r


def stock(row):
    r = {
        key: string(row, key, maximum)
        for key, maximum in [
            ("id_record", 50),
            ("sku", 50),
            ("nama_produk", 255),
            ("satuan", 30),
        ]
    }

    r["tanggal"] = day(row, "tanggal")

    for key in [
        "stok_awal",
        "masuk",
        "terjual",
        "jumlah_ditarik",
    ]:
        r[key] = integer(row, key, minimum=0)

    # Rentang valid: stok akhir tidak boleh negatif (pelanggaran = ERROR, bukan flag).
    r["stok_akhir_sistem"] = integer(
        row,
        "stok_akhir_sistem",
        minimum=0,
    )

    # Stok manual dipertahankan untuk audit.
    # Kolom ada_centang tidak digunakan dalam hasil analitik.
    r["stok_akhir_manual"] = integer(
        row,
        "stok_akhir_manual",
        optional=True,
    )

    if r["jumlah_ditarik"] > r["terjual"]:
        raise RuleError(
            "WITHDRAW",
            "Jumlah ditarik melebihi Terjual Majoo",
        )

    # Terjual Majoo mencakup penjualan pelanggan dan penarikan.
    if (
        r["stok_awal"] + r["masuk"] - r["terjual"]
        != r["stok_akhir_sistem"]
    ):
        raise RuleError(
            "BALANCE",
            "stok_awal + masuk - terjual "
            "tidak sama dengan stok_akhir_sistem",
        )

    r["penjualan_pelanggan"] = (
        r["terjual"] - r["jumlah_ditarik"]
    )

    r["selisih_produksi_jual"] = (
        r["masuk"] - r["penjualan_pelanggan"]
    )

    available = r["stok_awal"] + r["masuk"]

    if available:
        r["sell_through"] = (
            Decimal(r["penjualan_pelanggan"])
            / Decimal(available)
        ).quantize(
            Decimal(".0001"),
            rounding=ROUND_HALF_UP,
        )
    else:
        r["sell_through"] = None

    if (
        r["sell_through"] is not None
        and r["sell_through"] > Decimal("999.9999")
    ):
        raise RuleError(
            "RATIO",
            "Sell through melampaui kapasitas numeric(7,4)",
        )

    r["flag_habis"] = (
        r["stok_akhir_sistem"] == 0
        and r["jumlah_ditarik"] == 0
        and r["penjualan_pelanggan"] > 0
    )

    manual = r["stok_akhir_manual"]

    r["selisih_stok_manual"] = (
        None
        if manual is None
        else manual - r["stok_akhir_sistem"]
    )

    if (
        r["selisih_stok_manual"] is not None
        and not (
            -2147483648
            <= r["selisih_stok_manual"]
            <= 2147483647
        )
    ):
        raise RuleError(
            "RANGE",
            "Selisih stok manual melampaui kapasitas integer",
        )

    # Nilai manual menjadi pembanding kontinuitas,
    # tanpa menimpa nilai stok akhir sistem.
    r["stok_akhir_tercatat"] = (
        r["stok_akhir_sistem"]
        if manual is None
        else manual
    )

    return r


def weather(row):
    r = {
        "tanggal": day(row, "datetime"),
    }

    for key, low, high in [
        ("tempmax", -100, 100),
        ("tempmin", -100, 100),
        ("humidity", 0, 100),
        ("precip", 0, "99999.99"),
        ("precip_hours", 0, 24),
    ]:
        r[key] = number(
            row,
            key,
            low,
            high,
            ".01",
        )

    if r["tempmax"] < r["tempmin"]:
        raise RuleError(
            "TEMPS",
            "tempmax lebih kecil daripada tempmin",
        )

    r["kondisi_cuaca"] = condition(r["precip"])

    return r


def calendar(row):
    r = {"tanggal": day(row, "tanggal")}

    for key in [
        "is_weekend",
        "is_libur_nasional",
        "is_cuti_bersama",
        "is_libur_sekolah",
    ]:
        r[key] = boolean(
            row, key,
            optional=(key == "is_libur_sekolah"),
        )

    r["hari"] = string(row, "hari", 10)

    if (
        r["hari"] != DAY_NAMES[r["tanggal"].weekday()]
        or r["is_weekend"] != (r["tanggal"].weekday() >= 5)
    ):
        raise RuleError(
            "WEEKDAY",
            "Nama hari atau weekend tidak sesuai tanggal",
        )

    for key, size in [
        ("nama_libur", 150),
        ("nama_cuti_bersama", None),
        ("status_kalender_sekolah", None),
    ]:
        r[key] = string(row, key, size, optional=True)

    for flag, label in [
        ("is_libur_nasional", "nama_libur"),
        ("is_cuti_bersama", "nama_cuti_bersama"),
    ]:
        if r[flag] is True and not r[label]:
            raise RuleError(
                "LABEL",
                f"{label}: wajib ketika {flag} benar",
            )

    payload = row.get("source_payload") or {}

    # Ramadan dan libur sekolah adalah penanda berbeda.
    r["is_ramadhan"] = boolean(payload, "is_ramadhan")

    r["dasar_libur_sekolah"] = (
        "kalender_sekolah_parsial"
        if r["is_libur_sekolah"] is not None
        else "belum_terverifikasi"
    )

    r["atribut_jenjang"] = {}

    for level in ["sd", "smp", "sma"]:
        attrs = {
            key: boolean(
                payload, f"{key}_{level}", optional=True
            )
            for key in [
                "is_libur_sekolah",
                "is_belajar_mandiri",
            ]
        }
        attrs["sumber"] = (
            payload.get("sumber_sekolah_" + level) or None
        )
        r["atribut_jenjang"][level] = attrs

    return r


CONVERTERS = {
    "stok": stock,
    "master_sku": master,
    "cuaca": weather,
    "kalender": calendar,
}


def transform(raw):
    clean = {
        source: []
        for source in TABLES
    }

    issues = []

    def issue(source, row, severity, code, reason):
        issues.append({
            "sumber": source,
            "ingestion_file_id": row.get(
                "ingestion_file_id"
            ),
            "nomor_baris_file": row.get(
                "nomor_baris_file"
            ),
            "severity": severity,
            "kode_aturan": code,
            "alasan": reason,
        })

    # Konversi tipe dan pemeriksaan grain setiap sumber.
    for source in TABLES:
        rows = raw.get(source, [])
        seen = set()
        seen_ids = set()

        if not rows:
            issue(
                source,
                {},
                "ERROR",
                "EMPTY",
                "Tidak ada baris sumber",
            )

        for row in rows:
            try:
                r = CONVERTERS[source](row)

                if source == "stok":
                    key = (r["tanggal"], r["sku"])
                elif source == "master_sku":
                    key = r["sku"]
                else:
                    key = r["tanggal"]

                if key in seen:
                    raise RuleError(
                        "DUPLICATE",
                        "Grain sumber duplikat "
                        "dalam versi aktif",
                    )

                seen.add(key)

                if source == "stok":
                    if r["id_record"] in seen_ids:
                        raise RuleError(
                            "DUPID",
                            "ID_Record duplikat",
                        )

                    seen_ids.add(r["id_record"])

                # Payload asli dipertahankan untuk lineage.
                r.update({
                    key: row.get(key)
                    for key in [
                        "ingestion_file_id",
                        "nomor_baris_file",
                        "source_payload",
                    ]
                })

                clean[source].append(r)

            except RuleError as exc:
                issue(
                    source,
                    row,
                    "ERROR",
                    exc.code,
                    exc.reason,
                )

    products = {
        r["sku"]: r
        for r in clean["master_sku"]
    }

    units = defaultdict(set)
    by_sku = defaultdict(list)

    # Pemeriksaan lintas sumber dan penandaan anomali.
    for row in clean["stok"]:
        sku = row["sku"]

        units[sku].add(row["satuan"])
        by_sku[sku].append(row)

        if sku not in products:
            issue(
                "stok",
                row,
                "ERROR",
                "SKU_FK",
                "SKU tidak ada dalam master aktif",
            )

        elif (
            row["nama_produk"]
            != products[sku]["nama_produk"]
        ):
            issue(
                "stok",
                row,
                "WARNING",
                "NAME",
                "Nama stok berbeda dari master; "
                "keduanya dipertahankan",
            )

        if (
            row["stok_akhir_manual"] is not None
            and row["stok_akhir_manual"] < 0
        ):
            issue(
                "stok",
                row,
                "WARNING",
                "NEG_MANUAL",
                "Stok manual negatif; perlu pemeriksaan",
            )

        if (
            row["sell_through"] is not None
            and row["sell_through"] > 1
        ):
            issue(
                "stok",
                row,
                "WARNING",
                "RATIO_GT1",
                "Sell through melebihi satu; "
                "perlu telaah stok",
            )

    continuity = 0
    manual_explained = 0
    unexplained = 0

    # Pemeriksaan satuan dan kesinambungan stok per SKU.
    for sku, rows in by_sku.items():
        if len(units[sku]) != 1:
            issue(
                "stok",
                rows[0],
                "ERROR",
                "UNIT",
                "Satuan dalam satu SKU tidak konsisten",
            )

        elif sku in products:
            products[sku]["satuan"] = next(
                iter(units[sku])
            )

        rows.sort(key=lambda r: r["tanggal"])

        for before, after in zip(rows, rows[1:]):
            if (
                after["tanggal"] - before["tanggal"]
                != timedelta(days=1)
            ):
                issue(
                    "stok",
                    after,
                    "ERROR",
                    "DAY_GAP",
                    "Tanggal berurutan per SKU terputus",
                )
                continue

            if (
                before["stok_akhir_sistem"]
                != after["stok_awal"]
            ):
                continuity += 1

                if (
                    before["stok_akhir_manual"]
                    == after["stok_awal"]
                ):
                    manual_explained += 1

            if (
                before["stok_akhir_tercatat"]
                != after["stok_awal"]
            ):
                unexplained += 1

                issue(
                    "stok",
                    after,
                    "WARNING",
                    "CONTINUITY",
                    "Stok awal berbeda dari stok akhir "
                    "tercatat sebelumnya",
                )

    stock_dates = {
        r["tanggal"]
        for r in clean["stok"]
    }

    # Pemeriksaan kesamaan cakupan tanggal.
    if stock_dates:
        first_date = min(stock_dates)
        last_date = max(stock_dates)

        expected = {
            first_date + timedelta(days=i)
            for i in range(
                (last_date - first_date).days + 1
            )
        }

        for source in ["cuaca", "kalender"]:
            dates = {
                r["tanggal"]
                for r in clean[source]
            }

            if dates != expected:
                issue(
                    source,
                    {},
                    "ERROR",
                    "COVERAGE",
                    "Cakupan berbeda dari periode stok: "
                    f"kurang={len(expected - dates)}, "
                    f"lebih={len(dates - expected)}",
                )

        for sku, rows in by_sku.items():
            dates = {
                r["tanggal"]
                for r in rows
            }

            if dates != expected:
                issue(
                    "stok",
                    rows[0],
                    "ERROR",
                    "SKU_DAYS",
                    "SKU tidak mencakup seluruh periode stok",
                )

    summary = {
        "rule_version": RULE_VERSION,
        "rows_raw": {
            key: len(raw.get(key, []))
            for key in TABLES
        },
        "rows_clean": {
            key: len(value)
            for key, value in clean.items()
        },
        "errors": sum(
            i["severity"] == "ERROR"
            for i in issues
        ),
        "warnings": sum(
            i["severity"] == "WARNING"
            for i in issues
        ),
        "rules": dict(Counter(
            i["severity"] + ":" + i["kode_aturan"]
            for i in issues
        )),
        "continuity_system_discrepancies": continuity,
        "continuity_explained_by_manual": manual_explained,
        "continuity_unexplained": unexplained,
        "manual_counts_present": sum(
            r["stok_akhir_manual"] is not None
            for r in clean["stok"]
        ),
        "school_holiday_unknown_days": sum(
            r["is_libur_sekolah"] is None
            for r in clean["kalender"]
        ),
               "ramadhan_days": sum(
            r["is_ramadhan"] is True
            for r in clean["kalender"]
        ),
        "jenis_kue_unmapped_products": sum(
            r["jenis_kue"] is None
            for r in clean["master_sku"]
        ),
        "period_start": (
            str(min(stock_dates))
            if stock_dates else None
        ),
        "period_end": (
            str(max(stock_dates))
            if stock_dates else None
        ),
    }

    summary["completeness_notes"] = [
               "Kalender sekolah parsial: NULL bukan false. "
        "Ramadan merupakan penanda terpisah dari libur sekolah. "
        "Fitur ujian tidak digunakan.",
        "jendela asesmen berbeda dari ujian aktual.",

        "Jenis kue selain kategori Kue kering belum "
        "dipetakan; kategori dan atribut produk "
        "tetap lengkap.",

        "Curah hujan memakai bin analitik internal "
        "dari SQL seed, bukan klasifikasi resmi.",

        "Masuk dipakai sebagai proksi produksi; "
        "flag_habis adalah indikasi stok sistem, "
        "bukan bukti permintaan hilang.",

        "Stok manual dipertahankan untuk audit. "
        "Centang tidak digunakan sebagai atribut "
        "analitik; nilai asli tetap di raw/payload.",

        "Penjualan pelanggan dihitung sebagai "
        "terjual dikurangi jumlah ditarik.",
    ]

    return clean, issues, summary