@echo off
REM Double-click to stop HoverIQ and its Cloudflare tunnel
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-console.ps1"
