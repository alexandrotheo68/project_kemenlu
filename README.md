# Analisis Potensi Ekspor Indonesia

Technical Test Magang 2027, posisi Analytic Engineer, Kementerian Luar Negeri RI.
Disusun oleh Alexandro Theo.

**Aplikasi online:** https://eksporlens.streamlit.app/

## 1. Masalah

Instansi pemerintah perlu mengetahui negara dan komoditas yang berpotensi dikembangkan sebagai pasar ekspor Indonesia. Proyek ini membangun alur yang bisa dipakai ulang: akuisisi, penyimpanan, pembersihan, analisis, dashboard, dan asisten AI.

| Parameter | Nilai                                                |
| --------- | ---------------------------------------------------- |
| Reporter  | Indonesia                                            |
| Partner   | China, Jepang, India, Amerika Serikat, Korea Selatan |
| Periode   | 2020–2025                                            |
| Arus      | Ekspor dan impor                                     |
| Produk    | HS 4 digit                                           |
| Sumber    | API UN Comtrade                                      |

## 2. Hasil utama

Perdagangan 2025 dengan lima negara tersebut: ekspor US$144,1 miliar, impor US$127,6 miliar, surplus US$16,5 miliar. Angka ini bukan total perdagangan Indonesia ke seluruh dunia.

| Prioritas | Negara          | Produk (HS)                    | Skor | Pangsa di impor negara itu (2024) | Arah          |
| --------- | --------------- | ------------------------------ | ---- | --------------------------------- | ------------- |
| 1         | China           | Lemak/minyak olahan (1516)     | 98,4 | 83,4%                             | Dipertahankan |
| 2         | Korea Selatan   | Baterai/akumulator (8507)      | 98,0 | 11,2%                             | Dikembangkan  |
| 3         | Amerika Serikat | Mesin listrik (8543)           | 94,7 | 6,0%                              | Dikembangkan  |
| 4         | India           | Lemak/minyak kakao (1804)      | 94,4 | 102,8%\*                          | Dipertahankan |
| 5         | Korea Selatan   | Aluminium belum ditempa (7601) | 93,4 | 1,4%                              | Dikembangkan  |

\* Lebih dari 100% karena pencatatan dua negara berbeda.

**Catatan kebijakan:** skor tertinggi sebenarnya HS 8541 ke Amerika Serikat (98,7). Pada 2025, 99,3% isinya sel surya (HS 854142 dan 854143), yang dikenai bea antidumping dan countervailing AS (order 9 November 2026). Kombinasi ini tetap tampil di ranking tetapi dikeluarkan dari rekomendasi. Hambatan dagang untuk lima rekomendasi di atas **belum** diperiksa.

## 3. Alur sistem

```
API UN Comtrade
      |  01_akuisisi.ipynb
      v
data/raw/*.json  +  MySQL (trade_data, acquisition_log)
      |  02_eda_etl.ipynb
      v
data/processed/*.csv  +  MySQL (export_summary)
      |  03_analisis.ipynb, 04_pasar_dunia.ipynb
      v
Skor, K-Means, uji skenario, pasar dunia
      |
      v
app.py (dashboard Streamlit + asisten AI)
```

## 4. Struktur folder

```
kemlu/
├── app.py                     dashboard dan chatbot
├── requirements.txt           library untuk dashboard
├── requirements-notebook.txt  library untuk pipeline
├── .env.example               contoh konfigurasi
├── .streamlit/config.toml     tema
├── sql/schema.sql             skema database
├── notebooks/
│   ├── 01_akuisisi.ipynb
│   ├── 02_eda_etl.ipynb
│   ├── 03_analisis.ipynb
│   └── 04_pasar_dunia.ipynb
├── data/
│   ├── raw/                   respons API (JSON)
│   └── processed/             hasil olahan (CSV)
└── AI_LOG.md                  catatan penggunaan AI
```

## 5. Cara menjalankan

### Dashboard saja

Hasil olahan sudah ada di `data/processed`, jadi tidak perlu database.

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

Untuk chatbot, buat file `.env` berisi `GEMINI_API_KEY=...`. Tanpa key, chat menampilkan ringkasan langsung dari data.

### Seluruh pipeline

Kebutuhan: Python, MySQL Server, API key UN Comtrade (gratis).

