<#
  Start HoverIQ on this computer WITHOUT Docker (Python + SQLite + Waitress) and publish it at
  https://console.hoveriq.co.in through a Cloudflare named tunnel.

  Run:  double-click start-console.cmd
        or:  powershell -ExecutionPolicy Bypass -File .\start-console.ps1
  Stop: double-click stop-console.cmd

  Requirements: Windows 10/11 with winget; the hoveriq.co.in zone is on your Cloudflare account.
  Safe to re-run: it reuses the virtualenv, .env, database, tunnel and DNS route.
#>
$ErrorActionPreference = "Stop"
$Hostname   = "console.hoveriq.co.in"
$TunnelName = "hoveriq-console"
$Port       = 8080
$LocalUrl   = "http://127.0.0.1:$Port"
Set-Location -Path $PSScriptRoot
$PidFile = Join-Path $PSScriptRoot ".hoveriq-pids"
Start-Transcript -Path (Join-Path $PSScriptRoot "start-console.log") -Force | Out-Null

function Step($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }
function New-Secret([int]$n = 32) {
  $chars = (48..57) + (65..90) + (97..122)
  -join (1..$n | ForEach-Object { [char]($chars | Get-Random) })
}
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function Fail($msg) {
  Write-Host "`nERROR: $msg" -ForegroundColor Red
  Stop-Transcript | Out-Null; Read-Host "Press Enter to close"; exit 1
}

try {
# ---------------------------------------------------------------- 1. Python
Step "1/7 Finding Python 3.10 - 3.13"
function Find-Python {
  foreach ($v in "3.12", "3.13", "3.11", "3.10") {
    try { $exe = (& py "-$v" -c "import sys; print(sys.executable)" 2>$null); if ($LASTEXITCODE -eq 0 -and $exe) { return $exe.Trim() } } catch {}
  }
  foreach ($p in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe",
                   "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe")) {
    if (Test-Path $p) { return $p }
  }
  try {
    $exe = (& python -c "import sys; print(sys.executable if (3,10) <= sys.version_info[:2] <= (3,13) else '')" 2>$null)
    if ($LASTEXITCODE -eq 0 -and $exe -and $exe.Trim() -and ($exe -notmatch "WindowsApps")) { return $exe.Trim() }
  } catch {}
  return $null
}
$py = Find-Python
if (-not $py) {
  Write-Host "Python 3.12 not found - installing it with winget..."
  winget install --id Python.Python.3.12 -e --scope user --accept-source-agreements --accept-package-agreements --silent
  Refresh-Path
  $py = Find-Python
  if (-not $py) { Fail "Python could not be installed automatically. Install Python 3.12 from https://www.python.org/downloads/ and re-run." }
}
Write-Host "Python: $py"

# ---------------------------------------------------------------- 2. Virtualenv + packages
Step "2/7 Creating virtual environment and installing packages (first run takes a few minutes)"
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { & $py -m venv .venv; if ($LASTEXITCODE -ne 0) { Fail "Could not create .venv" } }
$req = Join-Path $env:TEMP "hoveriq-requirements.txt"
# psycopg (PostgreSQL driver) and gunicorn are not needed for the SQLite / Windows setup.
Get-Content "requirements.txt" | Where-Object { $_ -notmatch '^(psycopg|gunicorn)' } | Set-Content -Encoding ascii $req
& $venvPy -m pip install --disable-pip-version-check -q --upgrade pip
& $venvPy -m pip install --disable-pip-version-check -q -r $req
if ($LASTEXITCODE -ne 0) { Fail "pip install failed - see messages above" }
Write-Host "Packages installed." -ForegroundColor Green

# ---------------------------------------------------------------- 3. .env
Step "3/7 Preparing configuration"
if (Test-Path "_move_into_place\Makefile.txt") {
  New-Item -ItemType Directory -Force ".github\workflows" | Out-Null
  Move-Item -Force "_move_into_place\github-workflows\*.yml" ".github\workflows\"
  Move-Item -Force "_move_into_place\Makefile.txt" "Makefile"
  Remove-Item -Recurse -Force "_move_into_place"
}
if (-not (Test-Path ".env")) {
  $adminPwd = New-Secret 16
  $lines = (Get-Content ".env.example") `
    -replace '^APP_ENV=.*', 'APP_ENV=local' `
    -replace '^SECRET_KEY=.*', ("SECRET_KEY=" + (New-Secret 64)) `
    -replace '^SITE_URL=.*', "SITE_URL=https://$Hostname" `
    -replace '^ADMIN_PASSWORD=.*', "ADMIN_PASSWORD=$adminPwd" `
    -replace '^SESSION_COOKIE_SECURE=.*', 'SESSION_COOKIE_SECURE=true' `
    -replace '^SMTP_HOST=.*', 'SMTP_HOST=' |
    Where-Object { $_ -notmatch '^POSTGRES_' }
  $lines += @("", "# Local Windows run (no Docker): SQLite database in instance\hoveriq.db",
              "JOB_MODE=thread", "TRUST_PROXY_HOPS=1")
  $lines | Set-Content -Encoding ascii ".env"
  "url:      https://$Hostname/admin`r`nemail:    admin@hoveriq.co.in`r`npassword: $adminPwd" |
    Set-Content -Encoding ascii "ADMIN-CREDENTIALS.txt"
  Write-Host "Created .env. Admin login saved to ADMIN-CREDENTIALS.txt" -ForegroundColor Green
} else { Write-Host ".env already exists; keeping it." }
if (Select-String -Path ".env" -Pattern '^(POSTGRES_HOST|DATABASE_URL)=\S' -Quiet) {
  Write-Host "Note: .env points at PostgreSQL (POSTGRES_HOST / DATABASE_URL). That server must be reachable." -ForegroundColor Yellow
}

