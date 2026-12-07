# load-cloud.ps1
# Muat snapshot ELITIS ke cermin cloud (Tahap 3 + Tahap 4 Rencana Cermin Supabase + Atlas).
# Pasangan dari export-cloud.ps1: file yang dimuat adalah hasil ekspor di backups\cloud\.
#
# PENTING — baca dulu, ini yang membuat skrip ini aman:
#  1. Skrip ini TIDAK PERNAH menyentuh database lokal. Semua perintah psql memakai
#     URL Supabase dari .env.cloud, dan ada pengaman yang menolak URL localhost/5434.
#  2. JANGAN jalankan sql/schema.sql apa adanya di Supabase. File itu di main sudah
#     benar (game_stats = MATERIALIZED VIEW, terverifikasi 2026-12-07), TAPI kalau
#     MV itu dibuat di Supabase dia akan menghitung agregat dari recommendations
#     SAMPEL — angka hidden gem jadi salah. Karena itu skrip ini membuat game_stats
#     sebagai TABLE biasa dan menyalin 27.957 baris agregat dari lokal apa adanya.
#     Tidak ada refresh apa pun di cloud.
#  3. Urutan muat mengikuti foreign key: users -> games -> recommendations ->
#     live_updates -> game_stats. Tabel dikosongkan dulu (TRUNCATE) supaya skrip
#     bisa dijalankan ulang tanpa duplikat primary key.
#
# Yang harus disiapkan dulu (sekali saja):
#  - File .env.cloud di folder proyek (JANGAN di-commit, pastikan masuk .gitignore),
#    isinya dua baris ini, tanpa tanda kutip:
#        SUPABASE_DB_URL=postgresql://postgres:<password-supabase>@db.<ref>.supabase.co:5432/postgres
#        MONGO_CLOUD_URI=mongodb+srv://kaizerkml_db_user:<password-atlas>@<cluster>.mongodb.net/?retryWrites=true&w=majority
#    SUPABASE_DB_URL diambil dari Supabase Dashboard > Settings > Database >
#    Connection string (mode URI, port 5432, bukan pooler 6543 — \copy butuh
#    koneksi langsung). MONGO_CLOUD_URI adalah connection string Atlas yang
#    sudah kamu salin ke .env.cloud tadi. Password TIDAK PERNAH ditampilkan
#    skrip ini; yang dicetak hanya nama host-nya saja.
#  - Hasil export-cloud.ps1 sudah ada di backups\cloud\ (5 CSV + dump-elitis).
#
# Cara pakai: simpan file ini sebagai scripts\load-cloud.ps1 di folder proyek,
# lalu jalankan dari folder proyek:
#   powershell -ExecutionPolicy Bypass -File .\scripts\load-cloud.ps1

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

# --- Baca .env.cloud (tanpa pernah menampilkan isinya) ---
$envCloud = Join-Path (Get-Location) '.env.cloud'
if (-not (Test-Path $envCloud)) {
    Write-Host 'File .env.cloud tidak ditemukan di folder proyek.'
    Write-Host 'Buat dulu berisi SUPABASE_DB_URL dan MONGO_CLOUD_URI (lihat komentar di atas skrip).'
    exit 1
}
$cfg = @{}
Get-Content $envCloud | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith('#') -and $line -match '^([^=]+)=(.*)$') {
        $cfg[$Matches[1].Trim()] = $Matches[2].Trim()
    }
}
$pgUrl = $cfg['SUPABASE_DB_URL']
$mongoUri = $cfg['MONGO_CLOUD_URI']
if (-not $mongoUri) { $mongoUri = $cfg['ATLAS_URI'] }
if (-not $mongoUri) { $mongoUri = $cfg['MONGODB_CLOUD_URI'] }
if (-not $pgUrl -or -not $mongoUri) {
    Write-Host 'Di .env.cloud harus ada SUPABASE_DB_URL dan MONGO_CLOUD_URI.'
    exit 1
}
# Pengaman: tolak URL yang mengarah ke database lokal.
if ($pgUrl -match 'localhost|127\.0\.0\.1|:5434') {
    Write-Host 'DITOLAK: SUPABASE_DB_URL mengarah ke localhost/5434 — itu database lokal, bukan Supabase.'
    Write-Host 'Periksa lagi connection string dari Supabase Dashboard (host db.<ref>.supabase.co, port 5432).'
    exit 1
}
if ($pgUrl -match '@([^:/]+)') { Write-Host "Target PostgreSQL : $($Matches[1])" }
if ($mongoUri -match '@([^/]+)') { Write-Host "Target MongoDB    : $($Matches[1])" }
Write-Host 'Target di atas harus host Supabase dan Atlas — kalau bukan, tekan Ctrl+C sekarang.'
Start-Sleep -Seconds 3

