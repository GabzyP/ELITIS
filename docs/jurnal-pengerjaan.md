[← Kembali ke README](../README.md) · [Laporan](laporan.md) · [Arsitektur](arsitektur.md) · [Keputusan Desain](keputusan-desain.md) · [Pengujian](pengujian.md) · [Catatan Teknis](catatan-teknis.md) · **Jurnal** · [Eksplorasi Data](eksplorasi-data.md)

---

# Jurnal Pengerjaan — ELITIS

Jurnal ini mencatat pekerjaan yang dilakukan per fase beserta bukti tangkapan layar yang tersedia di `docs/screenshots/`.

| Kegiatan | Bukti |
|---|---|
| **Persiapan:** membuat repositori GitHub `GabzyP/ELITIS`, clone ke lokal, memeriksa Docker Desktop, Python, Git, dan VS Code, serta mengunduh dataset Kaggle *Game Recommendations on Steam* ke `data/incoming/`. | `setup repositori elitis.png` |
| **Kerangka repositori:** menyusun struktur proyek (`.gitignore`, `.env.example`, `requirements.txt`, `README.md`, `etl/`, `dashboard/`, `sql/`, `mongo/`, `scripts/`, `tests/`, `docs/`, `data/samples/`). | — |
| **Eksplorasi dataset:** mengukur ukuran 4 berkas (total 2.238.703.480 byte ≈ 2,24 GB), menghitung baris `games.csv` (50.872) dan `users.csv` (14.306.064), memvalidasi header & format JSON Lines `games_metadata.json`, memetakan 9 nilai `rating`, dan memverifikasi rentang `positive_ratio` 0–100. | `hitung ukuran dataset.png`, `hitung baris dataset.png`, `mengelompokkan game berdasarkan rating.png`, `memeriksa rentang nilai dan total kolom.png` |
| **Pembuatan sampel:** memotong sampel `games.csv`, `users.csv`, `recommendations.csv`, dan `games_metadata.json` ke `data/samples/` menggunakan `head` (Git Bash) agar encoding UTF-8 tetap terjaga. | `membuat data sampel.png` |
| **Rekonsiliasi eksplorasi:** membandingkan hasil `docs/eksplorasi-data.md` terhadap PRD dan mencatat kesesuaian pemetaan kolom di `docs/keputusan-desain.md`. | — |
| **Database & skema:** menyiapkan `.env`, `docker-compose.yml` (PostgreSQL 16 + MongoDB 7), `sql/schema.sql` (5 tabel + `game_stats`), dan `mongo/indexes.js`; verifikasi container healthy serta tabel/view di `psql`. | `memastikan skema tabel dan view postgre.png` |
| **ETL metadata & kohort D-1:** mengimplementasikan ETL-01 streaming JSON Lines UTF-8 ke `raw_metadata` dan `game_metadata`, uji sampel idempotent (kohort 507, Monaco `113020`), dan run penuh (50.872 dokumen, kohort Indie 27.957). | `verifikasi dokumen mongodb.png` |
| **ETL games & users:** mengimplementasikan ETL-02 (`games`, filter kohort, `positive_ratio ÷ 100`) dan ETL-03 (`users` per chunk) dengan pola `COPY` + `ON CONFLICT`; uji sampel (507 games, 1.000 users) dan run penuh (27.957 games, 14.306.063 users). | `validasi jumlah data sampel postgre.png`, `eksekusi etl seluruh dataset.png`, `verifikasi total data produksi setelah etl.png` |
| **ETL recommendations per chunk:** mengimplementasikan ETL-04 streaming `chunksize=100000`, membangun ulang sampel campuran (1.476 baris → 476 kohort), dan menjalankan run penuh 412 chunk (`41.154.794` dibaca → `10.129.675` dimuat). | `eksekusi etl seluruh dataset.png` |
| **Validasi `game_stats` & hidden gem (D-2/D-3):** memverifikasi median `total_reviews` = 46, total hidden gem = 7.337 (`MIN(positive_ratio)=0,8000`, `MAX(total_reviews)=45`), 5 sampel AC-07, serta mengonversi `game_stats` menjadi `MATERIALIZED VIEW`. | `acuan jumlah dan jatah.png`, `validasi 5 game paling elitis.png` |
| **Enrichment foto (D-4):** mengimplementasikan ETL-06 (cek CDN Steam → fallback `appdetails`, jeda 1,5 detik, backoff 429) dan menjalankan enrichment penuh 200 game D-4 (`200/200` `ok` via CDN ke `game_media`). | `enrichment.png` |
| **Live polling, scheduler & watcher:** mengimplementasikan `etl/live_polling.py`, `etl/scheduler.py` (APScheduler), dan `etl/watcher.py` (watchdog), serta menguji polling `appdetails` pada daftar D-4 yang memperbarui `live_updates` dan `games.price_usd` + `REFRESH game_stats`. | — |
| **Replay demo:** mengimplementasikan `etl/replay.py` (`--prepare` dan `--batch`) dan menjalankan siklus demo 5% (`506.484` baris dipindahkan lalu dikembalikan dalam 6 batch hingga tepat `10.129.675`, buffer `0`). | `siklus replay.png` |
| **Dasbor Streamlit 2 halaman & isolasi error DB-05:** mengimplementasikan dasbor dengan halaman *Monitoring Pipeline* (auto-refresh 5 detik via `@st.fragment`) dan *Temukan Game* (REC-01..06), serta memverifikasi isolasi error saat MongoDB dimatikan. | `tes mongo mati.png` |
| **Uji otomatis, interupsi, `--stage full` 2x, & backup/restore:** menulis 11 kasus uji `pytest` (`11 passed`), memverifikasi interupsi & run ulang ETL-04 tanpa duplikat (`10.129.675`), menjalankan `--stage full` penuh dua kali (`newly_inserted=0`), serta memvalidasi `scripts/backup.ps1` & `scripts/restore.ps1`. | `verifikasi ketiadaan duplikat.png`, `tes backup.png` |
