"""Helper deret waktu untuk Milestone 3.

Prinsip dari Milestone 2:
- Tren jangka panjang memakai satu satelit (Suomi NPP), dua satelit tidak dijumlahkan.
- Hari ketika satelit tidak beroperasi (tabel `hari_tanpa_deteksi`) adalah data
  hilang -> null, bukan nol api.
"""

from datetime import date

import polars as pl


def daily_series(
    lf: pl.LazyFrame,
    gaps: pl.DataFrame,
    satellite: str,
    group: str | None = None,
    only_reliable: bool = False,
) -> pl.DataFrame:
    """Jumlah deteksi harian dengan kalender lengkap.

    Hari tanpa baris di sebuah grup bernilai 0 (tidak ada api terdeteksi di grup
    itu), kecuali tanggal tersebut tercatat sebagai hari tanpa data satelit:
    nilainya null. Kolom `data_hilang` menandai hari tersebut.
    """
    keys = ["acq_date"] + ([group] if group else [])
    filt = pl.col("satellite") == satellite
    if only_reliable:
        filt = filt & pl.col("andal")
    counts = (
        lf.filter(filt)
        .group_by(keys)
        .agg(pl.len().alias("jumlah"), pl.col("frp_winsor").mean().alias("rata_frp"))
        .collect()
    )
    if group:
        counts = counts.with_columns(pl.col(group).cast(pl.String))
    bounds = counts.select(pl.col("acq_date").min().alias("a"), pl.col("acq_date").max().alias("b")).row(0)
    calendar = pl.DataFrame({"acq_date": pl.date_range(bounds[0], bounds[1], "1d", eager=True)})
    if group:
        calendar = calendar.join(counts.select(group).unique(), how="cross")
    hilang = gaps.filter(pl.col("satellite") == satellite).select(
        pl.col("tanggal").alias("acq_date"), pl.lit(True).alias("data_hilang")
    )
    return (
        calendar.join(counts, on=keys, how="left")
        .join(hilang, on="acq_date", how="left")
        .with_columns(pl.col("data_hilang").fill_null(False))
        .with_columns(
            pl.when(pl.col("data_hilang")).then(None).otherwise(pl.col("jumlah").fill_null(0)).alias("jumlah")
        )
        .sort(keys)
    )


def impute_from_reference(
    target: pl.DataFrame,
    reference: pl.DataFrame,
    window: str = "60d",
) -> pl.DataFrame:
    """Isi hari data hilang pada `target` memakai satelit pembanding.

    Rasio target/pembanding dihitung sebagai median bergerak (`rolling_median_by`)
    selama `window` ke belakang pada hari yang sama-sama punya data, lalu
    estimasi = jumlah pembanding x rasio. Hanya untuk seri nasional (tanpa grup).
    """
    gabung = (
        target.select("acq_date", "jumlah", "data_hilang")
        .join(reference.select("acq_date", pl.col("jumlah").alias("jumlah_ref")), on="acq_date", how="left")
        .with_columns(
            pl.when((pl.col("jumlah_ref") > 0) & pl.col("jumlah").is_not_null())
            .then(pl.col("jumlah") / pl.col("jumlah_ref"))
            .alias("rasio_harian")
        )
        .with_columns(
            pl.col("rasio_harian")
            .rolling_median_by("acq_date", window_size=window)
            .forward_fill()
            .alias("rasio")
        )
    )
    return gabung.with_columns(
        (pl.col("data_hilang") & pl.col("jumlah_ref").is_not_null()).alias("diimputasi"),
        pl.when(pl.col("jumlah").is_null())
        .then((pl.col("jumlah_ref") * pl.col("rasio")).round(0))
        .otherwise(pl.col("jumlah"))
        .alias("jumlah_isi"),
    )


def day_of_year_no_leap(col: str = "acq_date") -> pl.Expr:
    """Hari ke-n dalam tahun dengan 29 Februari digabung ke 28 Februari (1..365)."""
    d = pl.col(col)
    doy = d.dt.ordinal_day()
    kabisat = d.dt.is_leap_year() & (doy > 59)
    return pl.when(kabisat).then(doy - 1).otherwise(doy).alias("hari_ke")


def doy_to_label(doy: int) -> str:
    """Hari ke-n (tahun non-kabisat) -> '1 Sep'."""
    d = date.fromordinal(date(2025, 1, 1).toordinal() + doy - 1)
    bulan = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    return f"{d.day} {bulan[d.month - 1]}"
