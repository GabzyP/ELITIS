[← Kembali ke README](../README.md) · [Laporan](../laporan.md) · **Arsitektur** · [Keputusan Desain](keputusan-desain.md) · [Pengujian](pengujian.md) · [Catatan Teknis](catatan-teknis.md) · [Jurnal](jurnal-pengerjaan.md) · [Eksplorasi Data](eksplorasi-data.md)

---

# Arsitektur Basis Data Poliglot & Pipeline ETL ELITIS

Dokumen ini merangkum arsitektur teknis terpusat **ELITIS** (*Engine for Locating Indie Treasures in Steam*).

## 1. Gambaran Umum Arsitektur Poliglot

ELITIS memisahkan penyimpanan data sesuai struktur dan pola kueri melalui pola **Polyglot Persistence**, dihubungkan lewat kunci `app_id` pada lapisan aplikasi dan `user_id` di gudang relasional:

1. **NoSQL Document Store — MongoDB 7 / Atlas (`elitis`):**
   - `raw_metadata`: Menampung seluruh `50.872` dokumen mentah dari `games_metadata.json` sebagai jejak audit sumber.
   - `game_metadata`: Menampung `27.957` dokumen terkurasi untuk kohort Indie, menyimpan deskripsi dan larik `tags[]` untuk agregasi `$unwind` serta filter kata kunci/tag.
   - `game_media`: Menyimpan URL header gambar & store terverifikasi untuk `200` game prioritas.
   - `etl_logs`: Mencatat status, waktu, jumlah baris terbaca/dimuat/dibuang per tahap (`metadata`, `games`, `users`, `recommendations`, `enrichment`, `polling`, `replay`).
2. **Relational Warehouse — PostgreSQL 16 / Supabase (`elitis`):**
   - `games` (`27.957` baris): Atribut harga, rasio positif, total ulasan, platform (`win`/`mac`/`linux`), tanggal rilis, dan `total_recommendations`.
   - `users` (`14.306.063` baris lokal): Entitas pengguna Steam dengan pembersihan `user_id` invalid (`1` dibuang saat ETL penuh).
   - `recommendations` (`10.129.675` baris lokal): Ulasan sah yang terhubung lewat Foreign Key ke `games(app_id)` dan `users(user_id)`.
   - `live_updates` & `replay_buffer`: Penampung observasi harga/rekomendasi Steam Store API dan penyangga demo aliran batch.
   - `game_stats` (`MATERIALIZED VIEW` di lokal / `TABLE` hasil salinan di cermin cloud): Agregasi metrik ulasan dan flag boolean `is_hidden_gem` (rasio positif ≥ 80% dan jumlah ulasan < median).
3. **Orkestrasi Near Real-Time & Otomasi:**
   - `etl/run_etl.py`: CLI orkestrasi seluruh tahap pipeline (penuh, `--sample`, enrichment, polling, replay).
   - `etl/scheduler.py` (APScheduler) & `etl/watcher.py` (Watchdog): Polling berkala dan ingestion otomatis saat berkas baru diletakkan di `data/incoming/`.
4. **Antarmuka Penyajian — Streamlit 4-Tab (`dashboard/`):**
   - Halaman tunggal terpadu ([dashboard/app.py](../dashboard/app.py) & [dashboard/shared.py](../dashboard/shared.py)) dengan 4 tab navigasi (`Ringkasan`, `Jelajahi Game`, `Pipeline`, `Kualitas Data`).
   - Gambar header game di luar 200 dokumen `game_media` diselesaikan *on-demand* di peramban via Steam CDN (`https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg`) dengan `loading="lazy"` serta fallback inline SVG tanpa menulis balik ke basis data.

## 2. Alur Pipeline ETL

```mermaid
flowchart LR
    S["1. Sumber Data<br/>Kaggle Steam CSV/JSON + Steam API"] --> E["2. Extract & Transform<br/>Chunk 100k · Filter Kohort Indie"]
    E -->|"Kohort & Metadata"| M[("MongoDB 7 / Atlas<br/>raw_metadata · game_metadata<br/>game_media · etl_logs")]
    E -->|"Relasional 3NF + FK"| P[("PostgreSQL 16 / Supabase<br/>games · users · recommendations<br/>live_updates · game_stats")]
    M --> D["3. Streamlit 4-Tab UI<br/>Ringkasan · Jelajahi · Pipeline · Kualitas"]
    P --> D
```

## 3. Strategi Konsistensi, Skema Cloud & Dual Mode

- **Idempotency & Zero-Orphan Parity:** Penulisan PostgreSQL memakai `ON CONFLICT DO UPDATE` / `DO NOTHING` pada kunci primer, dan MongoDB menggunakan `UpdateOne(..., upsert=True)` pada `app_id`. Jumlah baris `games` (`27.957`) sama persis dengan kohort `"Indie"` di `game_metadata` (terverifikasi `pytest`).
- **Mode Produksi Lokal vs Cermin Cloud:**
  - **Produksi Lokal (Docker):** Menyimpan 100% dataset penuh; tab `Pipeline` menjalankan `@st.fragment(run_every=5)` hanya pada panel `Log ETL & Live Updates`.
  - **Cermin Cloud (Supabase + MongoDB Atlas):** Mengisi variabel lingkungan via jembatan `st.secrets` saat `ELITIS_DEPLOYMENT=cloud`. Tabel `recommendations` (`252.733` baris, `review_id % 40 = 0`) dan `users` (`225.992` baris) disalin sebagai sampel sistematis ±2,5%, sementara `games` (`27.957`), `game_stats` (termasuk `7.337` hidden gem), dan 4 koleksi MongoDB dipertahankan utuh. Auto-refresh dimatikan sepenuhnya di mode cloud.
