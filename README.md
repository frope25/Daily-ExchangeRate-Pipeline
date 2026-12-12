![Pipeline status](https://github.com/frope25/Daily-ExchangeRate-Pipeline/actions/workflows/daily.yml/badge.svg)

🇮🇩 [Baca dalam Bahasa Indonesia](#daily-exchange-rate-pipeline-bahasa-indonesia)

# Daily Exchange Rate Pipeline

A data pipeline that fetches the daily ECB reference exchange rates through the [Frankfurter API](https://frankfurter.dev), with USD as the base currency. Raw data is stored as one JSON file per date, then transformed into a tidy CSV table with the columns `tanggal` (date), `base`, `mata_uang` (currency), and `nilai` (rate). The pipeline runs automatically on GitHub Actions on business days and commits the results back to this repository.

This project was built to learn how to create an end-to-end data pipeline. The data can be used for exchange-rate analysis or as input for forecasting models.

## Key features

- **Idempotent**: file names use the date from the data itself, so running the pipeline repeatedly never creates duplicates.
- **Automatic catch-up**: business days missed within the last 14 days are filled in on the next run (TARGET closing days are skipped).
- **Retry with exponential backoff + jitter** for transient API errors (timeouts, 429, 5xx).
- **Partial failure handling**: dates that succeeded are still saved, and the run is marked as failed so the failure stays visible.
- **Manual backfill**: `python extract.py --start 2026-11-01 --end 2026-11-27`.

Tech stack: Python 3.12, `requests`, `pandas`, `pyarrow`, GitHub Actions.

## How it works

```
GitHub Actions (Monday–Friday, 3 scheduled runs per business day)
│
├─ 1. extract.py     Frankfurter API ──► data/raw/*.json      (retry + catch-up)
├─ 2. transform.py   data/raw/*.json ──► data/clean/kurs.csv  (Parquet is built but not committed)
└─ 3. commit         data/raw + kurs.csv ──► this repository
```

## Project structure

```
Daily-ExchangeRate-Pipeline/
├── .github/workflows/
│   └── daily.yml         # GitHub Actions workflow: Mon–Fri schedule + manual trigger
├── data/
│   ├── clean/
│   │   └── kurs.csv      # Combined table for all dates: tanggal, base, mata_uang, nilai
│   └── raw/
│       ├── rates_2026-11-02_USD.json   # API response as-is, one file per data date
│       ├── rates_2026-11-03_USD.json
│       └── ...
├── .gitignore            # Ignores files that should not be tracked (.venv, caches, etc.)
├── extract.py            # Fetches rates: daily mode (latest + catch-up), backfill, retry
├── requirements.txt      # Python dependencies
└── transform.py          # Turns all files in data/raw/ into a tidy table
```
---
# Daily Exchange Rate Pipeline (Bahasa Indonesia)

![Status pipeline](https://github.com/frope25/Daily-ExchangeRate-Pipeline/actions/workflows/daily.yml/badge.svg)

Pipeline data yang mengambil kurs referensi harian ECB melalui [Frankfurter API](https://frankfurter.dev) dengan USD sebagai mata uang dasar. Data mentah disimpan sebagai satu file JSON per tanggal, lalu diubah menjadi tabel rapi dengan kolom `tanggal`, `base`, `mata_uang`, dan `nilai` dalam format CSV. Pipeline berjalan otomatis di GitHub Actions pada hari kerja dan meng-commit hasilnya kembali ke repositori ini.

Project ini dibuat untuk belajar membangun pipeline data end-to-end. Datanya dapat dipakai untuk analisis nilai tukar atau sebagai bahan model prediksi.

## Fitur utama

- **Idempotent**: nama file memakai tanggal dari data, sehingga menjalankan pipeline berulang kali tidak membuat duplikat.
- **Catch-up otomatis**: tanggal hari kerja yang terlewat dalam 14 hari terakhir ditambal pada run berikutnya (hari libur TARGET dilewati).
- **Retry dengan exponential backoff + jitter** untuk error sementara dari API (timeout, 429, 5xx).
- **Gagal parsial**: tanggal yang berhasil tetap tersimpan, dan run ditandai gagal agar kegagalan terlihat.
- **Backfill manual**: `python extract.py --start 2026-11-01 --end 2026-11-27`.

Teknologi: Python 3.12, `requests`, `pandas`, `pyarrow`, GitHub Actions.

## Alur kerja

```
GitHub Actions (Senin–Jumat, 3x per hari kerja)
│
├─ 1. extract.py     Frankfurter API ──► data/raw/*.json     (retry + catch-up)
├─ 2. transform.py   data/raw/*.json ──► data/clean/kurs.csv (Parquet dibuat tetapi tidak di-commit)
└─ 3. commit         data/raw + kurs.csv ──► repositori ini
```

## Struktur folder

```
Daily-ExchangeRate-Pipeline/
├── .github/workflows/
│   └── daily.yml         # Workflow GitHub Actions: jadwal Senin–Jumat + tombol jalan manual
├── data/
│   ├── clean/
│   │   └── kurs.csv      # Tabel gabungan semua tanggal: tanggal, base, mata_uang, nilai
│   └── raw/
│       ├── rates_2026-11-02_USD.json   # Respons API apa adanya, satu file per tanggal data
│       ├── rates_2026-11-03_USD.json
│       └── ...
├── .gitignore            # Mengabaikan file yang tidak perlu disimpan (.venv, cache, dll.)
├── extract.py            # Mengambil kurs: mode harian (latest + catch-up), backfill, retry
├── requirements.txt      # Dependensi Python
└── transform.py          # Mengubah semua file di data/raw/ menjadi tabel rapi
```

