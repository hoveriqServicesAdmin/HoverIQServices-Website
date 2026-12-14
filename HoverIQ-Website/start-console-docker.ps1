<#
  Start HoverIQ on this computer (Docker Desktop) and publish it at https://console.hoveriq.co.in
  through a Cloudflare named tunnel.

  Docker Desktop variant. For the no-Docker setup use start-console.ps1 / start-console.cmd.
  Run:  powershell -ExecutionPolicy Bypass -File .\start-console-docker.ps1

  Requirements: Docker Desktop running; the hoveriq.co.in zone is on your Cloudflare account.
  Safe to re-run: it reuses the existing .env, tunnel and DNS route.
#>
$ErrorActionPreference = "Stop"
$Hostname   = "console.hoveriq.co.in"
$TunnelName = "hoveriq-console"
$LocalUrl   = "http://localhost:8080"
Set-Location -Path $PSScriptRoot
$log = Join-Path $PSScriptRoot "start-console.log"
Start-Transcript -Path $log -Force | Out-Null

function Step($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }
function New-Secret([int]$n = 32) {
  $chars = (48..57) + (65..90) + (97..122)
  -join (1..$n | ForEach-Object { [char]($chars | Get-Random) })
}

# ---------------------------------------------------------------- 1. Docker
Step "1/6 Checking Docker Desktop"
try { docker info --format '{{.ServerVersion}}' | Out-Null }
catch {
  Write-Host "Docker Desktop is not running. Start it, wait until it says 'Engine running', then re-run this script." -ForegroundColor Red
  Stop-Transcript | Out-Null; Read-Host "Press Enter to close"; exit 1
}
Write-Host "Docker is running."

