import json 
from pathlib import Path
from datetime import date, timedelta, datetime, timezone
import argparse
import sys

import requests

RAW_DIR = Path("data/raw")
URL = "https://api.frankfurter.dev/v1/"

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, default=None)
    parser.add_argument("--end", type=date.fromisoformat, default=None)
    args = parser.parse_args()

    if args.start and args.end and args.start > args.end:
        parser.error("start date cannot be later than end date")
    elif args.start is None and args.end is not None:
        parser.error("start date is required if end date is specified")
    elif args.start is not None and args.end is None:
        parser.error("end date is required if start date is specified")

    try:
        if args.start and args.end:
            files = extract_backfill(args.start, args.end)
            print(f"{len(files)} request, {len(set(files))} file unik")
        else:
            path = extract_latest()
            patched = catch_up()
            print(f"1 request, 1 file: {path}")
            print(f"{len(patched)} tanggal ditambal: {', '.join(p.name for p in patched)}")
    except requests.RequestException as exc:
        print(f"Gagal mengambil data dari API: {exc}", file=sys.stderr)
        sys.exit(1)


def daterange(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)

def extract_latest(base: str = "USD") -> Path:
    resp = requests.get(f"{URL}latest", params={"base": base}, timeout=30)
    resp.raise_for_status()  # error kalau API gagal, jangan diam saja
    payload = resp.json()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"rates_{payload['date']}_{base}.json"
    path.write_text(json.dumps(payload, indent=2))
    return path

def fetch_and_save(session: requests.Session, day: date, base: str = "USD") -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    resp = session.get(f"{URL}{day.isoformat()}", params={"base": base}, timeout=30)
    resp.raise_for_status()  # error kalau API gagal, jangan diam saja
    payload = resp.json()

    if payload["date"] != day.isoformat():  # API kadang tidak ada data untuk hari tertentu
        print(f"{day}: tidak ada kurs, API memberi data {payload['date']}")

    # nama file memakai tanggal dari data, bukan tanggal hari ini
    path = RAW_DIR / f"rates_{payload['date']}_{base}.json"
    path.write_text(json.dumps(payload, indent=2))
    return path

def extract_backfill(start: date, end: date, base: str = "USD",) -> list[Path]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    saved = []

    with requests.Session() as session:
        for day in daterange(start, end):
            if day.weekday() >= 5: # sabtu dan minggu
                continue
            path = fetch_and_save(session, day, base)
            saved.append(path)
    return saved

def ecb_holidays() -> set[date]:
    return {
        date(2026, 1, 1),   # 1 January, Tahun Baru
        date(2026, 4, 3),   # 3 April, Jumat Agung
        date(2026, 4, 6),   # 6 April, Senin Paskah
        date(2026, 5, 1),   # 1 Mei, Hari Buruh
        date(2026, 12, 25), # 25 Desember, Hari Natal
        date(2026, 12, 26), # 26 Desember, Hari libur Natal
        date(2027, 1, 1),   # 1 Januari, Tahun Baru
        date(2027, 3, 26),  # 26 Maret, Jumat Agung
        date(2027, 3, 29),  # 29 Maret, Senin Paskah
        date(2027, 5, 1),   # 1 Mei, Hari Buruh
        date(2027, 12, 25), # 25 Desember, Hari Natal
        date(2027, 12, 26), # 26 Desember, Hari libur Natal
    }

def existing_dates(raw_dir: Path) -> set[date]:
    existing = set()
    for file in raw_dir.glob("rates_*.json"):
        date_str = file.name.split("_")[1].split(".")[0]
        existing.add(date.fromisoformat(date_str))
    return existing

def find_missing_date(existing, start: date, end: date, holidays=frozenset()):
    existing = set(existing)
    missing = []
    for d in daterange(start, end):
        if d in holidays:
            continue
        if d.weekday() >= 5:  # sabtu dan minggu
            continue
        if d not in existing:
            missing.append(d)
    return missing

def catch_up(window_days: int = 14, base: str = "USD") -> list[Path]:
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = end - timedelta(days=window_days)
    missing = find_missing_date(existing_dates(RAW_DIR), start, end, holidays=ecb_holidays())
    if not missing:
        print(f"Tidak ada tanggal hilang antara {start} dan {end}")
        return []
    with requests.Session() as session:
        saved = []
        for day in missing:
            path = fetch_and_save(session, day, base)
            saved.append(path)
    return saved

if __name__ == "__main__":
    main()
