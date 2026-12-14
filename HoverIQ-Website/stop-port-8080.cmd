@echo off
REM Stops whatever is listening on port 8080, plus the HoverIQ Cloudflare tunnel
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue; if ($c) { $c | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { $p = Get-Process -Id $_; Stop-Process -Id $_ -Force; Write-Host (\"Stopped \" + $p.ProcessName + \" (PID \" + $_ + \") on port 8080\") } } else { Write-Host \"Nothing is listening on port 8080.\" }; Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force; Remove-Item \"%~dp0.hoveriq-pids\" -ErrorAction SilentlyContinue"
pause
