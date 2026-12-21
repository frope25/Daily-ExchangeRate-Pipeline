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

## How to Run

### Prerequisites

- Python 3.12 (the version used on GitHub Actions; other versions are untested)
- Git (optional, only if you use `git clone`)

### Setup

```bash
git clone https://github.com/frope25/Daily-ExchangeRate-Pipeline.git
cd Daily-ExchangeRate-Pipeline

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Run all following commands from the project root, because `data/raw` and `data/clean` are created relative to the folder where you run the command.

### Running

**Daily mode**: fetches the latest rates, then fills in missing business days within the last 14 days.

```bash
python extract.py
```

**Backfill**: fetches rates for a specific date range (weekends are skipped). Both options must be given together.

```bash
python extract.py --start 2026-11-01 --end 2026-11-27
```

**Transform**: combines all files in `data/raw/` into one table. Run it after `extract.py`.

```bash
python transform.py
```

All commands are safe to run repeatedly: the same files are simply overwritten with the same content.

### Output

| Command | Output |
|---|---|
| `python extract.py` | `data/raw/rates_<date>_USD.json`, one JSON file per data date |
| `python extract.py --start ... --end ...` | The same files, for every business day in the range |
| `python transform.py` | `data/clean/kurs.csv` (in the repository) and `data/clean/kurs.parquet` (local only, not committed) |

Example output of daily mode:

```
Tidak ada tanggal hilang antara 2026-11-27 dan 2026-12-11
1 request, 1 file: data/raw/rates_2026-12-11_USD.json
0 tanggal ditambal
```

## Design decisions

### 1. Catch-up window of 14 days, ending yesterday (UTC)

**Decision:** Daily mode fetches `latest`, then checks the 14 days up to yesterday (UTC) for missing business days (skipping TARGET closing days) and fills the gaps.

**Rationale:** Scheduled runs can be late or skipped (this happened during the first days), so every run repairs what earlier runs missed. A fixed window is used instead of "since the last file": if a Tuesday run is missed but Wednesday succeeds, a "since last file" rule would never revisit Tuesday. The window ends yesterday because today is handled by `latest`; asking for today before the ECB publishes (~16:00 CET) only returns yesterday's data. UTC keeps the laptop and the GitHub runner in agreement about what "today" means.

**Trade-off:** Gaps older than 14 days are not repaired automatically and need a manual backfill (`--start` / `--end`). If today's `latest` fails, today is repaired by a later run, not immediately.

### 2. Retry only transient errors, with exponential backoff and jitter

**Decision:** A request is retried (up to 5 attempts, waiting about 2, 4, 8 and 16 seconds) only for network errors, timeouts and HTTP 408, 429, 500, 502, 503 and 504. Other client errors, such as 404, fail immediately.

**Rationale:** Transient failures usually resolve by themselves, while retrying a permanent error only wastes time. Growing waits give an overloaded server time to recover, and a small random jitter prevents many clients from retrying at the same moment.

**Trade-off:** A failing request costs about 30 seconds of waiting, and up to about 3 minutes if the server hangs until the 30-second timeout. Retrying does not help during a long outage; the following scheduled runs repair the gap through catch-up.

### 3. Partial failure: keep what succeeded, keep the run red

**Decision:** Each date is fetched independently and failures are collected instead of aborting. After two consecutive failures the remaining dates are skipped (a circuit breaker). `extract.py` exits with code 1 if anything failed, but the transform and commit steps still run (`if: ${{ !cancelled() }}`).

**Rationale:** By default GitHub Actions skips later steps after a failure, and the runner's files are lost when the job ends. Without this decision, one failed date would discard every date that succeeded. Keeping the run red keeps the failure visible. A deliberate failure test confirmed it: a deleted data file was restored by the bot commit even though `extract.py` exited with code 1.

**Trade-off:** Data committed during a failed run can be incomplete. The circuit breaker can also stop too early: if the first two dates fail for date-specific reasons while the API is healthy, the dates behind them are skipped, and the same could repeat on every run.

### 4. TARGET closing days as the holiday list, verified with real data

**Decision:** The holiday list used by catch-up contains the TARGET closing days (New Year's Day, Good Friday, Easter Monday, Labour Day, 25 and 26 December) for 2026 and 2027.

**Rationale:** The ECB publishes reference rates on every TARGET business day. ECB staff holidays, such as Ascension Day, German Unity Day, 24 and 31 December, are a different and longer list. An initial list based on staff holidays turned out to be wrong: a probe against the API showed rates exist for 24 and 31 December 2025, 29 May 2025, 9 June 2025 and 3 October 2025, while 1 May 2025 and 1 January 2026 returned the previous day's data.

**Trade-off:** A date listed by mistake creates a silent gap that catch-up never repairs. The list is hard-coded and ends in 2027; afterwards, closing days are requested anyway, the API returns the previous day's data and the same file is overwritten, which is harmless but wasteful. It needs yearly maintenance or automatic computation.

## Limitations

- **Storing data in Git only suits data this small.** A daily JSON file is about 0.6 KB, so ten years of business days (about 2,600 files) take only about 1.6 MB, and `kurs.csv` is expected to stay at a few MB. However, `kurs.csv` is rewritten and committed every day, so the repository history keeps growing, and Git is not designed for queries or many concurrent writers. *Possible improvement:* load the data into a database or data warehouse.
- **No automated data validation yet.** Empty values, zeros or missing currencies would pass through into `kurs.csv` without warning. *Possible improvement:* simple checks (number of currencies, positive rates, dates never going backwards) before saving.
- **No automated tests in the repository.** The important functions (retry, finding missing dates, partial failure) were tested with local scripts that are not uploaded, and GitHub Actions does not run tests before new code is used. *Possible improvement:* add the tests to the repository and run them first in the workflow (CI).
- **USD is the only base currency.** Users who need another base, such as EUR or IDR, have to compute cross rates themselves, and the base cannot be chosen through a command-line argument. *Possible improvement:* add a `--base` option.
- **The holiday list ends in 2027.** After that, TARGET closing days are not recognised and are still requested from the API; this is harmless (the same file is overwritten) but wasteful, as explained in decision 4. *Possible improvement:* compute Good Friday and Easter Monday automatically, or detect holidays from the API response.

## License

MIT. See [LICENSE](LICENSE).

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

## Cara Menjalankan

### Prasyarat

- Python 3.12 (versi yang dipakai di GitHub Actions; versi lain belum diuji)
- Git (opsional, hanya kalau memakai `git clone`)

### Persiapan

```bash
git clone https://github.com/frope25/Daily-ExchangeRate-Pipeline.git
cd Daily-ExchangeRate-Pipeline

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Jalankan semua perintah berikutnya dari folder utama proyek, karena `data/raw` dan `data/clean` dibuat relatif terhadap folder tempat perintah dijalankan.

