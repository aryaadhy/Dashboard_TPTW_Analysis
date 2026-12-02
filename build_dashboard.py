"""Bangun Dashboard_TPTW.html dari Master_Data.xlsx.

Jalankan:  python build_dashboard.py
Data di-embed ke HTML sehingga file bisa dibuka offline tanpa server.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "Master_Data.xlsx"
TEMPLATE = ROOT / "src" / "dashboard_template.html"
OUT = ROOT / "index.html"  # disajikan GitHub Pages dari root branch main

SHEETS = {"outgoing": "MONTHLY", "retur": "MONTHLY_RETUR"}


def load(sheet: str) -> list:
    df = pd.read_excel(SRC, sheet_name=sheet)
    df.columns = ["tgl", "rm", "dp", "kirim", "tepat", "pct"]
    df = df.dropna(subset=["kirim", "tepat"])  # baris tanpa volume = tidak ada data
    df["tgl"] = pd.to_datetime(df["tgl"]).dt.strftime("%Y-%m-%d")
    df["rm"] = df["rm"].astype(str).str.strip()
    df["dp"] = df["dp"].astype(str).str.strip()
    df["kirim"] = df["kirim"].astype(int)
    df["tepat"] = df["tepat"].astype(int)
    # format ringkas: [tgl, rm, dp, kirim, tepat]
    return df[["tgl", "rm", "dp", "kirim", "tepat"]].values.tolist()


def main():
    data = {k: load(s) for k, s in SHEETS.items()}
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    for k, rows in data.items():
        print(f"{k}: {len(rows)} baris")
    print(f"Ditulis: {OUT}")


if __name__ == "__main__":
    main()
