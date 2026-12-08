<div align="center" id="top">

<a href="#arsitektur-pipeline">
  <img src="docs/assets/hero-banner.svg" alt="ELITIS Engine for Locating Indie Treasures in Steam Banner" width="100%" />
</a>

<br />
<br />

<p>
  <img src="https://img.shields.io/badge/Python-3.11+-141820?style=for-the-badge&amp;logo=python&amp;logoColor=E8B33C" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Streamlit-4_Tab_Dashboard-E5484D?style=for-the-badge&amp;logo=streamlit&amp;logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/PostgreSQL-16_Warehouse-141820?style=for-the-badge&amp;logo=postgresql&amp;logoColor=E8B33C" alt="PostgreSQL 16" />
  <img src="https://img.shields.io/badge/MongoDB-7_%26_Atlas-141820?style=for-the-badge&amp;logo=mongodb&amp;logoColor=2FBF9B" alt="MongoDB" />
  <img src="https://img.shields.io/badge/Supabase-Cloud_Mirror-141820?style=for-the-badge&amp;logo=supabase&amp;logoColor=2FBF9B" alt="Supabase" />
  <img src="https://img.shields.io/badge/Docker-Compose_Ready-141820?style=for-the-badge&amp;logo=docker&amp;logoColor=white" alt="Docker Compose" />
  <img src="https://img.shields.io/badge/Pytest-11_Passed-2FBF9B?style=for-the-badge&amp;logo=pytest&amp;logoColor=0E1116" alt="Pytest 11 Passed" />
</p>

<p>
  <img src="docs/assets/icons/pulse-dot.svg" width="13" height="13" align="absmiddle" alt="Live Status" />
  <strong>Mode Produksi &amp; Cloud Aktif:</strong>
  PostgreSQL 16 + MongoDB 7 (0 Orphan Records · 27.957 Kohort Indie) &bull;
  <a href="https://elitistiktok.streamlit.app/">Pratinjau</a>
</p>

<p>
  <a href="#ringkasan-eksekutif">Ringkasan</a> &bull;
  <a href="#arsitektur-pipeline">Arsitektur Pipeline</a> &bull;
  <a href="#galeri-dashboard">Galeri UI</a> &bull;
  <a href="#fitur-utama">Fitur &amp; Definisi</a> &bull;
  <a href="#quick-start">Quick Start</a> &bull;
  <a href="#pengujian-terintegrasi">Pengujian</a> &bull;
  <a href="#tim-dan-dokumentasi">Tim &amp; Docs</a>
</p>

</div>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="ringkasan-eksekutif">
  <img src="docs/assets/icons/activity.svg" width="22" height="22" align="absmiddle" alt="" />
  Ringkasan Eksekutif &amp; Skala Data Riil
</h2>

**ELITIS** (*Engine for Locating Indie Treasures in Steam*) adalah sistem pipeline ETL *near real-time* dan dasbor penemuan game indie berbasis arsitektur **Polyglot Persistence**. Steam menampung puluhan ribu game indie yang sering tenggelam di balik judul arus utama; ELITIS menyaring katalog penuh menjadi kohort terkurasi **Indie**, mengidentifikasi *hidden gem* berbasis metrik objektif, melacak pergerakan harga Steam Store API secara berkala, serta menyediakan mesin rekomendasi *rule-based* yang transparan.

Sumber data produksi menggabungkan:
- **Dataset Kaggle [Game Recommendations on Steam](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)** (4 berkas lokal di `data/incoming/`: `games_metadata.json`, `games.csv`, `users.csv`, `recommendations.csv`).
- **Steam CDN &amp; Steam Store API (`appdetails`)**: Pengayaan media terverifikasi untuk 200 game prioritas, resolusi gambar header *on-demand* pada antarmuka, dan pemantauan harga live.

