# Analisis Potensi Ekspor Indonesia

## Tahap 1: akuisisi data (Windows)

1. Install MySQL Server, MySQL Workbench, dan Python.
2. Di Workbench: File > Open SQL Script > `sql/schema.sql`, lalu jalankan semua (ikon petir).
3. Di PowerShell, dalam folder project:

       python -m venv .venv
       .venv\Scripts\python -m pip install -r requirements.txt
       copy .env.example .env

4. Isi `.env` (API key Comtrade dan password MySQL).
5. Buka `notebooks\01_akuisisi.ipynb`, lalu jalankan semua cell (Run All).
6. Kalau ada yang gagal, jalankan lagi cell akuisisi. Yang sudah sukses dilewati.

## Cek hasil di Workbench

    SELECT partner, year, trade_flow, COUNT(*) FROM trade_kemlu.trade_data
    GROUP BY partner, year, trade_flow;

    SELECT * FROM trade_kemlu.acquisition_log ORDER BY id DESC;

## Cara kerjanya

- **Tanpa duplikasi:** unique key (reporter, partner, hs_code, year, trade_flow, source) + upsert.
- **Gagal sebagian:** dicoba sampai 4 kali dengan jeda bertambah. Kalau tetap gagal, dicatat FAILED dan lanjut ke kombinasi berikutnya. API key ditolak (401/403) langsung berhenti.
- **Log:** tabel `acquisition_log` (SUCCESS, PARTIAL, EMPTY, FAILED).
- **Data mentah:** `data/raw/*.json`.
- Data yang kosong tidak diisi nol.

## Tahap 2: EDA dan ETL

Taruh hasil extract dataset pembanding di folder `data`, lalu jalankan `notebooks\02_eda_etl.ipynb`.
