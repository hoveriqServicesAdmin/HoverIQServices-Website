# HoverIQ website: design guide

This guide documents the visual language, components and UX patterns used across the public site, the candidate and client portals, the estimate studio, the admin and the emails and PDFs. Use it when you add pages or change the look, so everything stays consistent.

Contents

1. Design principles
2. Brand tokens: colour, type, spacing, radius, elevation
3. Logo and favicon
4. Layout and grid
5. Imagery
6. Iconography
7. Motion
8. Components
9. Page anatomy
10. Portals, estimate studio and admin
11. Emails and PDFs
12. Accessibility
13. Responsive behaviour
14. How to extend the UI
15. File map

---

## 1. Design principles

1. **One message per section.** A headline, at most two lines of support text, one action.
2. **Whitespace is premium.** Sections breathe: 112 px vertical padding on desktop, 72 px on mobile.
3. **Images do the selling.** Every major section pairs copy with a purposeful HD visual.
4. **Consistency through tokens.** Colours, type, spacing and radius come from CSS variables; never hard-code new values.
5. **Content is data.** Repeating elements (cards, people, offices, jobs, FAQs) are database rows rendered by shared macros.
6. **Calm, honest motion.** Short fades and lifts that support reading; disabled for people who prefer reduced motion.

Reference inspiration: the editorial calm and dense, well-organised navigation of large financial brands, combined with the image-first product storytelling of consumer tech brands. Nothing is copied: layouts, fonts and assets are HoverIQ's own.

## 2. Brand tokens

Defined at the top of `app/static/css/main.css` under `:root`.

### Colour

| Token | Value | Use |
| --- | --- | --- |
| `--navy` | `#0B1F3A` | Hero overlays, dark sections, footer, estimate panel |
| `--navy-2` | `#12294B` | Hover on dark buttons |
| `--ink` | `#0E1726` | Headlines and body text |
| `--accent` | `#2F6BFF` | Primary buttons, links, active states, progress |
| `--accent-600` | `#1F56E0` | Hover/pressed accent |
| `--accent-50` | `#EEF3FF` | Icon tiles, info alerts, highlighted rows |
| `--warm` | `#F2A93B` | Sparse highlights: logo dot, hardening sprint, chat ping |
| `--surface` | `#FFFFFF` | Page and card backgrounds |
| `--muted` | `#F3F5F8` | Alternating sections, portal background |
| `--text-2` | `#5A6474` | Secondary text, captions |
| `--line` | `#E3E7ED` | Borders, dividers |
| `--good` / `--good-50` | `#12A150` / `#E8F7EE` | Success, within budget |
| `--warn` / `--warn-50` | `#C27803` / `#FFF6E5` | Needs attention, stretch budget |
| `--bad` / `--bad-50` | `#D93636` / `#FDECEC` | Errors, out of budget |

Rules: use `--accent` for one primary action per view. `--warm` is never used for text on white. All text and background pairs meet WCAG AA (4.5:1 for body text).

### Typography

| Role | Font | Size (desktop / mobile) | Weight |
| --- | --- | --- | --- |
| Display (home hero) | Fraunces | `clamp(40px, 5.6vw, 68px)` | 500 |
| H1 | Fraunces | `clamp(34px, 4.4vw, 52px)` | 500 |
| H2 | Inter | `clamp(26px, 2.8vw, 36px)` | 650 |
| H3 | Inter | 21 px | 650 |
| Body | Inter | 17 px / 16 px, line-height 1.65 | 400 |
| Lead | Inter | 19 px, `--text-2` | 400 |
| Overline | Inter | 12 px, uppercase, 0.1 em tracking, `--accent` | 650 |
| Small | Inter | 14 px | 400–600 |

Fonts load from Google Fonts with `display=swap`. Fallbacks: Georgia (display) and the system UI font (body). Admin pages use Inter for headings to stay compact.

### Spacing, radius, elevation

- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48, 64, 96, 112/128.
- Radius: `--radius-sm` 4 px, `--radius` 12 px (cards), `--radius-lg` 20 px (media, panels), `--pill` for buttons and chips. Product cards and CTA bands use 24–28 px.
- Elevation: `--shadow-sm` (inputs, segmented controls), `--shadow` (hover lift), `--shadow-lg` (mega-menu, drawers, chat panel). Cards are flat at rest and lift 4 px on hover.

## 3. Logo and favicon

The mark is a rounded blue square with a white "H" and a warm dot (the "IQ" spark), drawn inline by the `logo()` macro and in `static/img/favicon.svg`. The wordmark is "Hover" + "IQ" in the accent colour (light blue `#9DB8FF` on dark backgrounds).