### Menjalankan

**Mode harian**: mengambil kurs terbaru (`latest`), lalu menambal hari kerja yang hilang dalam 14 hari terakhir.

```bash
python extract.py
```

**Backfill**: mengambil kurs untuk rentang tanggal tertentu (Sabtu dan Minggu dilewati). Kedua opsi harus diisi bersamaan.

```bash
python extract.py --start 2026-11-01 --end 2026-11-27
```

**Transform**: menggabungkan semua file di `data/raw/` menjadi satu tabel. Jalankan setelah `extract.py`.

```bash
python transform.py
```

Semua perintah aman dijalankan berulang kali: file yang sama hanya ditimpa dengan isi yang sama.

### Hasil

| Perintah | Hasil |
|---|---|
| `python extract.py` | `data/raw/rates_<tanggal>_USD.json`, satu file JSON per tanggal data |
| `python extract.py --start ... --end ...` | File yang sama, untuk setiap hari kerja dalam rentang |
| `python transform.py` | `data/clean/kurs.csv` (di repositori) dan `data/clean/kurs.parquet` (hanya di mesin lokal, tidak di-commit) |

Contoh keluaran mode harian:

```
Tidak ada tanggal hilang antara 2026-11-27 dan 2026-12-11
1 request, 1 file: data/raw/rates_2026-12-11_USD.json
0 tanggal ditambal
```

