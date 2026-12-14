# Stops the HoverIQ web server and Cloudflare tunnel started by start-console.ps1
Set-Location -Path $PSScriptRoot
$PidFile = Join-Path $PSScriptRoot ".hoveriq-pids"
if (Test-Path $PidFile) {
  Get-Content $PidFile | ForEach-Object {
    $p = Get-Process -Id ([int]$_) -ErrorAction SilentlyContinue
    if ($p) { Stop-Process -Id $p.Id -Force; Write-Host "Stopped $($p.ProcessName) (PID $($p.Id))" }
  }
  Remove-Item $PidFile -Force
  Write-Host "HoverIQ and the tunnel are stopped. https://console.hoveriq.co.in will show a Cloudflare error until you start again." -ForegroundColor Green
} else { Write-Host "Nothing to stop (no .hoveriq-pids file)." }
Read-Host "Press Enter to close"