1. `pip install -r requirements-notebook.txt`
2. Jalankan `sql/schema.sql` di MySQL.
3. Salin `.env.example` menjadi `.env`, lalu isi `COMTRADE_API_KEY`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, dan `GEMINI_API_KEY`.
4. Jalankan notebook berurutan: 01, 02, 03, 04.

Dataset pembanding dari Kemlu tidak disertakan di repositori. Untuk bagian pencocokan (02) dan pasar dunia (04), taruh hasil extract-nya di `data/Dataset/`.

## 6. Akuisisi data

- 60 panggilan API (5 negara × 6 tahun × 2 arus). Seluruhnya berhasil.
- **Tanpa duplikasi:** unique key `(reporter, partner, hs_code, year, trade_flow, source)` dengan `INSERT ... ON DUPLICATE KEY UPDATE`.
- **Kegagalan sebagian:** dicoba sampai 4 kali dengan jeda bertambah. Jika tetap gagal, dicatat `FAILED` dan proses lanjut. API key ditolak (401/403) menghentikan proses. Saat dijalankan ulang, kombinasi yang sudah `SUCCESS` dilewati.
- **Log:** tabel `acquisition_log` dengan status `SUCCESS`, `PARTIAL`, `EMPTY`, atau `FAILED`.

### Skema database

| Tabel             | Isi                                                                                     |
| ----------------- | --------------------------------------------------------------------------------------- |
| `trade_data`      | reporter, partner, hs_code, produk, year, trade_flow, trade_value, source, retrieved_at |
| `acquisition_log` | run_id, logged_at, partner, year, trade_flow, status, row_count, message                |
| `export_summary`  | ekspor per negara × produk, satu kolom per tahun, tahun_tersedia                        |

Detail ada di `sql/schema.sql`. Nilai dalam US$, waktu dalam UTC.

## 7. Pembersihan dan verifikasi

- 55.223 baris transaksi, tanpa duplikat dan nilai kosong.
- Kode `9999` (tidak terklasifikasi) dikeluarkan dari ranking.
- Tahun tanpa data dibiarkan kosong, bukan nol.
- Komoditas harus punya minimal 5 dari 6 tahun data di kelima negara: 430 komoditas.
- Hanya rata-rata ekspor 2023–2025 minimal US$10 juta yang diranking: 566 kombinasi, 250 komoditas.

Pencocokan dengan dataset Kemlu (2021–2024): 88,5% cocok (selisih maksimal 1%), 8,85% hanya ada di API (umumnya bernilai sangat kecil), 2,62% beda lebih dari 1%, 0,03% hanya di dataset Kemlu.

## 8. Data science

### Skor prioritas

| Indikator    | Cara hitung                     | Pengaruh                        |
| ------------ | ------------------------------- | ------------------------------- |
| Nilai ekspor | rata-rata 2023–2025             | pasar yang besar naik peringkat |
| Pertumbuhan  | pertumbuhan rata-rata per tahun | yang tumbuh cepat naik          |
| Konsistensi  | proporsi tahun yang naik        | lonjakan sesaat tertahan        |
| Kelengkapan  | tahun tersedia / 6              | data bolong turun               |

Tiga indikator pertama diubah menjadi percentile rank. Bobot patokan 25% per indikator. Pembanding 35/30/25/10 menghasilkan top 5 dan top 10 yang sama.

### K-Means

- **Tujuan:** mengelompokkan kombinasi dengan pola ekspor mirip agar strateginya bisa dibedakan.
- **Preprocessing:** log10 nilai; pertumbuhan dan volatilitas dipotong di persentil 1 dan 99 lalu diubah ke log(1+x); standardisasi.
- **Parameter:** k diuji 2–6, `n_init=20`, `random_state=42`.
- **Evaluasi:** silhouette score (terpilih k=4, sekitar 0,3) dan kestabilan antar seed.

| Kelompok                        | Jumlah | Ciri                             |
| ------------------------------- | ------ | -------------------------------- |
| Kecil dan jalan di tempat       | 257    | nilai kecil, hampir tidak tumbuh |
| Tumbuh konsisten                | 159    | tumbuh cukup cepat, sering naik  |
| Besar dan stabil                | 126    | nilai besar, fluktuasi kecil     |
| Tumbuh sangat cepat, naik turun | 24     | pertumbuhan tinggi, fluktuatif   |

