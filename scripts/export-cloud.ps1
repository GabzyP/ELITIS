# export-cloud.ps1
# Ekspor snapshot ELITIS untuk cermin cloud (Tahap 2 Rencana Cermin Supabase + Atlas).
# Sifat: READ-ONLY terhadap database produksi. Hasil ditulis ke backups\cloud\
# Nama service postgres/mongo dideteksi otomatis dari docker-compose.yml.
#
# Cara pakai: simpan file ini sebagai scripts\export-cloud.ps1 di folder proyek,
# lalu jalankan dari folder proyek:
#   powershell -ExecutionPolicy Bypass -File .\scripts\export-cloud.ps1

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

Write-Host '== Menyalakan kontainer (aman, tidak mengubah data) =='
docker compose up -d
if ($LASTEXITCODE -ne 0) { Write-Host 'docker compose gagal. Pastikan Docker Desktop sudah menyala.'; exit 1 }

# --- Deteksi nama service dari docker-compose.yml ---
$services  = docker compose config --services
$pgSvc     = $services | Where-Object { $_ -match 'postgres' } | Select-Object -First 1
$mongoSvc  = $services | Where-Object { $_ -match 'mongo' }    | Select-Object -First 1
if (-not $pgSvc -or -not $mongoSvc) {
    Write-Host "Service postgres/mongo tidak ditemukan. Services yang ada: $services"
    exit 1
}
Write-Host "Service terdeteksi: postgres = '$pgSvc', mongo = '$mongoSvc'"

$outDir = Join-Path (Get-Location) 'backups\cloud'
New-Item -ItemType Directory -Force $outDir | Out-Null

function Sql-Scalar([string]$sql) {
    $r = docker compose exec -T $pgSvc psql -U elitis -d elitis -t -A -c $sql
    if ($LASTEXITCODE -ne 0) { throw "Query gagal: $sql" }
    return "$r".Trim()
}

function Sql-CopyOut([string]$copySql, [string]$tmpPath, [string]$destFile) {
    docker compose exec -T $pgSvc psql -U elitis -d elitis -c $copySql
    if ($LASTEXITCODE -ne 0) { throw "Ekspor gagal: $copySql" }
    docker compose cp "${pgSvc}:$tmpPath" $destFile
    if ($LASTEXITCODE -ne 0) { throw "Penyalinan keluar gagal: $tmpPath" }
    Write-Host "  OK -> $destFile"
}

# --- Tahap 0: verifikasi hitungan lokal ---
Write-Host ''
Write-Host '== Tahap 0: verifikasi hitungan lokal =='
$cek = Sql-Scalar "SELECT (SELECT COUNT(*) FROM games) || '|' || (SELECT COUNT(*) FROM users) || '|' || (SELECT COUNT(*) FROM recommendations) || '|' || (SELECT COUNT(*) FROM game_stats WHERE is_hidden_gem);"
Write-Host "Hasil hitungan: $cek"
if ($cek -ne '27957|14306063|10129675|7337') {
    Write-Host 'TIDAK COCOK dengan angka produksi (27957|14306063|10129675|7337).'
    Write-Host 'Ekspor DIBATALKAN. Laporkan hasil hitungan di atas.'
    exit 1
}
Write-Host 'Cocok dengan angka produksi. Lanjut ekspor.'

# --- Ekspor PostgreSQL ---
Write-Host ''
Write-Host '== Ekspor PostgreSQL =='
Sql-CopyOut "\copy games TO '/tmp/games.csv' CSV HEADER" '/tmp/games.csv' (Join-Path $outDir 'games.csv')
Sql-CopyOut "\copy live_updates TO '/tmp/live_updates.csv' CSV HEADER" '/tmp/live_updates.csv' (Join-Path $outDir 'live_updates.csv')
Sql-CopyOut "\copy (SELECT * FROM game_stats) TO '/tmp/game_stats.csv' CSV HEADER" '/tmp/game_stats.csv' (Join-Path $outDir 'game_stats.csv')
Sql-CopyOut "\copy (SELECT * FROM recommendations WHERE review_id % 40 = 0) TO '/tmp/recommendations_sampel.csv' CSV HEADER" '/tmp/recommendations_sampel.csv' (Join-Path $outDir 'recommendations_sampel.csv')
Sql-CopyOut "\copy (SELECT * FROM users WHERE user_id IN (SELECT DISTINCT user_id FROM recommendations WHERE review_id % 40 = 0)) TO '/tmp/users_subset.csv' CSV HEADER" '/tmp/users_subset.csv' (Join-Path $outDir 'users_subset.csv')

$sampel      = Sql-Scalar "SELECT COUNT(*) FROM recommendations WHERE review_id % 40 = 0;"
$usersSubset = Sql-Scalar "SELECT COUNT(*) FROM users WHERE user_id IN (SELECT DISTINCT user_id FROM recommendations WHERE review_id % 40 = 0);"
Write-Host "Sampel recommendations: $sampel baris"
Write-Host "Subset users terkait  : $usersSubset baris"

# --- Ekspor MongoDB ---
Write-Host ''
Write-Host '== Ekspor MongoDB =='
$dumpDest = Join-Path $outDir 'dump-elitis'
if (Test-Path $dumpDest) { Remove-Item $dumpDest -Recurse -Force }
docker compose exec -T $mongoSvc mongodump --db elitis --out /tmp/dump-elitis
if ($LASTEXITCODE -ne 0) { Write-Host 'mongodump gagal.'; exit 1 }
docker compose cp "${mongoSvc}:/tmp/dump-elitis" $outDir
if ($LASTEXITCODE -ne 0) { Write-Host 'Penyalinan dump MongoDB gagal.'; exit 1 }
Write-Host "  OK -> $dumpDest"

# --- Catatan ekspor untuk verifikasi Tahap 5 ---
$catatan = @"
Snapshot cermin cloud ELITIS
Tanggal ekspor        : $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
Hitungan lokal (utuh) : games 27957 | users 14306063 | recommendations 10129675 | hidden_gems 7337
Sampel recommendations: $sampel baris (review_id % 40 = 0)
Subset users          : $usersSubset baris
File penuh            : games.csv, live_updates.csv, game_stats.csv (salinan agregat), dump-elitis (MongoDB)
File sampel/subset    : recommendations_sampel.csv, users_subset.csv
"@
Set-Content -Path (Join-Path $outDir 'CATATAN-EKSPOR.txt') -Value $catatan -Encoding UTF8

Write-Host ''
Write-Host '== SELESAI =='
Get-ChildItem $outDir | Select-Object Name, Length
Write-Host ''
Write-Host 'Angka sampel dan subset tersimpan di backups\cloud\CATATAN-EKSPOR.txt untuk dicocokkan di Tahap 5.'