# --- Deteksi nama service dari docker-compose.yml (psql/mongo dari kontainer) ---
$services = docker compose config --services
$pgSvc = $services | Where-Object { $_ -match 'postgres' } | Select-Object -First 1
$mongoSvc = $services | Where-Object { $_ -match 'mongo' } | Select-Object -First 1
if (-not $pgSvc -or -not $mongoSvc) {
    Write-Host "Service postgres/mongo tidak ditemukan. Services yang ada: $services"
    exit 1
}
Write-Host "Service terdeteksi: postgres = '$pgSvc', mongo = '$mongoSvc'"

function Invoke-CloudSql([string]$sql, [string]$label) {
    # psql berjalan dari dalam kontainer postgres, tapi menyambung ke Supabase.
    $out = docker compose exec -T $pgSvc psql "$pgUrl" -v ON_ERROR_STOP=1 -t -A -c $sql 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Gagal ($label): $out" }
    return "$out".Trim()
}

function Copy-IntoContainer([string]$localFile, [string]$containerPath) {
    docker compose cp $localFile "${pgSvc}:$containerPath"
    if ($LASTEXITCODE -ne 0) { throw "Gagal menyalin $localFile ke kontainer." }
}

function Count-CsvRows([string]$file) {
    $n = 0
    $reader = [System.IO.File]::OpenText($file)
    try { while ($null -ne $reader.ReadLine()) { $n++ } } finally { $reader.Close() }
    return ($n - 1)  # kurangi baris header
}

# --- Tahap 3a: periksa file ekspor + hitung barisnya ---
Write-Host ''
Write-Host '== Periksa file ekspor (backups\cloud) =='
$cloudDir = Join-Path (Get-Location) 'backups\cloud'
$files = @{
    games = (Join-Path $cloudDir 'games.csv')
    game_stats = (Join-Path $cloudDir 'game_stats.csv')
    live_updates = (Join-Path $cloudDir 'live_updates.csv')
    recommendations = (Join-Path $cloudDir 'recommendations_sampel.csv')
    users = (Join-Path $cloudDir 'users_subset.csv')
}
foreach ($k in $files.Keys) {
    if (-not (Test-Path $files[$k])) { Write-Host "HILANG: $($files[$k]) — jalankan export-cloud.ps1 dulu."; exit 1 }
}
$dumpDir = Join-Path $cloudDir 'dump-elitis'
if (-not (Test-Path (Join-Path $dumpDir 'elitis\game_metadata.bson'))) {
    Write-Host 'HILANG: backups\cloud\dump-elitis\elitis\*.bson — jalankan export-cloud.ps1 dulu.'
    exit 1
}
$expected = @{ games = 27957; game_stats = 27957; live_updates = 32; recommendations = 252733; users = 225992 }
$counts = @{}
foreach ($k in $files.Keys) {
    $counts[$k] = Count-CsvRows $files[$k]
    $tanda = if ($counts[$k] -eq $expected[$k]) { 'OK ' } else { 'BEDA' }
    Write-Host "  $tanda $k : $($counts[$k]) baris (harapan $($expected[$k]))"
}
if (($counts['games'] -ne 27957) -or ($counts['game_stats'] -ne 27957) -or ($counts['live_updates'] -ne 32)) {
    Write-Host 'File penuh tidak cocok dengan angka produksi — jangan lanjut. Periksa lagi hasil ekspornya.'
    exit 1
}
Write-Host 'File ekspor lengkap. (Sampel/subset boleh beda sedikit kalau kamu ekspor ulang nanti — angka akhirnya dicocokkan lagi di verifikasi.)'

