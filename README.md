# Tugas 1 — Analisis Titik Panas Kebakaran Hutan dan Lahan Indonesia (2012–2026)

| | |
|---|---|
| **Mata kuliah** | Analisis Big Data — Semester Ganjil 2026 (Kelas A, Yuda Munarko) |
| **Nama / NIM** | Zaky Naufal Attaqi / 202310370311455 |
| **GitHub** | [jekpapij](https://github.com/jekpapij) |
| **Dataset** | Indonesia Fire Hotspots (NASA FIRMS, VIIRS 375 m) — 6.087.130 baris, detail di [`data/README.md`](data/README.md) |
| **Tools** | Polars (LazyFrame), DuckDB, Plotly, JupyterLab, Docker |

## Ringkasan

Proyek ini menganalisis **6,09 juta deteksi titik panas** dari satelit Suomi NPP dan NOAA-20 di seluruh Indonesia, periode 20 Januari 2012 – 27 Oktober 2026. Tiga pertanyaan yang dijawab:

1. Kapan musim kebakaran terjadi, dan tahun mana yang paling parah?
2. Provinsi/pulau mana yang paling sering terbakar, dan apakah polanya berubah?
3. Bagaimana intensitas api (FRP) dan waktu kejadian (siang/malam) berbeda antar wilayah dan antar tahun?

Seluruh data diproses tanpa memuat 6 juta baris utuh ke RAM: DuckDB untuk profiling, deduplikasi, validasi, dan window function SQL; Polars LazyFrame (streaming `sink_parquet`) untuk transformasi dan analisis deret waktu. Yang dibawa ke Plotly hanya hasil agregasi.

## Cara Menjalankan

### 1. Siapkan data

Unduh `hotspots.parquet` (wajib) dan `daily_province.csv` (opsional, untuk cek silang) dari Kaggle ke folder `data/raw/`. Langkah lengkapnya ada di [`data/README.md`](data/README.md). Dataset tidak ikut di-commit karena ukurannya besar.

### 2. Build dan jalankan Docker

```bash
docker build -t tugas1-bigdata .
docker run --rm -p 8888:8888 -v "$(pwd)":/home/jovyan/work tugas1-bigdata
```

Di Windows PowerShell, ganti `"$(pwd)"` dengan `"${PWD}"`. Buka `http://localhost:8888/lab` (tanpa token). Kalau port 8888 sudah dipakai, ganti menjadi `-p 8889:8888` lalu buka `http://localhost:8889/lab`.

Build ulang hanya perlu dilakukan jika `Dockerfile` atau `requirements.txt` berubah. Folder repo di-mount ke container, sehingga perubahan notebook dan `src/` langsung terbaca.

> Konfigurasi ini menjalankan JupyterLab tanpa password/token dan hanya untuk penggunaan lokal. Jangan dipakai di server atau jaringan publik.

### 3. Jalankan notebook berurutan

| Urutan | Notebook | Hasil |
|---|---|---|
| 1 | `notebooks/01_data_profiling.ipynb` | Profil awal (Milestone 1) |
| 2 | `notebooks/02_data_cleaning.ipynb` | `data/processed/hotspots_clean.parquet`, `hari_tanpa_deteksi.parquet` (Milestone 2) |
| 3 | `notebooks/03_eda_and_insights.ipynb` | Analisis temporal-spasial, 10 grafik di `output/figures/`, insight (Milestone 3) |

Seluruh pipeline juga bisa dijalankan tanpa membuka browser:

```bash
docker run --rm -v "$(pwd)":/home/jovyan/work tugas1-bigdata \
    jupyter nbconvert --to notebook --execute --inplace \
    notebooks/01_data_profiling.ipynb notebooks/02_data_cleaning.ipynb notebooks/03_eda_and_insights.ipynb
```

Total waktu eksekusi ±2 menit. Kebutuhan memori puncak ±2,3 GB, jadi alokasikan minimal 4 GB RAM untuk Docker. Grafik peta (Visualisasi 5) butuh koneksi internet untuk memuat peta dasar.

## Struktur Repository

```text
.
├── .github/workflows/lint_check.yml   # Autograding: compileall src + validasi JSON notebook
├── data/README.md                     # Sumber, lisensi, dan cara unduh dataset
├── notebooks/
│   ├── 01_data_profiling.ipynb        # M1: skema, null, SUMMARIZE, anomali awal, benchmark
│   ├── 02_data_cleaning.ipynb         # M2: cleaning, outlier, validasi otomatis
│   └── 03_eda_and_insights.ipynb      # M3: temporal, spasial, 10 visualisasi, insight
├── src/
│   ├── config.py                      # Lokasi file (tidak bergantung working directory)
│   ├── cleaning.py                    # Pipeline cleaning 2 tahap (DuckDB → Polars lazy)
│   ├── validation.py                  # 19 aturan validasi kualitas data (DuckDB)
│   └── timeseries.py                  # Deret harian + kalender, imputasi celah satelit
├── output/figures/                    # Grafik HTML hasil notebook (tidak di-commit)
├── Dockerfile, .dockerignore, requirements.txt
└── README.md
```

## Alur Pengolahan Data

```text
hotspots.parquet (mentah, 6,09 jt baris, 12 kolom)
  │  M1  Polars scan_parquet + DuckDB SUMMARIZE → profil, daftar anomali
  ▼
DuckDB  (memory_limit 1 GB, spill ke disk)
  │  buang NRT yang sudah digantikan SP, deduplikasi kunci deteksi
  ▼
Polars LazyFrame → sink_parquet (streaming)
  │  standardisasi provinsi/pulau/zona waktu, imputasi FRP=0, flag outlier & anomali sensor
  ▼
hotspots_clean.parquet (6,09 jt baris, 24 kolom) ──► 19 aturan validasi + cek silang referensi
  │  M3  kalender harian, imputasi celah dari NOAA-20, group_by_dynamic, rolling, shift,
  │      SUM/RANK/LAG OVER, grid spasial 1°, partisi per tahun
  ▼
10 visualisasi interaktif Plotly + insight
```

## Kualitas Data (Milestone 2)

| Masalah | Penanganan | Baris |
|---|---|---|
| `frp = 0` (missing tersembunyi) | Imputasi median per (satelit, siang/malam, provinsi), flag `frp_imputasi` | 189 |
| `bright_ti5 ≤ 150 K` | Dijadikan null | 3 |
| Hari tanpa data satelit (mis. Suomi NPP *safe mode* 27 Jul–10 Agu 2022) | Tidak diisi nol. Di M3 diisi estimasi NOAA-20 | 62 hari |
| Outlier FRP (sangat menceng) | IQR pada log10(FRP) → flag `frp_outlier` + kolom `frp_winsor`, nilai asli dipertahankan | 82.175 |
| Saturasi I4, `ti4 < ti5`, confidence `low` | Ditandai (`ti4_saturasi`, `anomali_ti4_lt_ti5`, `andal`) | 198.472 / 6.879 / 369.635 |
| Duplikat / tumpang tindih NRT–SP | Deduplikasi di DuckDB, SP diprioritaskan | 0 (pengaman) |

Hasilnya: 19 aturan validasi (completeness, validity, consistency, uniqueness) lulus semua, dan agregasi data bersih cocok 100% dengan ringkasan resmi `daily_province.csv` (120.653 pasangan hari-provinsi).

## Insight Utama (Milestone 3)

1. **Musim kebakaran sangat terprediksi.** 72% deteksi terjadi Agustus–Oktober, dan bulan puncak hampir selalu jatuh di rentang itu. Kurva kumulatif baru menanjak setelah akhir Juli, jadi **Juli adalah jendela pencegahan**.
2. **Beberapa tahun ekstrem mendominasi, dan 2026 termasuk di dalamnya.** Median tahunan 2013–2025 ±117 ribu deteksi, sedangkan 2015 mencapai 7,5× median. **2026 sudah 5,3× median per 27 Oktober** (626.820 deteksi, kedua tertinggi setelah 2015 pada tanggal yang sama). Lonjakannya tiba-tiba: dari peringkat 4 di akhir Juli menjadi peringkat 2 di akhir Agustus.
3. **Tahun parah = lebih banyak api malam (indikasi gambut).** Porsi deteksi malam berkorelasi r = 0,88 dengan log jumlah deteksi tahunan (2015: 44%, 2026: 47%, tahun biasa ±18–27%). Api malam berintensitas rendah, sehingga rata-rata FRP justru lebih rendah di tahun parah.
4. **Pusat kebakaran bergeser dari Sumatera ke Kalimantan dan Papua.** Porsi Sumatera turun dari 43–54% (2012–2014) menjadi umumnya 15–24% sejak 2017. Riau turun dari peringkat 1 ke luar 10 besar. Kalimantan Tengah menjadi peringkat 1 di setiap tahun kebakaran besar (2015, 2019, 2023, 2026), dan Papua naik ke peringkat 2 pada 2026.
5. **Dua satelit sangat konsisten (r log = 0,977, rasio 0,99).** Karena itu jumlah keduanya tidak boleh dijumlahkan, dan NOAA-20 sah dipakai mengisi 54 hari kosong Suomi NPP. Celah 2022 diperkirakan berisi ±5.755 deteksi (±10% total 2022).
6. **Rekomendasi:** mulai siaga di bulan Juli; prioritaskan Kalimantan Tengah, Kalimantan Barat, Sumatera Selatan, dan Papua; pantau porsi deteksi malam mingguan sebagai indikator dini api gambut. Penyebab lonjakan 2026 perlu dikonfirmasi dengan data iklim (BMKG, El Niño/IOD).

Rincian angka dan 10 visualisasi ada di `notebooks/03_eda_and_insights.ipynb`.

## Keterbatasan

- Jumlah deteksi bukan luas area terbakar. Satu kebakaran bisa menghasilkan banyak deteksi, dan api yang tertutup awan/asap tidak terdeteksi.
- Data 2026 berhenti di 27 Oktober, dan ±3 bulan terakhir masih berstatus NRT (akan diganti arsip final oleh sumber). Dataset diperbarui harian, sehingga angka bisa sedikit berbeda jika diunduh ulang.
- Batas provinsi memakai 34 provinsi (sebelum pemekaran Papua 2022).
- Dockerfile memakai image `datascience-notebook:latest`. Versi library Python dikunci di `requirements.txt`, tetapi versi image dasar bisa berubah di masa depan.

## Milestone

| Tahap | Isi | Status |
|---|---|---|
| Milestone 1 | Dataset, `data/README.md`, profiling | Selesai |
| Milestone 2 | DuckDB `SUMMARIZE`, cleaning Polars, validasi | Selesai |
| Milestone 3 | Analisis temporal/spasial, 10 visualisasi interaktif | Selesai |
| Final | ≥ 5 insight, Dockerfile, README akhir | Selesai |

## Integritas Akademik dan Penggunaan AI

- Dilarang menyalin kode, laporan, atau visualisasi mahasiswa lain maupun repository publik tanpa sitasi dan atribusi yang jelas.
- Dilarang menggunakan jasa joki atau menyerahkan pekerjaan yang tidak dapat dijelaskan sendiri.
- AI boleh digunakan untuk belajar, mencari rujukan, menjelaskan konsep, atau debugging. AI tidak menggantikan tanggung jawab mahasiswa atas kebenaran dan kualitas solusi.
- Mahasiswa wajib dapat menjelaskan setiap bagian kode, menjalankan serta memverifikasi ulang hasilnya, dan memastikan penggunaan Polars serta DuckDB sesuai standar kuliah.

## AI Disclosure Statement

> **Alat AI yang digunakan:** Claude (Anthropic).
>
> **Bagian yang dibantu:** pemilihan dan penelusuran dataset; penulisan kode notebook 01–03 serta modul `src/` (pipeline cleaning, aturan validasi, helper deret waktu); perancangan visualisasi dan draf insight berdasarkan hasil analisis.
>
> **Verifikasi yang dilakukan:** menjalankan ulang notebook di Docker (JupyterLab) dan memeriksa outputnya, termasuk 19 aturan validasi yang lulus dan cek silang `daily_province.csv` dengan 0 ketidakcocokan; memeriksa tampilan grafik; mengecek klaim gangguan satelit Suomi NPP 2022 dengan pengumuman resmi NASA/PO.DAAC.

## Atribusi Data

Sesuai ketentuan penggunaan data NASA FIRMS dan lisensi CC BY 4.0 dataset Kaggle, berikut pernyataan atribusi resminya:

> "We acknowledge the use of data from NASA's Fire Information for Resource Management System (FIRMS), part of NASA's Earth Science Data and Information System (ESDIS)."

- Data titik panas: NASA FIRMS — VIIRS 375 m Active Fire (Suomi NPP & NOAA-20), https://firms.modaps.eosdis.nasa.gov
- Batas provinsi: geoBoundaries (Runfola et al., 2020), CC BY 4.0
- Dataset Kaggle: *Indonesia Fire Hotspots (NASA FIRMS, daily)* oleh `danielaijdkx`, CC BY 4.0, https://www.kaggle.com/datasets/danielaijdkx/indonesia-fire-hotspots-nasa-firms