## Keputusan Desain

### 1. Catch-up dengan jendela 14 hari, berakhir kemarin (UTC)

**Keputusan:** Mode harian mengambil `latest`, lalu memeriksa 14 hari ke belakang hingga kemarin (UTC) untuk mencari hari kerja yang hilang (hari penutupan TARGET dilewati), dan mengisi kekosongan itu.

**Alasan:** Jadwal GitHub Actions bisa terlambat atau terlewat (ini terjadi pada hari-hari pertama), jadi setiap run memperbaiki apa yang terlewat oleh run sebelumnya. Jendela tetap dipakai, bukan aturan "sejak file terakhir": kalau run hari Selasa terlewat tetapi run hari Rabu berhasil, aturan "sejak file terakhir" tidak akan pernah memeriksa Selasa lagi. Jendelanya berakhir kemarin karena hari ini ditangani oleh `latest`; meminta data hari ini sebelum ECB menerbitkannya (sekitar pukul 16.00 CET) hanya akan menghasilkan data kemarin. UTC dipakai agar laptop dan runner GitHub sepakat tentang arti "hari ini".

**Yang dikorbankan:** Kekosongan yang lebih tua dari 14 hari tidak ditambal otomatis dan perlu diisi manual dengan backfill (`--start` / `--end`). Kalau `latest` hari ini gagal, hari ini baru ditambal oleh run berikutnya, bukan seketika.

### 2. Retry hanya untuk error sementara, dengan backoff dan jitter

**Keputusan:** Permintaan diulang (maksimal 5 percobaan, dengan jeda sekitar 2, 4, 8, dan 16 detik) hanya untuk error jaringan, timeout, dan status HTTP 408, 429, 500, 502, 503, serta 504. Error klien lain, seperti 404, langsung gagal.

**Alasan:** Gangguan sementara biasanya hilang sendiri, sedangkan mengulang error permanen hanya membuang waktu. Jeda yang makin panjang memberi waktu bagi server yang kewalahan untuk pulih, dan jitter acak yang kecil mencegah banyak klien mencoba ulang pada detik yang sama.

**Yang dikorbankan:** Satu permintaan yang gagal menghabiskan sekitar 30 detik untuk menunggu, dan bisa sampai sekitar 3 menit kalau server menggantung hingga batas waktu 30 detik. Retry tidak membantu saat gangguan berlangsung lama; run-run terjadwal berikutnya yang memperbaiki kekosongannya lewat catch-up.

### 3. Gagal parsial: yang berhasil tetap tersimpan, run tetap merah

**Keputusan:** Setiap tanggal diambil secara terpisah, dan kegagalan dicatat alih-alih menghentikan seluruh proses. Setelah dua kegagalan berturut-turut, sisa tanggal dilewati (circuit breaker). `extract.py` keluar dengan kode 1 jika ada yang gagal, tetapi langkah transform dan commit tetap berjalan (`if: ${{ !cancelled() }}`).

**Alasan:** Secara bawaan, GitHub Actions melewati langkah-langkah berikutnya setelah sebuah langkah gagal, dan file di runner hilang saat job selesai. Tanpa keputusan ini, satu tanggal yang gagal akan membuang semua tanggal yang sudah berhasil. Status run yang tetap merah menjaga kegagalan tetap terlihat. Uji kegagalan yang disengaja membuktikannya: file data yang dihapus dipulihkan oleh commit bot walaupun `extract.py` keluar dengan kode 1.

