# Developer Guide

Everything you need to set up, run and extend the project locally.

## 1. Prerequisites

| Tool | Version | Why |
|------|---------|-----|
| PHP | 7.4+ (8.x recommended) | Runs the form handlers (uses arrow functions, `??`, heredoc). |
| Composer | 2.x | Installs PHPMailer. |
| A modern browser | — | To view the site. |
| Git | any | Version control. |
| Python 3 *(optional)* | 3.x | Handy static preview server for front-end-only work. |

> **On Windows?** See [PHP on Windows](php-installation-windows.md) for a no-admin
> PHP setup before continuing.

## 2. Get the code & dependencies

```bash
git clone <repo-url> HoverIQServices-Website
cd HoverIQServices-Website

# Install PHP dependencies (PHPMailer) into vendor/
composer install
```

> `vendor/` is committed in this repo, but running `composer install` guarantees
> a matching, complete dependency tree.

## 3. Configure mail (for form testing)

Set credentials via environment variables (preferred) — see the
[DevOps Guide](devops-guide.md) for the full list. Minimum for local testing:

```bash
export MAIL_SENDER_EMAIL="you@gmail.com"
export MAIL_SENDER_PASSWORD="your-gmail-app-password"   # NOT your login password
export MAIL_RECEIVER_EMAIL="you@gmail.com"              # send test mail to yourself
```
On Windows PowerShell:
```powershell
$env:MAIL_SENDER_EMAIL="you@gmail.com"
$env:MAIL_SENDER_PASSWORD="your-gmail-app-password"
$env:MAIL_RECEIVER_EMAIL="you@gmail.com"
```

> Gmail requires a **App Password** (Google Account → Security → 2-Step
> Verification → App passwords). Regular passwords are rejected by SMTP.

## 4. Run locally

### Option A — full site with working forms (PHP built-in server)
```bash
# from the project root, with the env vars above exported
php -S localhost:8000
```
Open <http://localhost:8000/index.html>. Submitting the forms will actually send
e-mail through your SMTP settings.

### Option B — front-end only (no PHP needed)
```bash
python -m http.server 8000
```
Open <http://localhost:8000/index.html>. Pages, CSS and JS work, but the PHP
form handlers will **not** execute (you'll download/500 on submit). Use this only
for visual/CSS work.

## 5. Project layout (where things live)

| Path | What it is |
|------|-----------|
| `index.html`, `careers.html` | The two pages |
| `css/style.css`, `css/careers.css` | Styles (shared design tokens at the top of each) |
| `js/main.js` | Nav, sticky header, counters |
| `contactme.php`, `careers.php` | Form handlers |
| `mailing/mailingvariables.php` | **Config** (SMTP + recipient) |
| `mailing/mailfunction.php` | PHPMailer wrapper |
| `mailing/statuspage.php` | Shared success/error page |
| `lib/`, `vendor/`, `images/` | Vendored libs, Composer deps, assets |

See [Technical Design](technical-design.md) for the full tree and component
descriptions.

## 6. Common tasks

### Change the recipient inbox
Edit `$mail_receiver_email` in `mailing/mailingvariables.php` (or set
`MAIL_RECEIVER_EMAIL`). Nothing else needs to change.

### Add a new service card (Home)
Copy an existing `.item` block in `index.html` under **Our Services** and change
the icon class (`feature_box_col_*`), the Font Awesome icon, the `<h6>` title and
the `<p>` description.

### Add a new nav link
Add an `<li><a href="#section">Label</a></li>` inside `.navbar ul` in **both**
pages (keep the pages' navs consistent).

### Adjust the theme colours
Edit the CSS custom properties in the `:root { … }` block at the top of
`css/style.css` (and `css/careers.css`) — e.g. `--navy`, `--cyan`.

## 7. Coding conventions

- **Rem units:** `html` is `62.5%` so `1rem = 10px`. Size in `rem`.
- **Class names are contracts:** JS and CSS depend on them — don't rename
  `.item`, `.header`, `.navbar`, `.counter`, `.contact-form-*`, etc.
- **PHP:** validate on the server, escape everything user-supplied with
  `htmlspecialchars` before putting it in an e-mail body, never echo secrets.
- **Secrets:** never commit real SMTP credentials. Use env vars; `.env` and
  `tmp-uploads/` are git-ignored.

## 8. Linting / sanity checks

```bash
# PHP syntax check for every handler
php -l contactme.php
php -l careers.php
php -l mailing/mailfunction.php
php -l mailing/mailingvariables.php
php -l mailing/statuspage.php
```

## 9. Testing the forms

1. Start the PHP server (Option A) with your env vars.
2. Submit the contact form with valid data → expect the "Thank you!" page and an
   e-mail in your test inbox.
3. Submit with a bad e-mail / empty message → expect the validation error page.
4. On Careers, try a `.txt` file or a >5 MB file → expect the upload error page.
