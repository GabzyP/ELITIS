# Laporan Pemenuhan Komponen & Persyaratan Proyek — ELITIS

[← Kembali ke README](README.md) · [Arsitektur](docs/arsitektur.md) · [Pengujian](docs/pengujian.md) · [Pratinjau Cloud Mirror](https://elitistiktok.streamlit.app/)

---

Dokumen ini menjelaskan secara terstruktur bagaimana proyek **ELITIS** (*Engine for Locating Indie Treasures in Steam*) memenuhi ketiga komponen dan persyaratan proyek Manajemen Sistem Basis Data: **Polyglot Database Architecture**, **Automated ETL Process**, dan **Real-time Data Dashboard**.

---

## 1. Polyglot Database Architecture

> **Persyaratan:** Mengimplementasikan minimal dua tipe basis data yang berbeda sesuai proposal proyek, serta menjustifikasi pemilihan tiap tipe basis data berdasarkan karakteristik data dan kebutuhan aplikasi.

### 1.1 Implementasi Dua Tipe Basis Data Berbeda

ELITIS menerapkan arsitektur **Polyglot Persistence** dengan menggabungkan **PostgreSQL 16** (basis data relasional) dan **MongoDB 7** (basis data NoSQL berorientasi dokumen). Pada lingkungan lokal keduanya dijalankan lewat [docker-compose.yml](docker-compose.yml), sedangkan pada lingkungan cermin cloud keduanya dicerminkan ke **Supabase** dan **MongoDB Atlas**. Integrasi antar-basis data di lapisan aplikasi menggunakan kunci bersama `app_id`.

| Aspek | Relational Database (PostgreSQL 16) | NoSQL Document Database (MongoDB 7) |
|---|---|---|
| **Definisi Skema & Indeks** | [sql/schema.sql](sql/schema.sql) | [mongo/indexes.js](mongo/indexes.js) |
| **Tabel / Koleksi** | `games` (`27.957` baris), `users` (`14.306.063` baris), `recommendations` (`10.129.675` baris), `live_updates`, `replay_buffer`, serta `MATERIALIZED VIEW game_stats` (`7.337` hidden gems) | `raw_metadata` (`50.872` dokumen), `game_metadata` (`27.957` kohort Indie), `game_media` (`200` game prioritas), `etl_logs` |
| **Integritas & Indeks Utama** | Primary Key + Foreign Key (`recommendations.app_id -> games`, `recommendations.user_id -> users`, `live_updates.app_id -> games`), indeks `idx_rec_app`, `idx_rec_date`, `idx_live_app_time`, `idx_game_stats_app_id`, `idx_game_stats_hidden_gem` | Indeks unik `uq_game_metadata_app_id`, `uq_game_media_app_id`, indeks multikey `idx_game_metadata_tags`, `idx_raw_metadata_app_id`, `idx_etl_logs_run_id`, `idx_etl_logs_started_at` |

### 1.2 Justifikasi Pemilihan Tipe Basis Data

Pemisahan beban kerja antara PostgreSQL dan MongoDB didasarkan pada karakteristik data Steam dan pola akses aplikasinya:

1. **Alasan Pemilihan PostgreSQL (Basis Data Relasional):**
   - **Struktur numerik ketat & relasi *many-to-many*:** Entitas `games`, `users`, `recommendations`, dan `live_updates` memiliki skema tetap dengan tipe presisi (`NUMERIC(10,2)` untuk harga USD, `NUMERIC(5,4)` untuk rasio positif, `DATE` untuk tanggal rilis, `INTEGER` untuk jumlah ulasan) serta relasi jutaan pengguna terhadap puluhan ribu game.
   - **Integritas referensial (*zero orphan records*):** Penggunaan `FOREIGN KEY` memastikan tidak ada ulasan di `recommendations` atau observasi di `live_updates` yang merujuk `app_id`/`user_id` yang tidak valid (`0` rekomendasi yatim terverifikasi oleh `tests/test_referential_integrity.py`).
   - **Agregasi statistik & peringkat cepat:** Perhitungan median ulasan kohort (`percentile_cont(0.5)` = `46` ulasan), penandaan *hidden gem* (rasio positif ≥ 80% dan jumlah ulasan < median), agregasi `COUNT`/`AVG` atas `10,13 juta` baris `recommendations`, tren bulanan, dan paginasi peringkat dieksekusi jauh lebih efisien melalui SQL dan `MATERIALIZED VIEW game_stats`.

2. **Alasan Pemilihan MongoDB (Basis Data NoSQL Dokumen):**
   - **Dokumen semi-terstruktur dengan larik `tags[]` bervariasi:** Berkas sumber `games_metadata.json` berisi teks deskripsi berpanjang variabel dan daftar tag dengan jumlah elemen yang berbeda-beda pada tiap game. Menyimpan larik `tags` secara native dengan indeks multikey (`idx_game_metadata_tags`) membuat penyaringan kohort `"Indie"` dan agregasi frekuensi tag (`$unwind`) jauh lebih ringkas dibandingkan membuat tabel penghubung (*junction table*) relasional.
   - **Ketertelusuran data mentah (*raw provenance*) & skema fleksibel:** Koleksi `raw_metadata` menyimpan seluruh `50.872` dokumen asli apa adanya untuk audit, `game_media` menyimpan objek URL media/tangkapan layar yang atributnya dapat bervariasi antar-sumber (CDN vs `appdetails`), dan `etl_logs` mencatat riwayat eksekusi tiap tahap dengan struktur catatan yang fleksibel.

---

## 2. Automated ETL Process

> **Persyaratan:** Mendefinisikan dan terhubung ke sumber data secara jelas, menerapkan skrip transformasi data mentah ke format/tipe yang sesuai, serta membangun pipeline otomatis untuk mengalirkan dan menyimpan data secara efisien ke kedua basis data poliglot.

### 2.1 Data Source Definition

ELITIS terhubung secara terdefinisi ke **dua jenis sumber data** (berkas datar lokal dan API eksternal) yang konfigurasinya dipusatkan pada [etl/config.py](etl/config.py):

1. **Flat Files — Dataset Kaggle *[Game Recommendations on Steam](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)*:**
   - Diletakkan pada `data/incoming/` (serta potongan uji pada `data/samples/`):
     - `games_metadata.json` (JSON Lines, `50.872` dokumen deskripsi & tag)
     - `games.csv` (`50.872` baris katalog game)
     - `users.csv` (`14.306.064` baris profil pengguna)
     - `recommendations.csv` (`41.154.794` baris ulasan pengguna)
   - Pembacaan dikelola oleh [etl/extract.py](etl/extract.py) melalui `iter_metadata_jsonl`, `read_games_csv`, `iter_users_chunks`, dan `iter_recommendations_chunks`.

2. **External APIs & CDN — Steam:**
   - **Steam CDN** (`https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg`) dan **Steam Store API** (`https://store.steampowered.com/api/appdetails`) diakses memakai sesi HTTP dengan `RateLimiter` dan *exponential backoff* (`_request_with_backoff`) di [etl/enrichment.py](etl/enrichment.py) (pengayaan 200 game prioritas) dan [etl/live_polling.py](etl/live_polling.py) (pemantauan harga live).

### 2.2 Data Transformation

Seluruh proses pembersihan, validasi tipe, dan penyaringan aturan bisnis diimplementasikan pada [etl/transform.py](etl/transform.py) dan [etl/live_polling.py](etl/live_polling.py):

- **`transform_metadata_record`:** Memvalidasi `app_id` (`parse_valid_app_id`), membersihkan larik tag (`_clean_tags`), dan memisahkan salinan mentah untuk `raw_metadata` dari dokumen bersih untuk `game_metadata`.
- **`transform_games_df`:** Menyaring katalog agar hanya memuat game yang masuk kohort `"Indie"` (`27.957` lolos, `22.915` non-Indie dibuang), menormalisasi `positive_ratio` dari skala `0..100` menjadi `0..1`, serta mengonversi tipe boolean platform (`_parse_bool`), tanggal ISO (`_parse_iso_date`), dan bilangan bulat non-negatif (`_parse_non_negative_int`).
- **`transform_users_chunk` & `transform_recommendations_chunk`:** Memvalidasi tipe data secara bertahap per *chunk*, membuang `user_id` tidak valid (`1` baris pada `users.csv`), serta membuang rekomendasi di luar kohort Indie atau tanpa referensi valid (`31.025.097` di luar kohort dan `22` pengguna tidak ditemukan dari total `41.154.794` baris).
- **`parse_appdetails_poll_fields`:** Mengonversi respons JSON `price_overview` Steam (satuan sen) ke nilai harga USD bertipe `Decimal` serta mengekstrak jumlah rekomendasi Steam.

### 2.3 Data Streaming & Saving (Automated Pipeline)

Pipeline aliran dan penyimpanan otomatis dibangun agar efisien untuk data puluhan juta baris, idempoten saat dijalankan ulang, dan mampu berjalan tanpa campur tangan manual:

1. **Chunked Streaming & Penulisan Cepat Idempoten ([etl/load.py](etl/load.py) & [etl/run_etl.py](etl/run_etl.py)):**
   - Berkas besar (`users.csv` dan `recommendations.csv`) dialirkan per *chunk* (`chunksize=100.000` baris) sehingga pemakaian RAM tetap terkendali.
   - Penulisan ke PostgreSQL memakai protokol **`COPY ... FROM STDIN`** ke tabel sementara (`tmp_games`, `tmp_users`, `tmp_recommendations`) diikuti `INSERT ... ON CONFLICT DO UPDATE / DO NOTHING` (`upsert_games_copy`, `upsert_users_copy`, `upsert_recommendations_copy`), lalu memperbarui agregat dengan `refresh_game_stats` (`REFRESH MATERIALIZED VIEW CONCURRENTLY`).
   - Penulisan ke MongoDB memakai *bulk upsert* idempoten (`upsert_metadata_batch`, `upsert_game_media_doc`) dan mencatat log lengkap setiap tahap ke koleksi `etl_logs`.

2. **Otomasi Berkelanjutan & Simulasi Aliran Data:**
   - **Penjadwalan Berkala ([etl/scheduler.py](etl/scheduler.py)):** Memakai `APScheduler` (`run_scheduler`) untuk menjalankan pemantauan harga Steam secara periodik sesuai `POLLING_INTERVAL_MINUTES`.
   - **Pemantau Berkas Otomatis ([etl/watcher.py](etl/watcher.py)):** Memakai `watchdog.observers.Observer` (`IncomingFileHandler`) untuk mendeteksi berkas baru di `data/incoming/` dan memicu tahapan ETL yang relevan secara otomatis.
   - **Simulasi Streaming Replay ([etl/replay.py](etl/replay.py)):** Memindahkan sebagian ulasan ke `replay_buffer` (`prepare_replay`) lalu mengalirkan kembali secara bertahap (`run_replay_batches`, mis. `100.000` baris per batch dengan jeda `5` detik) untuk menguji pembaruan near real-time.
   - **Pipeline CI Terjadwal ([.github/workflows/pipeline.yml](.github/workflows/pipeline.yml)):** GitHub Actions menjalankan layanan Docker PostgreSQL 16 + MongoDB 7 dan mengeksekusi `python -m etl.run_etl --stage full --sample` secara otomatis setiap hari (`cron: "23 21 * * *"` / 04:23 WIB) serta pada setiap *push* ke `etl/**` dan `sql/**`.

---

## 3. Real-time Data Dashboard

> **Persyaratan:** Merancang dan mengimplementasikan satu dasbor terpadu yang menampilkan data dari sistem basis data hibrida secara real-time, serta menyajikan wawasan bermakna yang relevan dengan studi kasus.

### 3.1 Satu Dasbor Terpadu Lintas Basis Data & Near Real-Time

ELITIS mengimplementasikan **satu aplikasi dasbor Streamlit halaman tunggal** ([dashboard/app.py](dashboard/app.py) dan [dashboard/shared.py](dashboard/shared.py)) yang menggabungkan pembacaan PostgreSQL dan MongoDB secara serentak lewat kunci `app_id`:

- **Integrasi Hibrida:** Menggabungkan metrik ulasan, harga, peringkat, dan status *hidden gem* dari PostgreSQL (`game_stats`, `recommendations`, `live_updates`) dengan deskripsi, agregasi tag (`$unwind`), URL media `game_media`, serta status eksekusi `etl_logs` dari MongoDB. Untuk game di luar `200` dokumen `game_media`, gambar header diselesaikan *on-demand* langsung di peramban dari Steam CDN (`loading="lazy"`) dengan fallback SVG sebaris tanpa menulis balik ke basis data.
- **Pembaruan Near Real-Time Terukur:**
  - Pada **mode produksi lokal**, panel `Log ETL & Live Updates` di tab **Pipeline** berjalan di dalam `@st.fragment(run_every=5)` (`_render_pipeline_live_panels`) sehingga perubahan hasil polling harga maupun *replay* batch langsung tampil otomatis tiap 5 detik tanpa *reload* halaman penuh dan tanpa mengganggu interaksi di tab lain.
  - Pada **mode cermin cloud** (`ELITIS_DEPLOYMENT=cloud`, live di [elitistiktok.streamlit.app](https://elitistiktok.streamlit.app/)), auto-refresh dinonaktifkan dengan label status `"Data snapshot — diperbarui saat ekspor ulang"` agar penggunaan kuota Supabase/Atlas tetap hemat sementara seluruh analitik lintas basis data tetap dapat dijelajahi.

### 3.2 Wawasan Bermakna (Meaningful Insights) untuk Studi Kasus Steam Indie

Antarmuka dibagi ke dalam pita Hero + KPI global serta **4 tab utama** yang langsung menjawab permasalahan penemuan game indie berkualitas:

| Bagian / Tab | Wawasan Utama yang Disajikan | Sumber Basis Data |
|---|---|---|
| **Hero, Strip Status & Pita KPI** | Ringkasan kesehatan pipeline (`eksekusi terakhir`, status ETL, sinkron live updates), pencarian cepat, tombol **Hidden Gem Acak**, serta 4 KPI global (`27.957` game indie, `7.337` hidden gem, `46` median ulasan, `200` game terlacak live). | PostgreSQL + MongoDB |
| **Tab Ringkasan** | **8 kategori tag teratas** di kohort Indie (agregasi `$unwind`) beserta **8 kartu Hidden Gem terbaik per kategori** yang sudah dideduplikasi (setiap game tampil maksimal satu kali). | MongoDB + PostgreSQL |
| **Tab Jelajahi Game** | **Mesin Rekomendasi Rule-Based** berdasarkan kata kunci, tag favorit, batas harga USD, dan platform dengan rumus skor transparan (`50%` kecocokan tag + `30%` rasio positif + `20%` bonus hidden gem; contoh terverifikasi: *Monaco* = `77,6`), ditambah **Penjelajah Hidden Gems Lengkap** (`7.337` game / `367` halaman). | PostgreSQL + MongoDB |
| **Tab Pipeline** | **Corong Pipeline ETL** (perbandingan baris masuk vs lolos filter tiap tahap), **Saturasi Tags** (memetakan tag *niche* berkualitas tinggi vs padat), **Harga vs Positive Ratio**, **Tren Rekomendasi Bulanan**, **Top 10 Game Indie**, serta tabel lebar penuh **Log ETL** dan **Live Updates** (perbandingan harga sebelumnya vs terbaru). | PostgreSQL + MongoDB |
| **Tab Kualitas Data** | Audit transparansi kualitas data: persentase kelengkapan per kolom (deskripsi `79,61%`, `helpful`/`funny`/`hours_played`/`release_date` `100%`), tabel konsistensi (`0` duplikat `review_id`, `0` orphan, `0` pelanggaran kriteria hidden gem), serta keterbatasan dataset & Steam API. | Hasil Audit Produksi |

---

## Ringkasan Bukti Verifikasi

- **Pengujian Otomatis (`python -m pytest tests/ -v`):** `11/11` kasus uji lulus (konsistensi jumlah PostgreSQL ↔ MongoDB, integritas referensial 0 orphan, validitas batas hidden gem, idempotensi ETL sampel, ketepatan skor rekomendasi *Monaco*, dan fallback enrichment CDN → `appdetails`).
- **Verifikasi Antarmuka (Playwright & Agent API):** Keempat tab terverifikasi pada mode lokal dan cermin cloud tanpa exception, dengan bukti tangkapan layar terbaru di `docs/screenshots/`.
- **Dokumen Pendukung Lainnya:** [README.md](README.md) · [docs/arsitektur.md](docs/arsitektur.md) · [docs/pengujian.md](docs/pengujian.md) · [docs/keputusan-desain.md](docs/keputusan-desain.md) · [docs/catatan-teknis.md](docs/catatan-teknis.md) · [docs/jurnal-pengerjaan.md](docs/jurnal-pengerjaan.md).