**Yang dikorbankan:** Data yang ter-commit pada run yang gagal bisa tidak lengkap. Circuit breaker juga bisa berhenti terlalu dini: kalau dua tanggal pertama gagal karena alasan khusus tanggal itu sementara API sehat, tanggal-tanggal sesudahnya dilewati, dan hal yang sama bisa terulang di setiap run.

### 4. Daftar libur dari TARGET closing days, diuji dengan data nyata

**Keputusan:** Daftar libur yang dipakai catch-up berisi hari penutupan TARGET (Tahun Baru, Jumat Agung, Senin Paskah, Hari Buruh, serta 25 dan 26 Desember) untuk 2026 dan 2027.

**Alasan:** ECB menerbitkan kurs referensi pada setiap hari kerja TARGET. Hari libur pegawai ECB, seperti Hari Kenaikan Yesus Kristus, Hari Persatuan Jerman, serta 24 dan 31 Desember, adalah daftar lain yang lebih panjang. Daftar awal yang berdasarkan libur pegawai ternyata salah: pemeriksaan ke API menunjukkan kurs tersedia untuk 24 dan 31 Desember 2025, 29 Mei 2025, 9 Juni 2025, dan 3 Oktober 2025, sedangkan 1 Mei 2025 dan 1 Januari 2026 mengembalikan data hari sebelumnya.

**Yang dikorbankan:** Tanggal yang salah masuk daftar menciptakan kekosongan diam-diam yang tidak akan pernah ditambal catch-up. Daftar ini ditulis langsung di kode dan berakhir di 2027; setelah itu, hari penutupan tetap diminta, API mengembalikan data hari sebelumnya, dan file yang sama ditimpa. Tidak berbahaya, tetapi boros. Daftar ini perlu dipelihara setiap tahun atau dihitung otomatis.

## Keterbatasan

- **Penyimpanan di Git hanya cocok untuk data sekecil ini.** Satu file JSON harian berukuran sekitar 0,6 KB, jadi sepuluh tahun hari kerja (sekitar 2.600 file) hanya sekitar 1,6 MB, dan `kurs.csv` diperkirakan hanya beberapa MB. Namun `kurs.csv` ditulis ulang dan di-commit setiap hari sehingga riwayat repositori terus bertambah, dan Git tidak dirancang untuk kueri atau banyak penulis sekaligus. *Perbaikan yang mungkin:* memuat data ke database atau gudang data.
- **Belum ada validasi data otomatis.** Nilai kosong, nol, atau mata uang yang hilang akan lolos dan masuk ke `kurs.csv` tanpa peringatan. *Perbaikan yang mungkin:* pemeriksaan sederhana (jumlah mata uang, nilai positif, tanggal tidak mundur) sebelum menyimpan.
- **Pengujian otomatis belum ada di repositori.** Fungsi penting (retry, pencarian tanggal hilang, gagal parsial) diuji dengan skrip lokal yang tidak ikut diunggah, dan GitHub Actions tidak menjalankan tes sebelum kode baru dipakai. *Perbaikan yang mungkin:* memasukkan tes ke repositori dan menjalankannya lebih dulu di workflow (CI).
- **Hanya USD sebagai mata uang dasar.** Pengguna yang membutuhkan base lain, seperti EUR atau IDR, harus menghitung kurs silang sendiri, dan base belum bisa dipilih lewat argumen perintah. *Perbaikan yang mungkin:* menambahkan opsi `--base`.
- **Daftar hari libur berakhir di 2027.** Setelah itu, hari penutupan TARGET tidak dikenali dan tetap diminta ke API; hasilnya tidak berbahaya (file yang sama ditimpa) tetapi boros, seperti dijelaskan di keputusan 4. *Perbaikan yang mungkin:* menghitung Jumat Agung dan Senin Paskah secara otomatis, atau mengenali hari libur dari respons API.
  
## Lisensi

MIT. Lihat [LICENSE](LICENSE).
