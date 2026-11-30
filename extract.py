import json 
from pathlib import Path
from datetime import date, timedelta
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
            print(f"1 request, 1 file: {path}")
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

def extract_backfill(start: date, end: date, base: str = "USD",) -> list[Path]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    saved = []

    with requests.Session() as session:
        for day in daterange(start, end):
            if day.weekday() >= 5: # sabtu dan minggu
                continue
            resp = session.get(f"{URL}{day.isoformat()}", params={"base": base}, timeout=30)
            resp.raise_for_status()  # error kalau API gagal, jangan diam saja
            payload = resp.json()

            if payload["date"] != day.isoformat():  # API kadang tidak ada data untuk hari tertentu
                print(f"{day}: tidak ada kurs, API memberi data {payload['date']}")

            # nama file memakai tanggal dari data, bukan tanggal hari ini
            path = RAW_DIR / f"rates_{payload['date']}_{base}.json"
            path.write_text(json.dumps(payload, indent=2))
            saved.append(path)
    return saved

if __name__ == "__main__":
    main()