# ---------------------------------------------------------------- 2. Protected files + .env
Step "2/6 Preparing configuration"
if (Test-Path "_move_into_place\Makefile.txt") {
  New-Item -ItemType Directory -Force ".github\workflows" | Out-Null
  Move-Item -Force "_move_into_place\github-workflows\*.yml" ".github\workflows\"
  Move-Item -Force "_move_into_place\Makefile.txt" "Makefile"
  Remove-Item -Recurse -Force "_move_into_place"
  Write-Host "Moved CI workflows and Makefile into place."
}
if (-not (Test-Path ".env")) {
  $adminPwd = New-Secret 16
  (Get-Content ".env.example") `
    -replace '^APP_ENV=.*', 'APP_ENV=local' `
    -replace '^SECRET_KEY=.*', ("SECRET_KEY=" + (New-Secret 64)) `
    -replace '^SITE_URL=.*', "SITE_URL=https://$Hostname" `
    -replace '^POSTGRES_PASSWORD=.*', ("POSTGRES_PASSWORD=" + (New-Secret 24)) `
    -replace '^ADMIN_PASSWORD=.*', "ADMIN_PASSWORD=$adminPwd" `
    -replace '^SESSION_COOKIE_SECURE=.*', 'SESSION_COOKIE_SECURE=true' `
    -replace '^SMTP_HOST=.*', 'SMTP_HOST=' |
    Set-Content -Encoding ascii ".env"
  "admin url: https://$Hostname/admin`r`nadmin email: admin@hoveriq.co.in`r`nadmin password: $adminPwd" |
    Set-Content -Encoding ascii "ADMIN-CREDENTIALS.txt"
  Write-Host "Created .env with generated secrets. Admin login saved to ADMIN-CREDENTIALS.txt" -ForegroundColor Green
} else {
  Write-Host ".env already exists; keeping it."
}

# ---------------------------------------------------------------- 3. Start the stack
Step "3/6 Building and starting HoverIQ (first build takes a few minutes)"
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose failed - see messages above" }
Write-Host "Waiting for the site to answer on $LocalUrl ..."
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
  try { if ((Invoke-WebRequest -UseBasicParsing "$LocalUrl/healthz" -TimeoutSec 5).StatusCode -eq 200) { $ok = $true; break } } catch {}
  Start-Sleep -Seconds 5
}
if (-not $ok) { docker compose ps; docker compose logs --tail 80 web; throw "Site did not become healthy" }
Write-Host "HoverIQ is running locally at $LocalUrl" -ForegroundColor Green

# ---------------------------------------------------------------- 4. cloudflared
Step "4/6 Installing cloudflared (if needed)"
$cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $cf) {
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements --silent
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
  $cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
  if (-not $cf) {
    foreach ($p in @("$env:ProgramFiles\cloudflared\cloudflared.exe", "${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe")) { if (Test-Path $p) { $cf = $p } }
  }
  if (-not $cf) { throw "cloudflared could not be installed. Install it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ and re-run." }
}
Write-Host "cloudflared: $cf"

# ---------------------------------------------------------------- 5. Named tunnel + DNS
Step "5/6 Creating the named tunnel and DNS route"
$cfDir = Join-Path $env:USERPROFILE ".cloudflared"
if (-not (Test-Path (Join-Path $cfDir "cert.pem"))) {
  Write-Host "A browser window will open. Sign in to Cloudflare and AUTHORISE the zone hoveriq.co.in, then come back here." -ForegroundColor Yellow
  & $cf tunnel login
}
$existing = & $cf tunnel list --output json | ConvertFrom-Json | Where-Object { $_.name -eq $TunnelName -and -not $_.deleted_at }
if ($existing) { $tunnelId = $existing.id; Write-Host "Reusing tunnel $TunnelName ($tunnelId)" }
else {
  & $cf tunnel create $TunnelName
  $tunnelId = (& $cf tunnel list --output json | ConvertFrom-Json | Where-Object { $_.name -eq $TunnelName }).id
  Write-Host "Created tunnel $TunnelName ($tunnelId)"
}
& $cf tunnel route dns --overwrite-dns $TunnelName $Hostname
$credFile = Join-Path $cfDir "$tunnelId.json"
$config = @"
tunnel: $tunnelId
credentials-file: $credFile
ingress:
  - hostname: $Hostname
    service: $LocalUrl
    originRequest:
      noTLSVerify: true
      connectTimeout: 30s
  - service: http_status:404
"@
$configPath = Join-Path $PSScriptRoot "cloudflared-config.yml"
Set-Content -Encoding ascii -Path $configPath -Value $config
Write-Host "Tunnel config written to $configPath"

# ---------------------------------------------------------------- 6. Run tunnel
Step "6/6 Starting the tunnel"
Get-Process cloudflared -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $cf } | Stop-Process -Force -ErrorAction SilentlyContinue
$tunnelLog = Join-Path $PSScriptRoot "cloudflared.log"
Start-Process -FilePath $cf -ArgumentList @("tunnel", "--config", "`"$configPath`"", "--logfile", "`"$tunnelLog`"", "run", $TunnelName) -WindowStyle Minimized
Write-Host "Waiting for https://$Hostname ..."
$public = $false
for ($i = 0; $i -lt 24; $i++) {
  Start-Sleep -Seconds 5
  try { if ((Invoke-WebRequest -UseBasicParsing "https://$Hostname/healthz" -TimeoutSec 10).StatusCode -eq 200) { $public = $true; break } } catch {}
}
if ($public) { Write-Host "`nLIVE: https://$Hostname   (admin: https://$Hostname/admin, see ADMIN-CREDENTIALS.txt)" -ForegroundColor Green }
else { Write-Host "`nTunnel started but https://$Hostname is not answering yet (DNS can take a minute). Check cloudflared.log." -ForegroundColor Yellow }
Write-Host "Local email inbox (Mailpit): http://localhost:8025"
Write-Host "To stop: docker compose down, and close the minimized cloudflared window."
Stop-Transcript | Out-Null
Read-Host "Press Enter to close"
