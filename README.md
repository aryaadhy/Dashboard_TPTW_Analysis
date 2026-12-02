# Dashboard_TPTW_Analysis

Dashboard TPTW (Outgoing & Retur) Agent 40 Jakarta dari `Master_Data.xlsx`.

## Cara pakai
1. Perbarui `Master_Data.xlsx` (sheet `MONTHLY` = outgoing, `MONTHLY_RETUR` = retur).
2. Jalankan `python build_dashboard.py`.
3. Buka `index.html` di browser (offline, tanpa server), lalu commit dan push agar GitHub Pages ikut ter-update.

Link online (GitHub Pages): https://aryaadhy.github.io/Dashboard_TPTW_Analysis/

## Isi dashboard
- **Pencapaian Bulanan**: Seharusnya Kirim, Tepat, Telat, % TPTW vs target, jumlah hari di bawah target, siklus vs periode sebelumnya.
- **Peringkat TPTW** per DP / RM (terbaik atau terburuk).
- **RM Terbaik & 3 DP Terbaik** (3 DP hanya dari DP dengan volume ≥ 10% median volume DP).
- **Kondisi Harian**: % TPTW dan volume per tanggal, hari di bawah target ditandai merah.
- **Di Hari Apa TPTW Jelek?**: % telat per hari dalam seminggu.
- **Peta Harian** DP/RM × tanggal, dengan tanggal terburuk dan hari tersering jelek per DP.

% TPTW = Tepat / Seharusnya Kirim. Target default 98% (bisa diubah di filter).
Template ada di `src/dashboard_template.html`.