To use an official logo: replace `static/img/favicon.svg` and the `logo()` macro in `templates/components/macros.html` with your SVG. Keep a minimum clear space of half the mark's height.

## 4. Layout and grid

- Container: `--container` 1280 px max, 24 px gutters (16 px below 900 px).
- Grids: `.grid-2`, `.grid-3`, `.grid-4` with 24 px gaps; `.split` for 55/45 text-and-image rows; `.alt-row` alternates image side per row.
- Breakpoints: 640, 900, 1100, 1200 px (see section 13).
- Header: 84 px tall and transparent over hero images; becomes solid white at 68 px after 80 px of scrolling. Pages without a dark hero use `is-static` (always solid).

## 5. Imagery

**Style.** Real people in modern offices with natural light; clean product and device shots; abstract data/network visuals for data, graph and AI topics. Avoid clip-art, heavy filters and stock clichés (handshakes over laptops, people pointing at blank screens).

**Current images.** The seed content uses high-resolution photos hot-linked from **Unsplash** (free for commercial use under the Unsplash licence). Each URL requests the right width (`w=800/1400/2400`) through `srcset`, so phones download small files and retina desktops get sharp ones. If an image URL ever fails, the component falls back to a navy-to-blue gradient, so layouts never break.

**Replacing images (recommended before launch).**
1. Shoot or license your own images (leadership portraits, office, team, product screens).
2. Export at **2400 px** on the long edge (portraits 1200×1200), JPEG quality 80 or WebP.
3. In the admin, open the record (Hero slides, Products, Services, People, Offices, Content blocks) and use **Upload** next to the image field. Uploaded files are stored on the persistent volume and recorded in **Media library** with alt text and licence.

**Aspect ratios.** Heroes: full-bleed (cover). Cards: 16:10 (products), 4:3 (split sections). Portraits: 1:1. Office thumbnails: 1:1.

**Overlay.** Hero images get a navy gradient (92% → 20% left to right, plus a bottom fade) so white text stays legible on any photo.

**Leadership portraits.** Until real photos are uploaded, leaders show elegant monogram tiles (initials on a navy gradient). Roles not yet filled show a neutral striped "TBA" tile. Never use stock photos to represent real people.

## 6. Iconography

Outline icons, 1.6 px stroke, round caps (Lucide-style), defined once in the `ICONS` map in `components/macros.html` and rendered with `{{ icon('name') }}`. Sizes: `.icon-sm` 16 px, default 20 px, `.icon-lg` 28 px. Inside tiles, icons sit on `--accent-50` squares with 14 px radius.

Available names include: arrow-right, chevron-down, menu, x, check, message, send, map-pin, phone, mail, briefcase, clock, users, user, database, share, cloud, cpu, globe, smartphone, layers, sparkles, calendar, shield, lifebuoy, eye, target, heart, book, home, cart, flask, star, box, truck, credit-card, gift, chart, layout, clipboard, receipt, user-plus, barcode, file-check, file, pill, stethoscope, bell, search, upload, download, linkedin, x-social, youtube, instagram, logout, plus, trash, edit, pause, play, filter, bot, inbox, grid, external, info, settings.

The `icon` field on Services, Product features and Content blocks takes one of these names.

## 7. Motion

| Interaction | Motion |
| --- | --- |
| Section reveal | Fade up 24 px over 700 ms, staggered by 80 ms (`.reveal`, `.reveal-delay-1..3`) |
| Card hover | Lift 4 px + soft shadow over 300 ms |
| Hero slides | Cross-fade 1 s; image slowly settles from 106% to 100% scale; 7 s per slide with a progress dot |
| Mega-menu | Fade and slide 8 px over 200 ms |
| Counters | Count up over 1.4 s when visible |
| Estimate studio | Stories and epics slide in; amounts count up; sprint blocks light up one by one; spinner on the running step |

`prefers-reduced-motion: reduce` disables all animation and the hero autoplay.

## 8. Components

All are Jinja macros in `templates/components/macros.html` unless noted.

