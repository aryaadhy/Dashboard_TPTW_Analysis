"""Bangun ritase.html: analisis ritase bermasalah per DP.

Sumber (tidak di-upload ke GitHub):
  - Transportasi Jalur Cabang.xlsx : laporan pengiriman rute internal (jam keberangkatan armada)
  - TPTW_MTD_Full.xlsx             : file TPTW (New)(Detail)
  - Master_Data.xlsx               : pemetaan DP -> RM
  - Data_Ritase_Terupdate.xlsx     : skema ritase resmi (opsional, di luar repo)

Jalankan:  python build_ritase.py
Hasil di-embed ke ritase.html (ringkasan per truk, bukan per resi).
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SRC_TRANS = ROOT / "Transportasi Jalur Cabang.xlsx"
SRC_TPTW = ROOT / "TPTW_MTD_Full.xlsx"
SRC_MASTER = ROOT / "Master_Data.xlsx"
SRC_RITASE = Path(r"D:/JnT File/TPTW Analysis/Data_Ritase_Terupdate.xlsx")
TEMPLATE = ROOT / "src" / "ritase_template.html"
OUT = ROOT / "ritase.html"
# Plat asli -> nama samaran (MBL-0001, ...). Disimpan lokal & di .gitignore agar samaran tetap
# sama antar-build dan plat asli tidak pernah ikut ke GitHub.
ALIAS_FILE = ROOT / "plat_alias.json"

GW_JKT = {"JAT_GATEWAY", "JKS_TRANSIT_CENTER", "JST_TRANSIT_CENTER", "JST_GATEWAY", "JKT_GATEWAY", "JRT_GATEWAY"}
MATCH_TOL = pd.Timedelta(minutes=5)  # toleransi jam berangkat TPTW vs Transportasi
CAUSES = [
    "Paket salah tujuan: dikirim ke GW luar Jakarta, jadi sampainya lama",
    "Paket tidak di-scan saat pickup, jadi otomatis dihitung telat",
    "Jam berangkat mobil tidak tercatat di sistem",
    "Data waktu tidak masuk akal: jam berangkat tercatat setelah jam sampai",
    "Mobil baru berangkat setelah jam paket seharusnya sudah sampai di GW",
    "Mobil sampai di GW hanya telat kurang dari 1 menit",
    "Mobil berangkat sebelum batas, tapi terlalu mepet sehingga sampai GW lewat batas",
]


def plat_alias(plates):
    """Beri nama samaran per plat; plat baru ditambahkan di akhir sehingga samaran lama tidak berubah."""
    alias = json.loads(ALIAS_FILE.read_text(encoding="utf-8")) if ALIAS_FILE.exists() else {}
    for p in sorted({str(p).strip().upper() for p in plates if pd.notna(p)} - set(alias)):
        alias[p] = f"MBL-{len(alias) + 1:04d}"
    ALIAS_FILE.write_text(json.dumps(alias, indent=0, ensure_ascii=False), encoding="utf-8")
    return lambda p: alias[str(p).strip().upper()] if pd.notna(p) else None


def ts(s):
    """Datetime -> 'YYYY-MM-DD HH:MM:SS' atau None."""
    return None if pd.isna(s) else s.strftime("%Y-%m-%d %H:%M:%S")


def num(v, nd=0):
    if pd.isna(v):
        return None
    return int(round(v)) if nd == 0 else round(float(v), nd)


# ---------- 1. Transportasi: jam keberangkatan armada ----------
def load_transport():
    t = pd.read_excel(SRC_TRANS, engine="calamine")
    for c in ["Keberangkatan Aktual Mobil", "Jadwal Keberangkatan Mobil", "Waktu Tiba Aktual", "Waktu Tiba Rencana"]:
        t[c] = pd.to_datetime(t[c], errors="coerce")
    # hanya armada yang benar-benar berangkat dari DP (DP -> GW / DP -> DP).
    # Disaring dari asal, bukan "Jenis Rute": sebagian trip DP -> GW tercatat "penyebaran paket".
    dari_gw = t["Nama DP keberangkatan"].str.contains("GATEWAY|TRANSIT_CENTER", na=False)
    t = t[t["Keberangkatan Aktual Mobil"].notna() & ~dari_gw].copy()
    t["Tipe Tugas"] = t["Nama Tugas"].str.extract(r"\(([^)]*)\)\s*$")[0].fillna("-")
    t["Tempuh (mnt)"] = (t["Waktu Tiba Aktual"] - t["Keberangkatan Aktual Mobil"]).dt.total_seconds() / 60
    t["Telat Berangkat (mnt)"] = (t["Keberangkatan Aktual Mobil"] - t["Jadwal Keberangkatan Mobil"]).dt.total_seconds() / 60
    t["Telat Tiba (mnt)"] = (t["Waktu Tiba Aktual"] - t["Waktu Tiba Rencana"]).dt.total_seconds() / 60
    return t.sort_values("Keberangkatan Aktual Mobil").reset_index(drop=True)


# ---------- 2. TPTW: status per resi -> ringkasan per truk ----------
def rit_code(batas, kategori):
    hm = batas.dt.strftime("%H:%M")
    code = np.select(
        [hm == "20:00", hm == "21:30", hm == "23:59", hm == "03:00"],
        ["R1", "R1B", "R2", "RA"],
        "X",
    )
    code = np.where(kategori.isin(["No RIT", "Rute DP-DP"]), "NR", code)
    return code


def penyebab(d):
    """Satu penyebab per paket telat (urutan prioritas baku), vektorisasi."""
    K, A, P = d["Waktu Keberangkatan Mobil"], d["Waktu Aktual Sampai GW"], d["Waktu Perencanaan Sampai GW"]
    gw = d["Nama GW Outgoing"]
    conds = [
        gw.notna() & ~gw.isin(GW_JKT),
        d["Jenis Kategori"].eq("Miss scan pickup"),
        K.isna(),
        K > A,
        K > P,
        (A - P).dt.total_seconds() <= 60,
    ]
    return np.select(conds, range(6), 6)


def sla_batas(konfirmasi, rit):
    """Batas in GW menurut SLA konfirmasi retur (pengganti Waktu Perencanaan sistem).

    2 & 3 ritase : konfirmasi 18:01 (H-1) s/d 16:00 (H0) -> 20:00 H0
    2 ritase     : konfirmasi 16:01 (H0) s/d 18:00 (H0) -> 03:00 H+1
    3 ritase     : konfirmasi 16:01 (H0) s/d 18:00 (H0) -> 23:59 H0
    Konfirmasi >= 18:01 masuk hari berikutnya (H0 = besok) -> 20:00 besok.
    Batas dibandingkan per menit (16:00:45 masih dihitung 16:00).
    """
    day = konfirmasi.dt.normalize()
    mnt = konfirmasi.dt.hour * 60 + konfirmasi.dt.minute
    jam = pd.Series(np.select(
        [mnt <= 16 * 60,
         (mnt <= 18 * 60) & (rit == 2),
         (mnt <= 18 * 60) & (rit == 3),
         mnt > 18 * 60],
        [20 * 60, 27 * 60, 23 * 60 + 59, 44 * 60],
        -1), index=konfirmasi.index)
    return (day + pd.to_timedelta(jam, unit="min")).where((jam >= 0) & konfirmasi.notna())


def load_tptw():
    d = pd.read_excel(SRC_TPTW, engine="calamine", dtype={"No. Waybill": str})
    d = d[~d["No. Waybill"].str.startswith("JX45", na=False)].copy()  # aturan laporan resmi
    tgl_min, tgl_max = d["Tanggal"].min(), d["Tanggal"].max()

    # Status tepat/telat dihitung ulang dengan SLA konfirmasi retur (Waktu Pickup = Waktu Konfirmasi).
    # No RIT / Rute DP-DP tetap memakai batas & status sistem. DP tanpa skema ritase juga tetap sistem.
    scheme = ritase_scheme(d)
    rit = d["Penanggung Jawab"].map(lambda s: scheme.get(s, [None])[0])
    nr = d["Jenis Kategori"].isin(["No RIT", "Rute DP-DP"])
    baru = sla_batas(d["Waktu Pickup"], rit)
    pakai = ~nr & baru.notna()
    d["Batas Sistem"] = d["Waktu Perencanaan Sampai GW"]
    d.loc[pakai, "Waktu Perencanaan Sampai GW"] = baru[pakai]
    d["Tanggal"] = d["Waktu Perencanaan Sampai GW"].dt.normalize()
    A, P = d["Waktu Aktual Sampai GW"], d["Waktu Perencanaan Sampai GW"]
    telat_baru = A.notna() & ((A > P) | d["Jenis Kategori"].eq("Miss scan pickup"))
    telat_sis = d["Apakah Pengiriman Tepat Waktu"].ne("Y") & A.notna()
    d["Telat"] = np.where(pakai, telat_baru, telat_sis)
    d["Apakah Pengiriman Tepat Waktu"] = np.where(d["Telat"], "N", "Y")

    # Batas baru bisa menggeser tanggal ke luar rentang file (mis. konfirmasi H-akhir >18:00 -> besok);
    # hari itu datanya tidak lengkap, jadi dibuang.
    luar = ~d["Tanggal"].between(tgl_min, tgl_max)
    print(f"SLA baru diterapkan ke {int(pakai.sum())} resi; status berubah: "
          f"{int((d['Telat'] != telat_sis).sum())}; dibuang (tanggal di luar rentang): {int(luar.sum())}")
    d = d[~luar].copy()
    d["Rit"] = rit_code(d["Waktu Perencanaan Sampai GW"], d["Jenis Kategori"].fillna(""))
    d["Sebab"] = -1
    d.loc[d["Telat"], "Sebab"] = penyebab(d[d["Telat"]])
    return d, scheme


def ritase_scheme(d):
    """Skema 2/3 rit per DP: file resmi, lalu deteksi dari data (pickup 16-19:59 kategori normal)."""
    out = {}
    if SRC_RITASE.exists():
        r = pd.read_excel(SRC_RITASE, sheet_name="Summary")
        rit = pd.to_numeric(r["Aktif Ritase"], errors="coerce").fillna(pd.to_numeric(r["Tidak Aktif Ritase"], errors="coerce"))
        out = {s: [int(v), "resmi"] for s, v in zip(r["Station"], rit) if pd.notna(v)}
    n = d[d["Jenis Kategori"].isna() & d["Waktu Pickup"].dt.hour.between(16, 19)]
    for dp, g in n.groupby("Penanggung Jawab"):
        if dp in out:
            continue
        hm = g["Waktu Perencanaan Sampai GW"].dt.strftime("%H:%M")
        v3, v2 = (hm == "23:59").sum(), (hm == "03:00").sum()
        if v3 or v2:
            out[dp] = [3 if v3 > v2 else 2, "deteksi"]
    return out


def main():
    t = load_transport()
    d, scheme = load_tptw()

    # truk (kelompok resi) dalam TPTW: sama DP, GW, berangkat, tiba, batas, rit
    keys = ["Tanggal", "Penanggung Jawab", "Nama GW Outgoing", "Waktu Keberangkatan Mobil",
            "Waktu Aktual Sampai GW", "Waktu Perencanaan Sampai GW", "Rit"]
    g = d.groupby(keys, dropna=False)
    grp = g.agg(paket=("Telat", "size"), telat=("Telat", "sum"),
                pu_min=("Waktu Pickup", "min"), pu_max=("Waktu Pickup", "max")).reset_index()
    sebab = (d[d["Telat"]].groupby(keys, dropna=False)["Sebab"].value_counts().unstack(fill_value=0)
             .reindex(columns=range(len(CAUSES)), fill_value=0))
    grp = grp.merge(sebab.reset_index(), on=keys, how="left").fillna({i: 0 for i in range(len(CAUSES))})

    # cocokkan ke armada di file Transportasi: DP + GW sama, jam berangkat terdekat <= 5 menit
    trips = t[["Nama DP keberangkatan", "Nama Dropoint", "Keberangkatan Aktual Mobil"]].copy()
    trips["trip"] = trips.index
    has = grp["Waktu Keberangkatan Mobil"].notna() & grp["Nama GW Outgoing"].notna()
    left = grp[has].reset_index().sort_values("Waktu Keberangkatan Mobil")
    m = pd.merge_asof(left, trips.sort_values("Keberangkatan Aktual Mobil"),
                      left_on="Waktu Keberangkatan Mobil", right_on="Keberangkatan Aktual Mobil",
                      left_by=["Penanggung Jawab", "Nama GW Outgoing"],
                      right_by=["Nama DP keberangkatan", "Nama Dropoint"],
                      direction="nearest", tolerance=MATCH_TOL)
    grp["trip"] = -1
    grp.loc[m["index"], "trip"] = m["trip"].fillna(-1).astype(int).values

    # RM dari Master_Data (sheet outgoing & retur)
    rm = {}
    for s in ["MONTHLY", "MONTHLY_RETUR"]:
        x = pd.read_excel(SRC_MASTER, sheet_name=s).iloc[:, [1, 2]].dropna()
        rm.update({str(b).strip(): str(a).strip() for a, b in x.values})
    mobil = plat_alias(t["Plat Mobil"])
    dps = sorted(set(d["Penanggung Jawab"]) | set(t["Nama DP keberangkatan"]))

    data = {
        "meta": {
            "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "tptwDates": sorted(d["Tanggal"].dt.strftime("%Y-%m-%d").unique().tolist()),
            "transFrom": ts(t["Keberangkatan Aktual Mobil"].min()),
            "transTo": ts(t["Keberangkatan Aktual Mobil"].max()),
            "causes": CAUSES,
            "tolMin": int(MATCH_TOL.total_seconds() // 60),
        },
        "dp": {dp: [rm.get(dp, "-"), *(scheme.get(dp, [None, "-"]))] for dp in dps},
        # [tgl, dp, gw, berangkat, tiba, batas, rit, paket, telat, sebab[7], pickupMin, pickupMax, tripIdx]
        "grp": [
            [r["Tanggal"].strftime("%Y-%m-%d"), r["Penanggung Jawab"],
             None if pd.isna(r["Nama GW Outgoing"]) else r["Nama GW Outgoing"],
             ts(r["Waktu Keberangkatan Mobil"]), ts(r["Waktu Aktual Sampai GW"]), ts(r["Waktu Perencanaan Sampai GW"]),
             r["Rit"], int(r["paket"]), int(r["telat"]), [int(r[i]) for i in range(len(CAUSES))],
             ts(r["pu_min"]), ts(r["pu_max"]), int(r["trip"])]
            for _, r in grp.iterrows()
        ],
        # [kode, plat, vendor, kodeDpKirim, dpKirim, berangkat, kodeDpSampai, dropoint, awbLoad, tiba, model,
        #  tipeTugas, bisnis, jadwal, tibaRencana, tempuh, telatBerangkat, telatTiba, status]
        "trips": [
            [r["Kode Tugas"], mobil(r["Plat Mobil"]),
             r["Nama Lengkap Vendor"] if pd.notna(r["Nama Lengkap Vendor"]) else None,
             r["Kode DP kirim mobil"], r["Nama DP keberangkatan"], ts(r["Keberangkatan Aktual Mobil"]),
             r["Kode DP Sampai mobil"], r["Nama Dropoint"], num(r["Jumlah AWB Load"]), ts(r["Waktu Tiba Aktual"]),
             r["Nama Model Mobil"] if pd.notna(r["Nama Model Mobil"]) else None,
             r["Tipe Tugas"], r["Kepemilikan Bisnis"], ts(r["Jadwal Keberangkatan Mobil"]), ts(r["Waktu Tiba Rencana"]),
             num(r["Tempuh (mnt)"]), num(r["Telat Berangkat (mnt)"]), num(r["Telat Tiba (mnt)"]), r["Status tugas."]]
            for _, r in t.iterrows()
        ],
    }

    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    OUT.write_text(html, encoding="utf-8")

    with_k = grp["Waktu Keberangkatan Mobil"].notna()
    matched = grp["trip"] >= 0
    print(f"Armada berangkat dari DP: {len(t)} tugas, {data['meta']['transFrom']} s/d {data['meta']['transTo']}")
    print(f"TPTW: {len(d)} resi, {int(d['Telat'].sum())} telat, tanggal {data['meta']['tptwDates']}")
    print(f"Kelompok truk TPTW: {len(grp)}; resi dgn jam berangkat cocok ke Transportasi: "
          f"{int(grp.loc[matched, 'paket'].sum())}/{int(grp.loc[with_k, 'paket'].sum())}")
    print(f"Skema ritase: {sum(1 for v in scheme.values() if v[1] == 'resmi')} resmi, "
          f"{sum(1 for v in scheme.values() if v[1] == 'deteksi')} deteksi")
    print(f"Ditulis: {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
