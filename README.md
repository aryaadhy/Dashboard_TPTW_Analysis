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

## Halaman Analisis Ritase (`ritase.html`)
Ritase mana yang bermasalah per DP, digabung dengan jam keberangkatan armada.

1. Letakkan di folder ini: `Transportasi Jalur Cabang.xlsx` (Laporan Pengiriman Rute Internal) dan `TPTW_MTD_Full.xlsx` (TPTW (New)(Detail)).
2. Jalankan `python build_ritase.py`, lalu commit dan push `ritase.html`.
3. Buka lewat tab **Analisis Ritase** di dashboard, atau https://aryaadhy.github.io/Dashboard_TPTW_Analysis/ritase.html

Semua file `.xlsx` ada di `.gitignore`, jadi data mentah tidak ikut ter-upload. Hanya ringkasan per truk yang masuk ke `ritase.html`.
Skema 2/3 rit diambil dari `D:/JnT File/TPTW Analysis/Data_Ritase_Terupdate.xlsx` bila ada. DP yang tidak tercantum dideteksi dari data.

Isi halaman:
- **Ritase Bermasalah per DP**: % telat per jendela SLA (Rit 1 20:00, Rit 2 23:59, Rit akhir 03:00 H+1, No RIT/DP-DP).
- **Penyebab Telat per Ritase**: satu alasan per paket telat, dicek berurutan: salah tujuan ke GW luar Jakarta → tidak di-scan saat pickup → jam berangkat tidak tercatat → data waktu tidak masuk akal → mobil berangkat setelah jam batas → telat < 1 menit → berangkat terlalu mepet.
- **Jam Berangkat Paling Lambat** per DP × GW × ritase = batas SLA − waktu tempuh P80.
- **Truk per Ritase**: setiap truk dengan jam berangkat, tiba, batas, dan paket telat, dicocokkan ke Kode Tugas, Mobil (nama samaran plat), Vendor dan Model di file Transportasi (DP + GW sama, selisih jam berangkat ≤ 5 menit).
- **Jadwal Keberangkatan Armada**: semua keberangkatan aktual dari DP, plus kolom tempuh, telat berangkat/tiba, dan paket TPTW di truk itu. Bisa diunduh sebagai CSV.