| Component | Macro / class | Notes |
| --- | --- | --- |
| Button | `.btn` + `.btn-primary`, `.btn-ghost`, `.btn-light`, `.btn-outline-light`, `.btn-dark`, `.btn-danger`; sizes `.btn-sm`, `.btn-lg`, `.btn-block` | Pill shape, 48 px default height |
| Page hero | `page_hero(title, subtitle, image, crumbs, overline, small)` | Accepts a `call` block for buttons |
| Section header | `section_head(overline, title, lead, center)` | |
| Product card | `product_card(p)` | Image, industry dot in the product's accent colour, name, tagline, link |
| Service tile | `service_tile(s)` | Hover reveals the service photo on navy |
| Person card + bio drawer | `person_card(p)`, `person_drawer(p)` | Click opens a side drawer with the full bio |
| Job row | `job_row(j)` | Title, department, location, mode, experience |
| Form field | `field(name, label, errors, form, type, required, hint, placeholder, value, attrs)` | Shows inline errors and hints |
| Select | `select(name, label, options, ...)` | Options as strings or (value, label) pairs |
| Anti-spam | `honeypot()` | Hidden bot trap + CSRF token |
| Status badge | `status_badge(s)` | Colour by status (New, Shortlisted, Won, Lost…) |
| Image | `img(src, alt, priority)` | Responsive `srcset` for Unsplash, lazy loading, graceful fallback |
| Breadcrumb | `breadcrumb(items)` | |
| Chips | `.chip`, `.chip.active`, `.badge` (+ `-accent`, `-good`, `-warn`, `-bad`) | |
| Accordion | `<details>` inside `.accordion` | FAQ sections |
| Tabs | `.tabs[data-tabs]` + `.tab[data-target]` + `.tab-panel` | Keyboard and click |
| Side drawer | `.side-drawer` with `[data-drawer=id]` trigger | Leadership bios, apply form |
| Toasts | `HQ.toast(msg, kind)` | Flash messages render as toasts too |
| Chat | `components/chat.html` + `static/js/chat.js` | See section 10 |

## 9. Page anatomy

| Page | Sections (top to bottom) | Data source (admin) |
| --- | --- | --- |
| Home | Hero carousel → industries strip → who we are + counters → product showcase → services grid → why HoverIQ (dark) → success stories (only if published) → estimate studio CTA → leadership teaser → careers banner → enquiry form | Hero slides, Content blocks (page=home), Home counters, Products (featured), Services, People (featured), Case studies, Jobs count |
| About | Hero → vision/mission/promise → story → milestones (if any) → values → leadership (dark) → presence CTA | Content blocks (page=about), Story milestones, People |
| Leadership | Hero → executive team → key people by department → hiring CTA | People (group=leadership / key) |
| Our presence | Hero → office list + Google Map (sticky on desktop, on top on mobile) | Offices |
| Products | Hero → industry filter chips → product cards → customise/estimate CTA | Products, Industries |
| Product detail | Hero with demo CTA → sticky in-page tabs → overview + highlights → feature tour → who it's for + integrations → FAQs → demo request form → more products | Products, Product features, FAQs (scope `product:<slug>`) |
| Services | Hero → alternating rows per service → delivery process (dark) | Services, Service capabilities |
| Service detail | Hero → problem → capabilities → process + tech stack → case study → FAQs → enquiry form → other services | Services, capabilities, Case studies, FAQs (scope `service:<slug>`) |
| Careers | Hero → life at HoverIQ + benefits → filters → job list → general application link | Content blocks (page=careers), Jobs |
| Job detail | Title band → description + key skills → sticky apply card → apply drawer | Jobs, Job skills, Job questions |
| Contact | Hero → form (or thank-you state) → office cards, chat card, map | Offices |
| Legal | Plain header → prose | Pages (privacy, terms, cookies) |

## 10. Portals, estimate studio and admin

**Auth pages** use a split layout: inspirational image with benefit list on the left, focused form on the right (stacked on mobile).

**Candidate portal**: dashboard with completeness meter, recommended jobs (match %), applications with status, snapshot and privacy controls. The 5-step wizard (Resume → Basics → Skills → Experience → Preferences) has a clickable stepper, a progress bar, type-ahead skills with proficiency/years, and repeaters for roles, education and certifications. Salary fields carry a privacy reassurance.

**Client portal**: KPI tiles, estimates (with PDF), demo requests (with calendar file), questions and replies, product resources, company details.

**Estimate studio** (`client/studio.html`, `static/js/studio.js`) has three columns:
- Left: the requirement (text or document), product type, platforms and optional details.
- Centre: a stepper (Describe → Breakdown → Plan → Cost → Summary), a progress bar driven by real server events, a status list (spinner on the running step, tick when done), and the live backlog where epic cards and story cards stream in while "Writing the next story…" shows.
- Right: the dark live-estimate panel with counting amounts and sprint blocks (light blue = set-up, blue = build, warm = hardening). Infrastructure is always shown as client-provided.
- After completion, the summary appears below with tabs: Overview (KPIs, team, cost donut), Backlog (untick stories for what-if), Delivery plan (Gantt), Cost breakdown (table, cost by epic, payment milestones), Assumptions. What-if controls (maintenance years, squads, currency) recalculate instantly; "Save as new version" creates a new PDF.
- Mobile: columns stack; while generating, the estimate panel becomes a compact sticky bar at the bottom.

