# Membangun dan menjalankan dashboard Streamlit. Build pertama memasang paket, perlu beberapa menit.
docker compose up -d --build dashboard
if ($LASTEXITCODE -ne 0) { Write-Host "DASHBOARD_GAGAL"; exit 1 }
Write-Host "Menunggu dashboard siap..."
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep -Seconds 3
  try {
    $r = Invoke-WebRequest -Uri "http://localhost:8501/_stcore/health" -UseBasicParsing -TimeoutSec 5
    if ($r.StatusCode -eq 200) { Write-Host "DASHBOARD_OK http://localhost:8501"; exit 0 }
  } catch { }
}
Write-Host "Dashboard belum menjawab. Lihat lognya dengan: docker compose logs --tail=50 dashboard"
exit 1