# ---------------------------------------------------------------- 4. Start the web server
Step "4/7 Starting HoverIQ on $LocalUrl"
if (Test-Path $PidFile) {
  Get-Content $PidFile | ForEach-Object { Stop-Process -Id ([int]$_) -Force -ErrorAction SilentlyContinue }
  Remove-Item $PidFile -Force
  Start-Sleep -Seconds 2
}
$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) {
  $owner = Get-Process -Id $busy[0].OwningProcess -ErrorAction SilentlyContinue
  Fail "Port $Port is already used by '$($owner.ProcessName)' (PID $($busy[0].OwningProcess)). Close it and re-run."
}
$web = Start-Process -FilePath $venvPy -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
  -ArgumentList @("-m", "waitress", "--listen=127.0.0.1:$Port", "--threads=16", "--channel-timeout=300", "wsgi:app") `
  -RedirectStandardOutput (Join-Path $PSScriptRoot "app.log") -RedirectStandardError (Join-Path $PSScriptRoot "app-error.log")
$web.Id | Set-Content -Encoding ascii $PidFile
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Seconds 3
  if ($web.HasExited) { break }
  try { if ((Invoke-WebRequest -UseBasicParsing "$LocalUrl/healthz" -TimeoutSec 5).StatusCode -eq 200) { $ok = $true; break } } catch {}
}
if (-not $ok) { Get-Content (Join-Path $PSScriptRoot "app-error.log") -Tail 40; Fail "HoverIQ did not start - see app-error.log" }
Write-Host "HoverIQ is running locally at http://localhost:$Port" -ForegroundColor Green

# ---------------------------------------------------------------- 5. cloudflared
Step "5/7 Installing cloudflared (if needed)"
$cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $cf) {
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements --silent
  Refresh-Path
  $cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
  if (-not $cf) {
    foreach ($p in @("$env:ProgramFiles\cloudflared\cloudflared.exe", "${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe")) { if (Test-Path $p) { $cf = $p } }
  }
  if (-not $cf) { Fail "cloudflared could not be installed. Get it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ and re-run." }
}
Write-Host "cloudflared: $cf"

# ---------------------------------------------------------------- 6. Named tunnel + DNS
Step "6/7 Creating the named tunnel '$TunnelName' and DNS route $Hostname"
$cfDir = Join-Path $env:USERPROFILE ".cloudflared"
if (-not (Test-Path (Join-Path $cfDir "cert.pem"))) {
  Write-Host "A browser window will open. Sign in to Cloudflare and click AUTHORIZE on the zone hoveriq.co.in." -ForegroundColor Yellow
  & $cf tunnel login
  if (-not (Test-Path (Join-Path $cfDir "cert.pem"))) { Fail "Cloudflare login was not completed." }
}
$existing = & $cf tunnel list --output json | ConvertFrom-Json | Where-Object { $_.name -eq $TunnelName -and -not $_.deleted_at }
if ($existing) { $tunnelId = @($existing)[0].id; Write-Host "Reusing tunnel $TunnelName ($tunnelId)" }
else {
  & $cf tunnel create $TunnelName
  $tunnelId = @(& $cf tunnel list --output json | ConvertFrom-Json | Where-Object { $_.name -eq $TunnelName })[0].id
  Write-Host "Created tunnel $TunnelName ($tunnelId)"
}
$credFile = Join-Path $cfDir "$tunnelId.json"
if (-not (Test-Path $credFile)) { Fail "Tunnel credentials $credFile are missing (tunnel created on another PC?). Run: cloudflared tunnel delete $TunnelName, then re-run this script." }
& $cf tunnel route dns --overwrite-dns $TunnelName $Hostname
@"
tunnel: $tunnelId
credentials-file: $credFile
ingress:
  - hostname: $Hostname
    service: http://localhost:$Port
    originRequest:
      connectTimeout: 30s
  - service: http_status:404
"@ | Set-Content -Encoding ascii (Join-Path $PSScriptRoot "cloudflared-config.yml")

# ---------------------------------------------------------------- 7. Run tunnel
Step "7/7 Starting the tunnel"
$tun = Start-Process -FilePath $cf -WindowStyle Hidden -PassThru -ArgumentList @(
  "tunnel", "--config", "`"$(Join-Path $PSScriptRoot 'cloudflared-config.yml')`"",
  "--logfile", "`"$(Join-Path $PSScriptRoot 'cloudflared.log')`"", "run", $TunnelName)
$tun.Id | Add-Content -Encoding ascii $PidFile
Write-Host "Waiting for https://$Hostname ..."
$public = $false
for ($i = 0; $i -lt 24; $i++) {
  Start-Sleep -Seconds 5
  try { if ((Invoke-WebRequest -UseBasicParsing "https://$Hostname/healthz" -TimeoutSec 10).StatusCode -eq 200) { $public = $true; break } } catch {}
}
if ($public) { Write-Host "`nLIVE: https://$Hostname   (admin: https://$Hostname/admin - login in ADMIN-CREDENTIALS.txt)" -ForegroundColor Green }
else { Write-Host "`nTunnel started, but https://$Hostname is not answering yet (DNS can take a few minutes). Check cloudflared.log." -ForegroundColor Yellow }
Write-Host "Logs: app.log, app-error.log, cloudflared.log.  Emails are saved under instance\outbox (SMTP not configured)."
Write-Host "The site keeps running after you close this window. To stop it, double-click stop-console.cmd."
}
catch { Fail $_.Exception.Message }
Stop-Transcript | Out-Null
Read-Host "Press Enter to close this window"