Silhouette 0,3 berarti pemisahan antar kelompok lemah.

### Uji konsistensi

| Skenario                           | Top 5 tetap | Top 10 tetap | Penjelasan                                   |
| ---------------------------------- | ----------- | ------------ | -------------------------------------------- |
| Data 2025 tidak ada                | 5           | 5            | peringkat bawah peka terhadap tahun terakhir |
| Satu nilai naik 100% (peringkat 6) | 4           | 10           | naik ke peringkat 4                          |
| Tanpa nilai ekspor                 | 2           | 4            | indikator paling berpengaruh                 |
| Tanpa pertumbuhan                  | 4           | 7            | pengaruh sedang                              |
| Tanpa konsistensi                  | 4           | 8            | pengaruh kecil                               |
| Tanpa kelengkapan                  | 5           | 10           | hampir semua data sudah lengkap              |

Kesimpulan: top 5 cukup stabil terhadap bobot dan hilangnya tahun terakhir, tetapi bergantung pada indikator nilai ekspor.

## 9. Dashboard

Halaman: Ringkasan, Tren ekspor, Potensi ekspor (bobot bisa diubah), Pengelompokan, Rekomendasi, Cek produk, Simulasi, Kualitas data, Pasar dunia, dan Tanya AI.

## 10. Asisten AI

- Model: `gemini-3.5-flash-lite`, cadangan `gemini-3.8-flash`.
- AI menerima angka yang sudah dihitung sistem, bukan menghitung sendiri. Data yang dikirim bisa dilihat di halaman Tanya AI.
- Jawaban dibedakan antara fakta, perkiraan, dan pendapat di luar data.
- Perkiraan 2026 bersifat kasar. Uji menebak 2025: metode tren meleset (median) 23%, anggapan nilai tetap 18%.

### Kesalahan yang ditemukan saat pengujian

| Temuan                                                                  | Penyebab                          | Perbaikan                                           |
| ----------------------------------------------------------------------- | --------------------------------- | --------------------------------------------------- |
| Pertumbuhan tampil "2.450423660309461", mudah dibaca 2,45% padahal 245% | angka mentah dikirim ke AI        | angka diformat sebelum dikirim                      |
| Menjawab "Data tidak ada" saat diminta menjelaskan grafik               | isi grafik tidak dikirim          | isi grafik tiap halaman disertakan                  |
| Gagal menjawab (`ReadTimeout`)                                          | server lambat, batas waktu pendek | jawaban dialirkan, ada model dan ringkasan cadangan |

AI tetap bisa salah. Cocokkan angka penting dengan tabel di dashboard.

## 11. Keterbatasan

- Hanya 6 titik tahunan; 2020 tahun pandemi sehingga pertumbuhan bisa terlihat tinggi.
- Nilai nominal US$, dipengaruhi harga komoditas.
- Perubahan klasifikasi HS 2022 bisa memengaruhi sebagian kode.
- Tarif, aturan, jarak, dan kapasitas produksi belum dihitung.
- Data pasar dunia hanya sampai 2024.

## 12. Penggunaan AI dalam pengerjaan

Claude dipakai sebagai teman diskusi untuk mencari ide dan memahami proses, serta membantu rancangan, penulisan kode, pengujian, dan dokumentasi.

| Tujuan                  | Contoh permintaan                                                                                                                                                          |
| ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Menentukan tahapan      | "Bantu saya menentukan tahapan analisis potensi ekspor, mulai dari akuisisi data, EDA, ETL, skor prioritas, sampai dashboard, beserta saran metode dan tujuan tiap tahap." |
| Memahami konsep         | "Jelaskan CAGR, percentile rank, K-Means, silhouette score, dan uji skenario dengan bahasa sederhana serta contoh."                                                        |
| Memahami kode dan hasil | "Jelaskan tujuan, proses, dan output tiap code cell, serta poin yang perlu saya bahas agar bisa menyusun interpretasi sendiri."                                            |

Gemini dipakai sebagai model di fitur chatbot. Rincian tujuan, bagian yang dibantu, verifikasi, dan perubahan ada di `AI_LOG.md`.
