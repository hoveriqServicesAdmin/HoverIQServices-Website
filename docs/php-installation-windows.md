# Installing PHP on Windows (for local development)

This guide sets up PHP so you can run the HoverIQ Services website locally with
PHP's built-in web server (e.g. `php -S localhost:8040`). It documents the exact
approach used on this machine and is reproducible on any Windows 10/11 x64 box.

---

## 1. Why this approach

| Decision | Choice | Reason |
| --- | --- | --- |
| Install method | **Manual ZIP** (portable build) | No administrator rights required; fully self-contained; easy to remove. |
| Version | **PHP 8.4.x NTS, x64 (vs17)** | Current stable branch. **NTS** (Non-Thread-Safe) is the right build for the CLI / built-in server. |
| Install location | `C:\Users\<you>\php` | User-writable — creating a folder at the drive root (`C:\php`) or under `C:\Program Files` needs admin. |
| PATH scope | **User** PATH (`setx`) | No admin needed; applies to your account. |
| Extensions | `openssl`, `mbstring`, `curl`, `fileinfo` | `openssl` + `mbstring` are required for sending mail via Gmail SMTP/TLS (PHPMailer). |

> This project's only PHP dependency is **PHPMailer** (`vendor/` is already
> committed), which needs PHP ≥ 5.5 and the bundled `ctype`/`filter`/`hash`
> extensions. Any modern PHP 8.x works; we use 8.4 for longevity.

---

## 2. Prerequisites

- Windows 10/11, 64-bit (x64 / AMD64).
- **Visual C++ 2015–2022 Redistributable (x64)** — required by the vs17 build.
  It is present on most machines. If PHP fails to start with a missing
  `VCRUNTIME140.dll`, install it from:
  <https://aka.ms/vs/17/release/vc_redist.x64.exe> (this installer *does* need
  admin rights).

---

## 3. Step-by-step (manual ZIP)

Replace `<you>` with your Windows username (here: `Admin`). Run these in
**PowerShell** (no admin required).

### 3.1 Download

Find the latest NTS x64 zip at
<https://windows.php.net/download/> (or the archive at
<https://downloads.php.net/~windows/releases/>). The file we used:

```
php-8.4.23-nts-Win32-vs17-x64.zip
```

Download it (adjust the version/URL to whatever is current):

```powershell
$ver = "8.4.23"
$zip = "$env:TEMP\php-$ver-nts-x64.zip"
Invoke-WebRequest -Uri "https://downloads.php.net/~windows/releases/php-$ver-nts-Win32-vs17-x64.zip" -OutFile $zip
```

**Optional integrity check** — compare against the SHA-256 published next to the
download:

```powershell
Get-FileHash $zip -Algorithm SHA256 | Format-List
```

### 3.2 Extract

```powershell
$dest = "$env:USERPROFILE\php"
Expand-Archive -Path $zip -DestinationPath $dest -Force
```

You should now have `C:\Users\<you>\php\php.exe`.

### 3.3 Create and configure `php.ini`

PHP ships two templates. Copy the development one to the active `php.ini`:

```powershell
Copy-Item "$dest\php.ini-development" "$dest\php.ini"
```

Then enable the extensions we need. Open `C:\Users\<you>\php\php.ini` and make
these changes (remove the leading `;` to uncomment):

```ini
; Point PHP at its bundled extensions folder
extension_dir = "ext"

; Enable required/recommended extensions
extension=openssl
extension=mbstring
extension=curl
extension=fileinfo
```

`openssl` and `mbstring` are the important ones for outbound email over TLS.

### 3.4 Add PHP to your PATH (User scope, no admin)

```powershell
$dest = "$env:USERPROFILE\php"
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$dest*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$dest", "User")
}
```

Close and reopen your terminal so the new PATH takes effect (or, in the current
session only: `$env:Path += ";$dest"`).

### 3.5 Verify

```powershell
php -v            # should print PHP 8.4.x (NTS)
php -m            # module list — confirm "openssl" and "mbstring" appear
```

If `php -v` errors about a missing `VCRUNTIME140.dll`, install the VC++
redistributable (see Prerequisites) and retry.

---

## 4. Run the website on port 8040

From the project root
(`C:\Users\Admin\HoverIQ_Website\HoverIQServices-Website`):

```powershell
php -S localhost:8040
```

Then open <http://localhost:8040/>. The homepage (`index.html`) and the PHP
form handlers (`/contactme.php`, `/careers.php`) are served from the same root.

**Enabling email (optional).** The contact/careers forms only *deliver* mail if
SMTP credentials are provided via environment variables (see
`mailing/mailingvariables.php`). Set them before starting the server:

```powershell
$env:MAIL_SENDER_EMAIL   = "notifications@hoveriq.co.in"
$env:MAIL_SENDER_PASSWORD = "<gmail app password>"   # a Google App Password, not your account password
php -S localhost:8040
```

Without these, pages still render — only form submission won't send email.

---

## 5. Alternative install methods

- **winget** (installs machine-wide, prompts for admin/UAC):
  ```powershell
  winget install PHP.PHP
  ```
  Simpler, but less control over version/location and requires elevation.

- **XAMPP / Laragon** — full Apache + MySQL + PHP stacks. Overkill for this
  site (no database is used) but convenient if you want a bundled dashboard.

---

## 6. Uninstall / rollback (manual ZIP)

```powershell
# Remove the install directory
Remove-Item "$env:USERPROFILE\php" -Recurse -Force

# Remove it from the User PATH
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$clean = ($userPath -split ';' | Where-Object { $_ -and $_ -notlike "*\php" }) -join ';'
[Environment]::SetEnvironmentVariable("Path", $clean, "User")
```

---

## 7. Troubleshooting

| Symptom | Cause / Fix |
| --- | --- |
| `php` not recognized after install | New PATH not loaded — reopen the terminal, or run `$env:Path += ";$env:USERPROFILE\php"`. |
| `VCRUNTIME140.dll was not found` | Install VC++ 2015–2022 x64 redistributable: <https://aka.ms/vs/17/release/vc_redist.x64.exe> (needs admin). |
| Mail fails with a TLS/SSL error | `openssl` extension not enabled — uncomment `extension=openssl` in `php.ini` and confirm with `php -m`. |
| `Failed to listen on localhost:8040` | Port already in use — pick another port or stop the process holding 8040 (`Get-NetTCPConnection -LocalPort 8040`). |
| Multibyte/encoding issues in emails | Enable `extension=mbstring` in `php.ini`. |
