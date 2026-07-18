# Technical Design

## 1. Technology Stack

| Layer | Technology |
|-------|-----------|
| Markup | HTML5 (`index.html`, `careers.html`) |
| Styling | Custom CSS (`css/style.css`, `css/careers.css`) + Bootstrap 4 **grid only** |
| Interactivity | jQuery 3.6, plus bundled libs (OwlCarousel, Waypoints, CounterUp, Lightbox, Easing) |
| Icons / fonts | Font Awesome 5, Ionicons 2, Google Fonts (Poppins) |
| Back end | **PHP** (form handlers) |
| E-mail | [PHPMailer](https://github.com/PHPMailer/PHPMailer) over SMTP (STARTTLS) |
| Dependency mgmt | Composer (`composer.json`) for PHPMailer |
| Hosting | Static host + PHP runtime; custom domain via `CNAME` (`hoveriq.co.in`) |

> **There is no Python/Flask/Django in this project.** If you were told the
> stack is Python, treat that as inaccurate — the runtime is PHP.

## 2. Architecture Overview

```
                         ┌─────────────────────────────┐
                         │        Web Browser          │
                         │  index.html / careers.html  │
                         │  css/*  js/main.js  lib/*    │
                         └───────────────┬─────────────┘
                                         │ HTTP POST (form submit)
                                         ▼
                ┌───────────────────────────────────────────┐
                │             PHP runtime (host)             │
                │   contactme.php        careers.php         │
                │        │                     │             │
                │        └────────┬────────────┘             │
                │                 ▼                          │
                │        mailing/mailfunction.php            │
                │        mailing/mailingvariables.php  (cfg) │
                │        mailing/statuspage.php  (UI)        │
                │                 │                          │
                │                 ▼  PHPMailer (SMTP+STARTTLS)│
                └─────────────────┼──────────────────────────┘
                                  ▼
                       ┌────────────────────┐
                       │   SMTP server       │
                       │ (e.g. smtp.gmail)   │
                       └─────────┬──────────┘
                                 ▼
                   businessops@hoveriq.co.in (official inbox)
```

The front end is **fully static**. The only server-side code is the two PHP
form handlers and the shared mailing helpers.

## 3. Project Structure

```
HoverIQServices-Website/
├── index.html              # Home page
├── careers.html            # Careers / apply page
├── contactme.php           # Contact form handler  → e-mail
├── careers.php             # Careers form handler   → e-mail (+resume)
│
├── mailing/
│   ├── mailingvariables.php # ⚙️ Configuration: SMTP + official recipient
│   ├── mailfunction.php     # PHPMailer wrapper (send + Reply-To + attachment)
│   └── statuspage.php       # Shared branded success/error page renderer
│
├── css/
│   ├── style.css           # Home page styles (design system)
│   └── careers.css         # Careers page styles
│
├── js/
│   └── main.js             # Nav toggle, sticky header, counters, carousels
│
├── images/                 # Logos, backgrounds, team & testimonial photos
├── lib/                    # Vendored front-end libraries (bootstrap, owl, …)
├── vendor/                 # Composer deps (PHPMailer) — generated
├── composer.json           # PHP dependency manifest
├── CNAME                   # Custom domain (hoveriq.co.in)
├── CODEOWNERS              # Repo ownership (businessops@hoveriq.co.in)
├── .gitignore
├── docs/                   # 📚 This documentation
└── README.md               # Project overview & quick start
```

## 4. Key Components

### 4.1 `mailing/mailingvariables.php` — configuration
Single source of truth for mail settings. Reads from **environment variables**
with sensible fallbacks:

| Variable | Env var | Default |
|----------|---------|---------|
| SMTP host | `MAIL_HOST` | `smtp.gmail.com` |
| SMTP port | `MAIL_PORT` | `587` |
| Sender address | `MAIL_SENDER_EMAIL` | *(empty — must be set)* |
| Sender password | `MAIL_SENDER_PASSWORD` | *(empty — must be set)* |
| Sender name | `MAIL_SENDER_NAME` | `HoverIQ Website` |
| **Recipient** | `MAIL_RECEIVER_EMAIL` | `businessops@hoveriq.co.in` |
| Recipient name | `MAIL_RECEIVER_NAME` | `HoverIQ Services` |

### 4.2 `mailing/mailfunction.php` — mail sender
`mailfunction($to, $toName, $htmlBody, $attachment, $subject, $replyTo)`:
- Falls back to the configured official inbox when `$to` is empty.
- Sends HTML mail with a generated plain-text `AltBody`.
- Adds **Reply-To** (the visitor) so staff can reply directly.
- Optionally attaches a file (the resume).
- Wrapped in `try/catch`; failures are logged server-side, not shown to users.

### 4.3 `contactme.php` / `careers.php` — handlers
- Accept **POST only**.
- Trim + validate input; validate e-mail with `filter_var`.
- `careers.php` additionally validates the upload (type + size), stores it in a
  private `tmp-uploads/` folder under a sanitized unique name, attaches it, then
  deletes it after sending.
- Escape all user data (`htmlspecialchars`) before embedding in the HTML body.
- Render a branded status page via `statuspage.php`.

### 4.4 `js/main.js` — front-end behaviour
- Mobile nav toggle (`.nav-toggle`).
- Sticky-header style toggled with the `.scrolled` class on scroll.
- Animated integer counters.
- OwlCarousel initialisation (testimonials/clients — currently commented out).
- Smooth "back to top".

## 5. Styling / Design System

Both stylesheets share a token set (CSS custom properties):

- **Brand colours:** navy `#002e5f`, cyan `#00bfff`, plus neutrals.
- **Radii, shadows, gradients** defined once as variables.
- `html { font-size: 62.5% }` so `1rem = 10px` (kept for compatibility with
  existing rem values).
- Responsive breakpoints at ~992px, ~850px (nav collapse) and ~600px.

## 6. Design Decisions & Trade-offs

- **CDN + vendored libs:** front-end libraries load from CDN with local copies
  in `lib/` as a fallback and for offline dev.
- **Config over code:** the recipient inbox lives in one config file so the
  business can reroute mail without a developer.
- **No database:** submissions are transient (e-mailed, not stored). Resumes are
  deleted immediately after the mail attempt to avoid accumulating PII on disk.
- **Static-first:** everything except the two handlers is static, keeping
  hosting cheap and fast.

## 7. Known Constraints

- **PHP required for forms.** A pure static host (e.g. GitHub Pages) will serve
  the pages but **cannot execute** `contactme.php` / `careers.php`. Use a PHP
  host, or replace the handlers with a form/e-mail service (see
  [DevOps Guide](devops-guide.md)).
- SMTP credentials must be provided via environment variables in production.