# --- Tahap 3b: buat skema di Supabase ---
# game_stats sengaja dibuat TABLE, bukan MATERIALIZED VIEW (lihat komentar atas).
Write-Host ''
Write-Host '== Buat skema di Supabase =='
$ddl = @'
CREATE TABLE IF NOT EXISTS users (
    user_id        BIGINT PRIMARY KEY,
    total_products INTEGER NOT NULL DEFAULT 0,
    total_reviews  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS games (
    app_id          BIGINT PRIMARY KEY,
    title           TEXT NOT NULL,
    release_date    DATE,
    win             BOOLEAN NOT NULL DEFAULT FALSE,
    mac             BOOLEAN NOT NULL DEFAULT FALSE,
    linux           BOOLEAN NOT NULL DEFAULT FALSE,
    rating_category TEXT,
    positive_ratio  NUMERIC(5,4),
    total_reviews   INTEGER NOT NULL DEFAULT 0,
    price_usd       NUMERIC(10,2) NOT NULL DEFAULT 0,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS recommendations (
    review_id      BIGINT PRIMARY KEY,
    user_id        BIGINT NOT NULL REFERENCES users(user_id),
    app_id         BIGINT NOT NULL REFERENCES games(app_id),
    is_recommended BOOLEAN NOT NULL,
    hours_played   NUMERIC(10,2),
    review_date    DATE,
    helpful        INTEGER,
    funny          INTEGER
);
CREATE TABLE IF NOT EXISTS live_updates (
    id                     BIGSERIAL PRIMARY KEY,
    app_id                 BIGINT NOT NULL REFERENCES games(app_id),
    polled_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    price_usd              NUMERIC(10,2),
    steam_recommendations  INTEGER
);
CREATE TABLE IF NOT EXISTS game_stats (
    app_id                 BIGINT PRIMARY KEY,
    title                  TEXT NOT NULL,
    release_date           DATE,
    win                    BOOLEAN NOT NULL DEFAULT FALSE,
    mac                    BOOLEAN NOT NULL DEFAULT FALSE,
    linux                  BOOLEAN NOT NULL DEFAULT FALSE,
    rating_category        TEXT,
    positive_ratio         NUMERIC(5,4),
    total_reviews          INTEGER NOT NULL DEFAULT 0,
    price_usd              NUMERIC(10,2) NOT NULL DEFAULT 0,
    total_recommendations  BIGINT,
    recommended_share      NUMERIC,
    avg_hours_played       NUMERIC,
    is_hidden_gem          BOOLEAN
);
CREATE INDEX IF NOT EXISTS idx_rec_app  ON recommendations(app_id);
CREATE INDEX IF NOT EXISTS idx_rec_date ON recommendations(review_date);
CREATE INDEX IF NOT EXISTS idx_live_app_time ON live_updates(app_id, polled_at DESC);
CREATE INDEX IF NOT EXISTS idx_game_stats_hidden_gem ON game_stats(is_hidden_gem, positive_ratio DESC, total_reviews DESC);
'@
Invoke-CloudSql $ddl 'buat skema'
Write-Host '  OK — skema dibuat (game_stats sebagai TABLE).'

# --- Tahap 3c: salin CSV ke kontainer, lalu \copy ke Supabase (urutan FK) ---
Write-Host ''
Write-Host '== Muat CSV ke Supabase (urutan foreign key) =='
Write-Host '  Mengosongkan dulu tabel cermin (TRUNCATE — hanya di Supabase, lokal tidak disentuh)...'
Invoke-CloudSql 'TRUNCATE games, users, recommendations, live_updates, game_stats RESTART IDENTITY CASCADE;' 'kosongkan tabel cermin'

Copy-IntoContainer $files['users'] '/tmp/cloud_users.csv'
Copy-IntoContainer $files['games'] '/tmp/cloud_games.csv'
Copy-IntoContainer $files['recommendations'] '/tmp/cloud_recommendations.csv'
Copy-IntoContainer $files['live_updates'] '/tmp/cloud_live_updates.csv'
Copy-IntoContainer $files['game_stats'] '/tmp/cloud_game_stats.csv'

function Copy-Load([string]$table, [string]$cols, [string]$tmpPath) {
    Write-Host "  Memuat $table ..."
    Invoke-CloudSql "\copy $table ($cols) FROM '$tmpPath' CSV HEADER" "muat $table"
    Write-Host "  OK -> $table"
}
Copy-Load 'users' 'user_id, total_products, total_reviews' '/tmp/cloud_users.csv'
Copy-Load 'games' 'app_id, title, release_date, win, mac, linux, rating_category, positive_ratio, total_reviews, price_usd, updated_at' '/tmp/cloud_games.csv'
Copy-Load 'recommendations' 'review_id, user_id, app_id, is_recommended, hours_played, review_date, helpful, funny' '/tmp/cloud_recommendations.csv'
Copy-Load 'live_updates' 'id, app_id, polled_at, price_usd, steam_recommendations' '/tmp/cloud_live_updates.csv'
Copy-Load 'game_stats' 'app_id, title, release_date, win, mac, linux, rating_category, positive_ratio, total_reviews, price_usd, total_recommendations, recommended_share, avg_hours_played, is_hidden_gem' '/tmp/cloud_game_stats.csv'
Invoke-CloudSql "SELECT setval('live_updates_id_seq', (SELECT MAX(id) FROM live_updates));" 'perbaiki sequence live_updates'

# --- Tahap 3d: verifikasi hitungan + ukuran di Supabase ---
Write-Host ''
Write-Host '== Verifikasi cermin Supabase =='
$cek = Invoke-CloudSql "SELECT (SELECT COUNT(*) FROM games) || '|' || (SELECT COUNT(*) FROM users) || '|' || (SELECT COUNT(*) FROM recommendations) || '|' || (SELECT COUNT(*) FROM game_stats) || '|' || (SELECT COUNT(*) FROM game_stats WHERE is_hidden_gem) || '|' || (SELECT COUNT(*) FROM live_updates);" 'hitung cermin'
$harapan = "$($counts['games'])|$($counts['users'])|$($counts['recommendations'])|$($counts['game_stats'])|7337|$($counts['live_updates'])"
Write-Host "  Hasil cermin : $cek"
Write-Host "  Harapan     : $harapan"
if ($cek -ne $harapan) {
    Write-Host 'HITUNGAN TIDAK COCOK. Jangan lanjut ke dashboard cloud dulu — laporkan dua baris di atas.'
    exit 1
}
$ukuran = Invoke-CloudSql "SELECT pg_size_pretty(pg_database_size(current_database()));" 'ukur database'
Write-Host "  Ukuran database Supabase: $ukuran (target < 400 MB)"
Write-Host '  OK — PostgreSQL cermin cocok dengan catatan ekspor.'

# --- Tahap 4: muat MongoDB ke Atlas ---
Write-Host ''
Write-Host '== Muat MongoDB ke Atlas =='
$dumpLocal = Join-Path $cloudDir 'dump-elitis'
docker compose cp $dumpLocal "${mongoSvc}:/tmp/dump-cloud"
if ($LASTEXITCODE -ne 0) { Write-Host 'Gagal menyalin dump MongoDB ke kontainer.'; exit 1 }
docker compose exec -T $mongoSvc mongorestore --uri "$mongoUri" --drop /tmp/dump-cloud
if ($LASTEXITCODE -ne 0) { Write-Host 'mongorestore gagal. Periksa MONGO_CLOUD_URI dan Network Access Atlas (IP kamu harus diizinkan).'; exit 1 }
Write-Host '  OK — mongorestore selesai.'

# Verifikasi MongoDB (best-effort: kalau mongosh tidak ada di kontainer, lewati saja)
Write-Host ''
Write-Host '== Verifikasi cermin Atlas =='
$mongoCheck = @'
print("game_metadata=" + db.getSiblingDB("elitis").game_metadata.countDocuments()
  + " raw_metadata=" + db.getSiblingDB("elitis").raw_metadata.countDocuments()
  + " game_media=" + db.getSiblingDB("elitis").game_media.countDocuments()
  + " etl_logs=" + db.getSiblingDB("elitis").etl_logs.countDocuments());
'@
$mongoOut = docker compose exec -T $mongoSvc mongosh "$mongoUri" --quiet --eval $mongoCheck 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "  $mongoOut"
    Write-Host '  Harapan: game_metadata=50872 raw_metadata=50872 game_media=200 (etl_logs = jumlah terakhir di lokal).'
} else {
    Write-Host '  mongosh tidak tersedia di kontainer — lewati verifikasi MongoDB.'
    Write-Host '  Cek manual di Atlas Data Explorer: elitis.game_metadata harus 50.872 dokumen.'
}

# --- Catatan muat untuk Tahap 5 ---
$catatan = @"
Snapshot cermin cloud ELITIS — hasil muat
Tanggal muat          : $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
Supabase (harus cocok): $cek
Ukuran Supabase       : $ukuran
Sampel recommendations: $($counts['recommendations']) baris (review_id % 40 = 0)
Subset users          : $($counts['users']) baris
MongoDB               : $mongoOut
Catatan               : game_stats dimuat sebagai TABEL salinan (bukan view/MV) — jangan pernah di-refresh di cloud.
"@
Set-Content -Path (Join-Path $cloudDir 'CATATAN-MUAT-CLOUD.txt') -Value $catatan -Encoding UTF8

Write-Host ''
Write-Host '== SELESAI — Tahap 3 + Tahap 4 =='
Write-Host 'Lokal tidak berubah sama sekali. Lanjutan: Tahap 6 — branch cloud-demo + label snapshot/sampel di dashboard.'
Write-Host 'Catatan muat tersimpan di backups\cloud\CATATAN-MUAT-CLOUD.txt.'
