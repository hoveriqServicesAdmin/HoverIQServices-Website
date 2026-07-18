# DevOps Guide

Operational guide: environment configuration, **application start-up commands**,
and deployment options.

---

## 1. Environment configuration

All mail settings are read from environment variables by
[`mailing/mailingvariables.php`](../mailing/mailingvariables.php), with fallbacks.
Set these on the host/CI, **never commit real secrets**.

| Variable | Required | Default | Notes |
|----------|----------|---------|-------|
| `MAIL_HOST` | no | `smtp.gmail.com` | SMTP server hostname |
| `MAIL_PORT` | no | `587` | STARTTLS port |
| `MAIL_SENDER_EMAIL` | **yes** | *(empty)* | Mailbox that authenticates & sends |
| `MAIL_SENDER_PASSWORD` | **yes** | *(empty)* | SMTP / Gmail **App Password** |
| `MAIL_SENDER_NAME` | no | `HoverIQ Website` | From display name |
| `MAIL_RECEIVER_EMAIL` | no | `businessops@hoveriq.co.in` | Official inbox |
| `MAIL_RECEIVER_NAME` | no | `HoverIQ Services` | Recipient display name |

### Gmail specifics
1. Enable **2-Step Verification** on the Google account.
2. Create an **App Password** (Google Account → Security → App passwords).
3. Use that 16-character password as `MAIL_SENDER_PASSWORD`.

### Setting env vars

**Linux/macOS (bash):**
```bash
export MAIL_SENDER_EMAIL="notifications@hoveriq.co.in"
export MAIL_SENDER_PASSWORD="xxxxxxxxxxxxxxxx"
export MAIL_RECEIVER_EMAIL="businessops@hoveriq.co.in"
```

**Windows (PowerShell):**
```powershell
$env:MAIL_SENDER_EMAIL   = "notifications@hoveriq.co.in"
$env:MAIL_SENDER_PASSWORD= "xxxxxxxxxxxxxxxx"
$env:MAIL_RECEIVER_EMAIL = "businessops@hoveriq.co.in"
```

---

## 2. Application start-up commands

### 2.1 Install dependencies
```bash
composer install --no-dev --optimize-autoloader
```

### 2.2 Local / staging — PHP built-in server
Serves the full site including working PHP form handlers.
```bash
# from the project root
php -S 0.0.0.0:8000
```
- App URL: `http://<host>:8000/index.html`
- Careers: `http://<host>:8000/careers.html`

Run it in the background (Linux):
```bash
nohup php -S 0.0.0.0:8000 > php-server.log 2>&1 &
```

### 2.3 Front-end-only preview (no PHP; visual work only)
```bash
python -m http.server 8000        # or: npx serve .
```

### 2.4 Production — Apache
Point a vhost `DocumentRoot` at the project root; ensure `mod_php` (or PHP-FPM)
is enabled. Minimal vhost:
```apache
<VirtualHost *:80>
    ServerName hoveriq.co.in
    DocumentRoot /var/www/hoveriq
    DirectoryIndex index.html
    <Directory /var/www/hoveriq>
        AllowOverride All
        Require all granted
    </Directory>
    # Keep uploaded resumes private
    <Directory /var/www/hoveriq/tmp-uploads>
        Require all denied
    </Directory>
</VirtualHost>
```
```bash
sudo systemctl reload apache2
```

### 2.5 Production — Nginx + PHP-FPM
```nginx
server {
    listen 80;
    server_name hoveriq.co.in;
    root /var/www/hoveriq;
    index index.html;

    location / { try_files $uri $uri/ =404; }

    location ~ \.php$ {
        include fastcgi_params;
        fastcgi_pass unix:/run/php/php8.2-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
    }

    location /tmp-uploads/ { deny all; }   # never serve resumes publicly
}
```
```bash
sudo nginx -t && sudo systemctl reload nginx
```

### 2.6 Docker (self-contained PHP host)
```dockerfile
# Dockerfile
FROM php:8.2-apache
COPY . /var/www/html/
RUN a2enmod rewrite
EXPOSE 80
```
```bash
docker build -t hoveriq-site .
docker run -d -p 8080:80 \
  -e MAIL_SENDER_EMAIL="notifications@hoveriq.co.in" \
  -e MAIL_SENDER_PASSWORD="xxxxxxxxxxxxxxxx" \
  -e MAIL_RECEIVER_EMAIL="businessops@hoveriq.co.in" \
  --name hoveriq hoveriq-site
```
App: `http://localhost:8080/index.html`

---

## 3. Deployment options

| Option | Serves pages | Runs PHP forms | Notes |
|--------|:---:|:---:|-------|
| **GitHub Pages** (via `CNAME`) | ✅ | ❌ | Static only — forms won't send mail. |
| **Shared PHP hosting / cPanel** | ✅ | ✅ | Upload files, set env vars in panel. |
| **VPS + Apache/Nginx** | ✅ | ✅ | Full control (sections 2.4–2.5). |
| **Docker/container platform** | ✅ | ✅ | Section 2.6. |

> **Important:** The custom domain is configured for GitHub Pages via `CNAME`,
> but GitHub Pages **cannot execute PHP**. To make the Contact/Careers forms
> work you must either (a) host the site on a PHP-capable server, or (b) replace
> the PHP handlers with a third-party form/e-mail endpoint (e.g. Formspree,
> Web3Forms, or an SMTP API) and point the form `action` at it.

---

## 4. Post-deploy checklist

- [ ] `composer install` ran; `vendor/` present.
- [ ] All `MAIL_*` env vars set on the host (sender creds are the critical ones).
- [ ] Submit a test contact enquiry → confirm it lands in the official inbox.
- [ ] Submit a test job application with a PDF → confirm attachment arrives.
- [ ] `tmp-uploads/` is **not** publicly accessible.
- [ ] HTTPS/TLS enabled on the domain.
- [ ] Server error log location known (mail failures are logged via `error_log`).

## 5. Operations notes

- **Where do failures show up?** PHPMailer exceptions are caught and written to
  the PHP error log (`error_log`); the visitor only sees a friendly error page.
- **Resume storage:** files are written to `tmp-uploads/` and deleted right after
  the send attempt — no long-term PII on disk.
- **Rotating credentials:** update the `MAIL_SENDER_*` env vars and restart the
  PHP process / container. No code change required.
- **Changing the recipient:** update `MAIL_RECEIVER_EMAIL` (or the default in
  `mailing/mailingvariables.php`) and reload.
