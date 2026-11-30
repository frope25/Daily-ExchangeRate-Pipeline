import json
from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")
CLEAN_DIR = Path("data/clean")

def transform() -> pd.DataFrame:
    rows = []
    for f in sorted(RAW_DIR.glob("*.json")):
        payload = json.loads(f.read_text())
        for currency, value in payload["rates"].items():
            rows.append({
                "tanggal": payload["date"],
                "base": payload["base"],
                "mata_uang": currency,
                "nilai": value,
            })

    df = pd.DataFrame(rows)
    df["tanggal"] = pd.to_datetime(df["tanggal"])      # teks menjadi tipe tanggal
    df = df.drop_duplicates(["tanggal", "base", "mata_uang"])
    df = df.sort_values(["tanggal", "mata_uang"]).reset_index(drop=True)

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(CLEAN_DIR / "kurs.parquet", index=False)
    df.to_csv(CLEAN_DIR / "kurs.csv", index=False)     # supaya mudah dibuka di Excel
    return df

if __name__ == "__main__":
    print(transform().head(10))