<table>
  <thead>
    <tr>
      <th>Metrik Terverifikasi</th>
      <th>Nilai Produksi Lokal</th>
      <th>Keterangan Teknis</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Dokumen Metadata Sumber</strong></td>
      <td><code>50.872 game</code></td>
      <td>Disimpan mentah di <code>raw_metadata</code> (MongoDB) untuk ketertelusuran penuh; 22.915 non-Indie disaring</td>
    </tr>
    <tr>
      <td><strong>Kohort Indie Terindeks</strong></td>
      <td><code>27.957 game</code></td>
      <td>Jumlah baris tabel <code>games</code> PostgreSQL = tepat kohort tag <code>"Indie"</code> di <code>game_metadata</code> (selisih 0)</td>
    </tr>
    <tr>
      <td><strong>Hidden Gems Terdeteksi</strong></td>
      <td><code>7.337 game</code></td>
      <td>Game kohort dengan <code>positive_ratio &gt;= 0,80</code> dan <code>total_reviews &lt; median (46)</code> di <code>game_stats</code></td>
    </tr>
    <tr>
      <td><strong>Pengguna &amp; Ulasan Kohort</strong></td>
      <td><code>14.306.063 user</code> &middot; <code>10.129.675 ulasan</code></td>
      <td>41.154.794 baris <code>recommendations.csv</code> diproses per <em>chunk</em> 100k; 31.025.119 di luar kohort/invalid dibuang</td>
    </tr>
    <tr>
      <td><strong>Integritas Referensial &amp; Kualitas</strong></td>
      <td><code>0 Orphan Records</code></td>
      <td>0 rekomendasi yatim, 0 duplikat <code>review_id</code>, 0 pelanggaran kriteria hidden gem pada audit <code>tests/</code> penuh</td>
    </tr>
    <tr>
      <td><strong>Game Terlacak &amp; Pengujian</strong></td>
      <td><code>200 game prioritas</code> &middot; <code>11/11 Pytest</code></td>
      <td>200 dokumen <code>game_media</code> + resolusi CDN Steam <em>lazy</em> peramban; 11 kasus uji otomatis &amp; Playwright UI lulus</td>
    </tr>
  </tbody>
</table>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="arsitektur-pipeline">
  <img src="docs/assets/icons/layers.svg" width="22" height="22" align="absmiddle" alt="" />
  Arsitektur Pipeline Poliglot (PostgreSQL + MongoDB)
</h2>

<p align="center">
  <img src="docs/assets/pipeline-flow.svg" alt="Diagram Aliran Pipeline ETL ELITIS" width="100%" />
</p>

<details>
<summary><strong>Lihat Diagram Topologi Struktural (Mermaid)</strong></summary>

```mermaid
flowchart LR
    SRC["Kaggle Steam Dataset<br/>50.872 Game · 41,15 Jt Ulasan"] --> EXT["Extract & Transform<br/>Filter Kohort Indie<br/>Chunk 100k + Drop Invalid"]
    EXT -->|"Mentah & Tags"| MG[("MongoDB 7 / Atlas<br/>raw_metadata · game_metadata<br/>game_media · etl_logs")]
    EXT -->|"Relasional 3NF"| PG[("PostgreSQL 16 / Supabase<br/>games · users · recommendations<br/>live_updates · game_stats")]
    API["Steam CDN &amp; Store API"] --> ENR["Enrichment &amp; Live Polling<br/>200 Game Prioritas + APScheduler"]
    ENR --> MG
    ENR --> PG
    MG --> UI["Dasbor Streamlit 4-Tab<br/>Ringkasan · Jelajahi Game<br/>Pipeline · Kualitas Data"]
    PG --> UI
```

</details>

Detail lengkap arsitektur poliglot, batas tanggung jawab antar-basis data, dan sinkronisasi cermin cloud didokumentasikan pada [docs/arsitektur.md](docs/arsitektur.md).

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="galeri-dashboard">
  <img src="docs/assets/icons/preview.svg" width="22" height="22" align="absmiddle" alt="" />
  Galeri Pratinjau Dashboard (Terverifikasi Playwright)