**Admin** uses a navy sidebar (Dashboard, Business desk, Recruitment, Applications, then data groups) with a search bar on top. Recruitment cards show a score ring, five sub-score bars, a salary band bar (green budget, hatched stretch, pins for minimum and target), and matched/missing skill chips.

## 11. Emails and PDFs

**Emails** (`templates/emails/`) use a 600 px table layout that renders in Outlook and Gmail: navy header with the wordmark, a 3 px accent rule, white body, light footer. Internal notifications use a two-column key/value table and an accent button to open the record in the admin. Subjects follow `[Type] Topic – Company – Contact` so the businessops inbox can be filtered. Wording can be overridden per email in **Admin → Settings → Email templates** (see the user guide).

**Estimate PDF** (ReportLab, A4): a navy cover band with the project title, client, reference and validity; executive summary tiles; cost breakdown table with "how it is calculated" text; team per sprint; delivery plan; payment milestones; full scope with acceptance criteria; assumptions and exclusions. The footer reads "Indicative estimate, subject to discovery. Confidential." with page numbers. DejaVu Sans is embedded for the ₹ symbol.

## 12. Accessibility

Target: WCAG 2.2 AA.
- Semantic landmarks (`header`, `nav`, `main`, `footer`), one H1 per page, and a skip link.
- Every interactive element is keyboard reachable with a visible 3 px focus ring; Escape closes menus, drawers and chat.
- The carousel has a pause button, slide labels and swipe support; autoplay stops on hover and with reduced motion.
- Form errors appear next to fields with `role="alert"`; required fields are marked.
- Live regions announce chat replies and estimate progress (`aria-live="polite"`).
- Images need alt text (enforced in the Media library); decorative images use empty alt.
- Colour is never the only signal: status badges carry words; skill chips carry ✓/✗.

## 13. Responsive behaviour

| Width | Changes |
| --- | --- |
| ≤ 1200 px | Estimate studio: live panel moves below the backlog |
| ≤ 1100 px | Main nav collapses into the full-screen navy drawer; 4-column grids become 2 |
| ≤ 900 px | Splits and alternating rows stack; presence map moves above the list; filters stack; portals become single column; section padding reduces to 72 px; gutters 16 px |
| ≤ 640 px | Forms single column; job rows stack; chat panel goes full-screen; cookie bar and toasts span the width |

Test on Chrome/Edge/Safari/Firefox desktop, Safari iOS and Chrome Android at 360, 390, 768, 1024, 1280 and 1440 px.

## 14. How to extend the UI

**Add a section to an existing page without code:** create a Content block with the page key (home, about, careers…) and a block key the template already renders (for example another `why` item on home, or another `values` item on about).

**Add a brand-new static page:** Admin → Pages → Add new (slug, title, body). It appears at `/legal/<slug>`; link it from the footer by editing `layouts/base.html`.

**Add a new page type (developer):**
1. Add a route in the right blueprint (for example `app/blueprints/public.py`).
2. Create `templates/pages/<name>.html` extending `layouts/base.html`; use `page_hero`, `section_head` and existing card macros.
3. If the content repeats, add a model with an `__admin__` dict and register it in `ADMIN_MODELS` (`app/models/__init__.py`); it appears in the admin automatically.
4. Add the URL to `sitemap()` and to the navigation.

**Change colours or fonts:** edit the tokens in `:root` in `main.css` (and the email/PDF colours in `templates/emails/layout.html` and `services/estimator/pdf.py`).

## 15. File map

```
app/static/css/main.css        design system (tokens → components → pages → responsive)
app/static/css/admin.css       admin layout, score ring, salary band
app/static/js/main.js          header, mega-menu, drawer, carousel, reveal, counters, tabs, toasts, cookies, map
app/static/js/chat.js          chat assistant
app/static/js/wizard.js        candidate profile editors
app/static/js/studio.js        estimate studio (SSE, summary, what-if)
app/templates/layouts/         base.html (public), auth.html (sign-in pages)
app/templates/components/      macros.html (icons + components), chat.html
app/templates/pages/           public pages
app/templates/careers/         jobs, apply form, confirmation
app/templates/candidate/       candidate portal
app/templates/client/          client portal and estimate studio
app/templates/admin/           admin screens
app/templates/emails/          email layout and messages
app/services/estimator/pdf.py  estimate PDF layout
```
