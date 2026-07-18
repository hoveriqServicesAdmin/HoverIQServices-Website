# HoverIQ Services — Website

Public marketing & lead-generation website for **HoverIQ Services PVT LTD**
(`hoveriq.co.in`). It showcases the company's software offerings across FMCG,
Retail, Dairy Management and Azure cloud data services, and lets visitors get in
touch or apply for jobs.

<p>
  <img alt="Front end: HTML/CSS/jQuery" src="https://img.shields.io/badge/frontend-HTML%20%7C%20CSS%20%7C%20jQuery-002e5f">
  <img alt="Back end: PHP" src="https://img.shields.io/badge/backend-PHP%20%2B%20PHPMailer-777bb4">
  <img alt="Docs" src="https://img.shields.io/badge/docs-/docs-00bfff">
</p>

> **Stack note:** this project is **HTML/CSS/JS + PHP** — there is **no
> Python/Flask/Django** here. If you were told otherwise, the docs below reflect
> what the code actually is.

---

## ✨ What's inside

- **Two pages:** Home (`index.html`) and Careers (`careers.html`).
- **Two working forms:** Contact us and Job Application (with resume upload),
  both delivered by e-mail to a **single configurable inbox**.
- **Modern, responsive UI:** a shared design system (navy + cyan), sticky
  navigation, animated counters, and mobile menu.

## 🏗️ High-level architecture

The front end is fully **static**. The only server-side code is two PHP form
handlers that send e-mail via PHPMailer over SMTP.

```
   Browser (static HTML/CSS/JS)
        │  form POST
        ▼
   PHP handlers ── contactme.php / careers.php
        │
        ├── mailing/mailingvariables.php   ⚙️  config: SMTP + official inbox
        ├── mailing/mailfunction.php        ✉️  PHPMailer wrapper (+Reply-To, +attachment)
        └── mailing/statuspage.php          🖼️  branded success / error page
        │
        ▼  SMTP (STARTTLS)
   businessops@hoveriq.co.in   (official inbox — set in one config file)
```

- **Config-driven:** change the recipient in **one** place
  (`mailing/mailingvariables.php` or the `MAIL_RECEIVER_EMAIL` env var) to
  reroute all site e-mail.
- **No database:** submissions are e-mailed, not stored; uploaded resumes are
  deleted right after sending.

Full diagrams and sequence flows: [`docs/flow.md`](docs/flow.md).
Design decisions & components: [`docs/technical-design.md`](docs/technical-design.md).

## 📁 Project structure

```
HoverIQServices-Website/
├── index.html              # Home page
├── careers.html            # Careers / apply page
├── contactme.php           # Contact form handler  → e-mail
├── careers.php             # Careers form handler   → e-mail (+ resume)
├── mailing/
│   ├── mailingvariables.php # ⚙️ Config: SMTP settings + official recipient
│   ├── mailfunction.php     # PHPMailer wrapper
│   └── statuspage.php       # Shared branded status page
├── css/
│   ├── style.css           # Home styles (design tokens at top)
│   └── careers.css         # Careers styles
├── js/
│   └── main.js             # Nav toggle, sticky header, counters
├── images/                 # Logos, backgrounds, photos
├── lib/                    # Vendored front-end libraries
├── vendor/                 # Composer deps (PHPMailer)
├── composer.json           # PHP dependency manifest
├── CNAME                   # Custom domain (hoveriq.co.in)
├── docs/                   # 📚 Full documentation (start at docs/README.md)
└── README.md               # You are here
```

## 🚀 Quick start

```bash
# 1. Install PHP dependencies (PHPMailer)
composer install

# 2. Configure the sending mailbox (see docs/devops-guide.md for all vars)
export MAIL_SENDER_EMAIL="you@gmail.com"
export MAIL_SENDER_PASSWORD="your-gmail-app-password"
export MAIL_RECEIVER_EMAIL="you@gmail.com"        # where enquiries land

# 3. Run the site (with working forms)
php -S localhost:8000
#   → open http://localhost:8000/index.html
```

Front-end-only preview (no PHP, CSS/JS work only):
```bash
python -m http.server 8000
```

## 📚 Documentation

| Doc | Purpose |
|-----|---------|
| [docs/README.md](docs/README.md) | Documentation index |
| [Functional Specification](docs/functional-specification.md) | What the site does & requirements |
| [Technical Design](docs/technical-design.md) | Stack, structure, components, decisions |
| [Application & Data Flow](docs/flow.md) | Request & form-submission flows (diagrams) |
| [User Guide](docs/user-guide.md) | Using the site & editing content |
| [Developer Guide](docs/developer-guide.md) | Local setup, running & extending |
| [DevOps Guide](docs/devops-guide.md) | Start-up commands, env config & deployment |

## ⚠️ Hosting note

The custom domain is wired to **GitHub Pages** via `CNAME`, which serves the
static pages but **cannot run PHP**. To make the Contact/Careers forms actually
send mail, host on a **PHP-capable server** (Apache/Nginx/Docker — see the
[DevOps Guide](docs/devops-guide.md)) or swap the PHP handlers for a hosted
form/e-mail endpoint.

## 📧 Contact

HoverIQ Services PVT LTD · Pune, Maharashtra, India ·
**businessops@hoveriq.co.in**