</h2>

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center">
        <img src="docs/screenshots/halaman_ringkasan.png" alt="Hero Editorial, Strip Status &amp; Pita KPI Ringkasan" width="100%" />
      </p>
      <p align="center"><strong>1. Hero Editorial, Strip Status &amp; Pita KPI</strong><br /><sub>Kotak cari Hero, tombol <em>Hidden Gem Acak</em>, terminal eksekusi terakhir, strip status 1 baris, dan pita KPI <code>27.957 | 7.337 | 46 | 200</code>.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center">
        <img src="docs/screenshots/halaman_ringkasan_kartu.png" alt="Tab Ringkasan Kartu Kategori &amp; Hidden Gem Terbaik" width="100%" />
      </p>
      <p align="center"><strong>2. Kategori Teratas &amp; Hidden Gem Terbaik per Kategori</strong><br /><sub>8 kartu kategori teratas dari agregasi <code>$unwind tags</code> serta 8 <em>hidden gem</em> teratas unik tanpa duplikasi lintas kategori.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center">
        <img src="docs/screenshots/halaman_jelajahi.png" alt="Tab Jelajahi Game dan Skor Rule-Based" width="100%" />
      </p>
      <p align="center"><strong>3. Jelajahi Game &amp; Rekomendasi Rule-Based</strong><br /><sub>Filter kata kunci, multi-tag favorit, batas harga USD, dan platform dengan perhitungan skor transparan serta alasan rekomendasi.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center">
        <img src="docs/screenshots/halaman_pipeline_live.png" alt="Tab Pipeline Log ETL dan Tabel Live Updates" width="100%" />
      </p>
      <p align="center"><strong>4. Monitoring Log ETL &amp; Live Updates</strong><br /><sub>Tabel lebar penuh <code>etl_logs</code> ber-timestamp lengkap serta <code>live_updates</code> dengan pemformatan <code>&mdash;</code> dan fragment refresh 5 detik (mode lokal).</sub></p>
    </td>
  </tr>
</table>

<details>
<summary><strong>Lihat Screenshot Tambahan (Grafik Pipeline, Kualitas Data, Gambar CDN On-Demand, &amp; Mobile)</strong></summary>

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><img src="docs/screenshots/halaman_pipeline.png" alt="Grafik Tren Rekomendasi &amp; Top 10" width="100%" /></p>
      <p align="center"><strong>Tren Rekomendasi &amp; Top 10 Game</strong></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><img src="docs/screenshots/halaman_kualitas.png" alt="Tab Kualitas Data Kelengkapan &amp; Konsistensi" width="100%" /></p>
      <p align="center"><strong>Tab Kualitas Data &amp; Konsistensi</strong></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><img src="docs/screenshots/ondemand_page100.png" alt="Penjelajah Hidden Gems Halaman 100 dengan Gambar CDN On-Demand" width="100%" /></p>
      <p align="center"><strong>Penjelajah 367 Halaman (Hal. 100) &mdash; CDN On-Demand</strong></p>
    </td>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><img src="docs/screenshots/ondemand_search_nontracked.png" alt="Pencarian Game Non-Terlacak Mustache in Hell" width="100%" /></p>
      <p align="center"><strong>Kartu Hasil Pencarian Game Non-Terlacak</strong></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><img src="docs/screenshots/halaman_mobile.png" alt="Tampilan Responsif Seluler ELITIS" width="60%" /></p>
      <p align="center"><strong>Tampilan Responsif Seluler (390px)</strong></p>
    </td>
  </tr>
</table>

</details>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="fitur-utama">
  <img src="docs/assets/icons/database.svg" width="22" height="22" align="absmiddle" alt="" />
  Kemampuan Inti, Stack Teknologi &amp; Definisi Operasional
</h2>

<table>
  <thead>
    <tr>
      <th>Komponen / Modul</th>
      <th>Teknologi Utama</th>
      <th>Kemampuan Teknis</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Ekstraksi, Transformasi &amp; Load</strong><br /><code>etl/extract.py</code>, <code>transform.py</code>, <code>load.py</code></td>
      <td>Python 3.11+, Pandas, Psycopg 3, PyMongo</td>
      <td>Ingestion per <em>chunk</em> 100.000 baris untuk 41,15 juta rekomendasi, pemfilteran kohort <code>Indie</code>, serta upsert idempoten lintas database.</td>
    </tr>
    <tr>
      <td><strong>Enrichment, Polling &amp; Replay</strong><br /><code>etl/enrichment.py</code>, <code>live_polling.py</code>, <code>replay.py</code></td>
      <td>Requests, Steam Store API, APScheduler, Watchdog</td>
      <td>Enrichment 200 game prioritas (CDN &amp; fallback <code>appdetails</code>), pemantauan harga berkala, pemantau berkas <code>data/incoming/</code>, dan demo aliran batch <code>replay_buffer</code>.</td>
    </tr>
    <tr>
      <td><strong>Gudang Data Relasional (SQL)</strong><br /><code>sql/schema.sql</code></td>
      <td>PostgreSQL 16 / Supabase</td>
      <td>Tabel <code>games</code>, <code>users</code>, <code>recommendations</code>, <code>live_updates</code>, <code>replay_buffer</code> berintegritas FK/PK serta <code>MATERIALIZED VIEW game_stats</code> (median &amp; hidden gem).</td>
    </tr>
    <tr>
      <td><strong>Penyimpanan Dokumen (NoSQL)</strong><br /><code>mongo/indexes.js</code></td>
      <td>MongoDB 7 / Atlas</td>
      <td>4 koleksi (<code>raw_metadata</code>, <code>game_metadata</code>, <code>game_media</code>, <code>etl_logs</code>) dengan indeks unik <code>app_id</code> dan agregasi <code>$unwind</code> tag kohort.</td>
    </tr>
    <tr>
      <td><strong>Dasbor 4-Tab &amp; Gambar On-Demand</strong><br /><code>dashboard/app.py</code>, <code>dashboard/shared.py</code></td>
      <td>Streamlit 1.37+, Plotly, HTML/CSS Editorial</td>
      <td>Halaman tunggal 4 tab pil, cache bertingkat (<code>ttl=300</code> batch &amp; <code>ttl=15</code> log), fragment auto-refresh 5 detik khusus panel live lokal (mati di cloud), dan resolusi gambar Steam CDN <code>loading="lazy"</code> ber-fallback SVG.</td>
    </tr>
    <tr>
      <td><strong>Backup, Restore &amp; Cloud Mirror</strong><br /><code>scripts/</code>, <code>tests/</code></td>
      <td>PowerShell, Bash, Pytest</td>
      <td>Backup/restore lokal terisolasi serta ekspor/muat cermin cloud Supabase + Atlas terverifikasi 11 kasus uji otomatis.</td>
    </tr>
  </tbody>
</table>

<details open>
<summary><strong>Definisi Operasional &amp; Rumus Skor Rekomendasi Rule-Based</strong></summary>

| Konsep | Definisi Terverifikasi |
|--------|------------------------|
| **Kohort Indie** | Himpunan `app_id` pada `game_metadata` yang elemen `tags`-nya mengandung `"Indie"` secara persis (**27.957** game). |
| **Median Ulasan Kohort** | Median `total_reviews` atas seluruh baris `games` pada kohort Indie (**46** ulasan). |
| **Kriteria Hidden Gem** | Game kohort dengan `positive_ratio >= 0,80` **dan** `total_reviews < median_kohort` (**7.337** game). |
| **Batas Game Terlacak** | Maksimal 200 game prioritas untuk enrichment &amp; polling, diurutkan dari *hidden gems* (`positive_ratio DESC, total_reviews DESC`), dilengkapi dari `total_recommendations DESC`. |
| **Pembaruan Near Real-Time** | Ingestion bertahap per chunk, live polling harga, dan auto-refresh 5 detik khusus panel `Log ETL & Live Updates` pada mode lokal. |
| **Skor Rekomendasi Rule-Based** | Pemeringkatan transparan pada tab **Jelajahi Game** berdasarkan kecocokan tag, rasio positif, dan bonus hidden gem. |

```text
skor = 100 × (0,50 × fraksi_tag_cocok + 0,30 × positive_ratio + 0,20 × bonus_hidden_gem)
```

Contoh — *Monaco: What's Yours Is Mine* (`app_id 113020`, `positive_ratio = 0,92`, bukan hidden gem) dengan pilihan tag `[Stealth, Co-op, Heist]`:

```text
skor = 100 × (0,50 × 3/3 + 0,30 × 0,92 + 0,20 × 0) = 100 × (0,50 + 0,276 + 0) = 77,6
```

</details>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="quick-start">
  <img src="docs/assets/icons/terminal.svg" width="22" height="22" align="absmiddle" alt="" />
  Panduan Menjalankan Sistem &amp; Struktur Repositori
</h2>

**Prasyarat:** Docker Desktop + Docker Compose, Python 3.11+, dan 4 berkas dataset Kaggle *[Game Recommendations on Steam](https://www.kaggle.com/datasets/antonkozyriev/game-recommendations-on-steam)* di `data/incoming/`.

<details open>
<summary><strong>Opsi A &mdash; Produksi Lokal Penuh (Docker PostgreSQL 16 + MongoDB 7 + Streamlit)</strong></summary>

```bash
# 1. Konfigurasi lingkungan & instal dependensi Python
cp .env.example .env
pip install -r requirements.txt

# 2. Nyalakan PostgreSQL 16 & MongoDB 7 (skema SQL terbuat otomatis)
docker compose up -d
docker compose ps

# 3. Jalankan pipeline ETL penuh (metadata -> games -> users -> recommendations)
python -m etl.run_etl --stage full

# 4. (Opsional) Jalankan enrichment 200 game prioritas dan live polling harga Steam
python -m etl.run_etl --stage enrichment
python -m etl.run_etl --stage polling

# 5. Buka dasbor Streamlit lokal (http://localhost:8501)
streamlit run dashboard/app.py
```

</details>

<details>
<summary><strong>Opsi B &mdash; Pengujian Sampel Cepat, Demo Replay, Scheduler, Watcher &amp; Backup/Restore</strong></summary>

```bash
# Eksekusi ETL cepat pada data sampel atau per tahap
python -m etl.run_etl --stage full --sample
python -m etl.run_etl --stage metadata   # urutan wajib: metadata -> games -> users -> recommendations

# Demo aliran replay (memindahkan 5% ulasan terbaru ke buffer lalu memproses ulang per 100k baris/5 dtk)
python -m etl.run_etl --stage replay --prepare --fraction 0.05
python -m etl.run_etl --stage replay --batch 100000 --interval 5

# Otomasi polling terjadwal & pemantau berkas masuk
python -m etl.scheduler
python -m etl.watcher
```

```powershell
# Backup & Restore database (PowerShell / Bash: scripts/backup.sh & scripts/restore.sh)
.\scripts\backup.ps1
.\scripts\restore.ps1
```

</details>

<details>
<summary><strong>Opsi C &mdash; Cermin Cloud (Streamlit Cloud + Supabase + MongoDB Atlas)</strong></summary>

Dasbor yang sama mendukung mode cloud statis (`ELITIS_DEPLOYMENT=cloud`, live di [elitistiktok.streamlit.app](https://elitistiktok.streamlit.app/)) menggunakan injeksi `st.secrets` di [dashboard/shared.py](dashboard/shared.py) sebelum `get_settings()`:
- **Skema &amp; Muatan Cloud:** Seluruh 27.957 `games`/`game_stats` (termasuk 7.337 hidden gem) dan 4 koleksi MongoDB dipertahankan utuh, sedangkan `recommendations` berisi sampel sistematis ±2,5% (`252.733` baris, `review_id % 40 = 0`) disertai `225.992` `users` yang merujuknya.
- **Perilaku UI Cloud:** Auto-refresh 5 detik dimatikan sepenuhnya untuk menjaga kuota Supabase/Atlas, dengan lencana status hero `"Data snapshot — diperbarui saat ekspor ulang"`.
- **Skrip Ekspor/Muat Cermin:** `scripts/export-cloud.ps1` dan `scripts/load-cloud.ps1` (membaca kredensial terisolasi dari `.env.cloud` yang di-gitignore).

</details>

<details>
<summary><strong>Struktur Repositori Aktual</strong></summary>

```text
ELITIS/
├── .streamlit/config.toml        # Tema gelap Steam merah (#0E1116 / #E5484D)
├── docker-compose.yml            # Layanan PostgreSQL 16 & MongoDB 7
├── .env.example                  # Template variabel lingkungan
├── requirements.txt              # Dependensi Python
├── README.md
│
├── data/
│   ├── incoming/                 # Dataset Kaggle mentah (di-gitignore)
│   └── samples/                  # Sampel data untuk --sample
│
├── etl/
│   ├── config.py                 # Pengaturan & koneksi PostgreSQL/MongoDB
│   ├── extract.py                # Pembacaan CSV & JSON Lines (penuh & chunked)
│   ├── transform.py              # Pembersihan tipe & filter kohort Indie
│   ├── load.py                   # Upsert idempoten ke PostgreSQL & MongoDB
│   ├── enrichment.py             # Enrichment media Steam CDN / appdetails (200 game prioritas)
│   ├── live_polling.py           # Pemantau harga live Steam Store API
│   ├── replay.py                 # Simulasi streaming batch lewat replay_buffer
│   ├── scheduler.py              # Penjadwal polling berkala (APScheduler)
│   ├── watcher.py                # Pemantau berkas data/incoming (Watchdog)
│   └── run_etl.py                # CLI orkestrasi seluruh tahap pipeline
│
├── dashboard/
│   ├── app.py                    # Entry point halaman tunggal 4 tab
│   ├── shared.py                 # Cache, query analitik, skor rekomendasi, & komponen UI
│   ├── favicon.ico               # Ikon tab browser
│   └── assets/
│       └── hero-character.png    # Kolase header game Indie Steam
│
├── sql/schema.sql                # Skema 5 tabel, indeks, & MATERIALIZED VIEW game_stats
├── mongo/indexes.js              # Indeks koleksi MongoDB
├── scripts/                      # backup.ps1/.sh, restore.ps1/.sh, export-cloud.ps1, load-cloud.ps1
├── tests/                        # 6 berkas pytest (11 kasus uji otomatis)
└── docs/
    ├── laporan.md                # Laporan pemenuhan komponen & persyaratan proyek
    ├── arsitektur.md             # Arsitektur poliglot & alur data
    ├── keputusan-desain.md       # Keputusan desain teknis & aturan bisnis
    ├── catatan-teknis.md         # Kendala teknis & mitigasi
    ├── pengujian.md              # Laporan verifikasi AC-00..AC-14
    ├── jurnal-pengerjaan.md      # Catatan progres per fase
    ├── eksplorasi-data.md        # Hasil audit data awal
    ├── assets/                   # Banner SVG, divider, & ikon UI dokumentasi
    └── screenshots/              # Bukti tangkapan layar terverifikasi
```

</details>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="pengujian-terintegrasi">
  <img src="docs/assets/icons/shield.svg" width="22" height="22" align="absmiddle" alt="" />
  Pengujian &amp; Penjaminan Kualitas
</h2>

```bash
python -m pytest tests/ -v
```

Seluruh **11 kasus uji** dalam 6 berkas `pytest` berjalan dan lulus (`11 passed in 9.36s`), dilengkapi verifikasi antarmuka Playwright lintas 4 tab pada mode lokal &amp; cermin cloud:

<table>
  <thead>
    <tr>
      <th>Berkas Uji</th>
      <th>Jumlah</th>
      <th>Cakupan Verifikasi</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>tests/test_data_consistency.py</code></td>
      <td>2</td>
      <td>Jumlah <code>games</code> PostgreSQL = kohort Indie MongoDB (<code>27.957</code>); jumlah <em>hidden gem</em> <code>game_stats</code> cocok hitung ulang kriteria (<code>7.337</code>) &amp; seluruh rasio valid <code>0..1</code>.</td>
    </tr>
    <tr>
      <td><code>tests/test_referential_integrity.py</code></td>
      <td>2</td>
      <td>0 rekomendasi yatim (<code>user_id</code>/<code>app_id</code>); 0 selisih <code>app_id</code> antara PostgreSQL <code>games</code> dan kohort MongoDB.</td>
    </tr>
    <tr>
      <td><code>tests/test_hidden_gem_logic.py</code></td>
      <td>2</td>
      <td>5 sampel uji memenuhi kriteria hidden gem di <code>game_stats</code>; 0 <em>false positive</em> &amp; 0 <em>false negative</em> pada batas median ulasan (46) &amp; rasio 0,80.</td>
    </tr>
    <tr>
      <td><code>tests/test_idempotency.py</code></td>
      <td>1</td>
      <td>Tahap <code>metadata</code>, <code>games</code>, dan <code>users</code> dijalankan dua kali pada DB sampel terisolasi menghasilkan jumlah baris identik.</td>
    </tr>
    <tr>
      <td><code>tests/test_recommendation_scoring.py</code></td>
      <td>2</td>
      <td>Skor <em>Monaco</em> (<code>77,6</code> dengan tag cocok / <code>27,6</code> tanpa tag) &amp; penjelasan rekomendasi tanpa klaim palsu; filter mustahil mengembalikan daftar kosong.</td>
    </tr>
    <tr>
      <td><code>tests/test_enrichment_fallback.py</code></td>
      <td>2</td>
      <td>Mock HTTP memverifikasi fallback CDN Steam gagal &rarr; <code>appdetails</code>, serta keduanya gagal &rarr; status <code>missing</code>.</td>
    </tr>
  </tbody>
</table>

<img src="docs/assets/divider-pulse.svg" width="100%" alt="" />

<h2 id="tim-dan-dokumentasi">
  <img src="docs/assets/icons/team.svg" width="22" height="22" align="absmiddle" alt="" />
  Tim Kelompok 5 &amp; Dokumentasi Proyek
</h2>

<table>
  <thead>
    <tr>
      <th>Nama Anggota</th>
      <th>NIM</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Gabriel Glenn Peter Pardede</strong></td>
      <td><code>241712041</code></td>
    </tr>
    <tr>
      <td><strong>Ferlita Kristiani Hulu</strong></td>
      <td><code>241712025</code></td>
    </tr>
    <tr>
      <td><strong>Adriel Gerald Lumbantobing</strong></td>
      <td><code>241712029</code></td>
    </tr>
    <tr>
      <td><strong>Auzan Taris</strong></td>
      <td><code>241712015</code></td>
    </tr>
    <tr>
      <td><strong>Qori Azhari Pura</strong></td>
      <td><code>231712107</code></td>
    </tr>
  </tbody>
</table>

<h3>
  <img src="docs/assets/icons/docs.svg" width="20" height="20" align="absmiddle" alt="" />
  Referensi Dokumen Proyek
</h3>

- [Laporan Pemenuhan Komponen Proyek](docs/laporan.md)
- [Arsitektur Basis Data Poliglot &amp; Aliran Data](docs/arsitektur.md)
- [Keputusan Desain Teknis](docs/keputusan-desain.md)
- [Laporan Verifikasi Pengujian (AC-00 s.d. AC-14)](docs/pengujian.md)
- [Catatan Kendala Teknis &amp; Solusi](docs/catatan-teknis.md)
- [Jurnal Pengerjaan Proyek](docs/jurnal-pengerjaan.md)
- [Eksplorasi Dataset Awal](docs/eksplorasi-data.md)
- **Repositori GitHub:** [https://github.com/GabzyP/ELITIS](https://github.com/GabzyP/ELITIS)
