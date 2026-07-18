# Functional Specification

## 1. Purpose

The HoverIQ Services website is the public-facing marketing and lead-generation
site for **HoverIQ Services PVT LTD**. It presents the company's offerings,
showcases products, and provides two ways for people to engage:

1. **Contact us** — prospective clients send an enquiry.
2. **Careers / Apply** — job-seekers submit an application with a resume.

Both flows deliver a formatted e-mail to the company's official inbox.

## 2. Scope

| In scope | Out of scope |
|----------|--------------|
| Company overview (vision, mission) | User accounts / authentication |
| Services & Projects showcase | E-commerce / payments |
| Contact enquiry form → e-mail | CMS / database persistence |
| Careers application form (+ resume) → e-mail | Applicant tracking dashboard |
| Newsletter *subscribe* field (visual only) | Live newsletter backend |

## 3. Pages & Features

### 3.1 Home (`index.html`)
- **Sticky navigation** that becomes solid navy on scroll; collapses to a
  hamburger menu on small screens.
- **Hero** — headline, sub-headline, and two calls to action
  ("Explore Services", "Get in Touch").
- **About us** — Vision and Mission presented as cards.
- **Our Services** — six service cards: FMCG Solutions, Retail Management,
  Dairy Management, DevOps Pipelines, Data Analytics, Data Engineering.
- **Counters** — animated statistics (working hours, completed projects,
  happy clients, team size).
- **Our Projects** — three flagship products (FMCGenius, DairyFlow, CloudPipe).
- **Call-to-action band** — "Ready to Transform Your Business?".
- **Contact** — Google-Maps embed alongside the contact form.
- **Footer** — quick links, contact details, social links, newsletter field.
- **Back-to-top** button.

### 3.2 Careers (`careers.html`)
- Same navigation and footer as Home.
- "We are Hiring" hero.
- **Application form** capturing: name, phone, e-mail, role (Data Engineer,
  Data Analyst, Full Stack Developer, Azure Cloud Engineer, DevOps Engineer),
  years of experience, free-text details, and a **resume upload**
  (`.pdf`, `.doc`, `.docx`).

### 3.3 Form result pages (rendered by PHP)
- A branded confirmation/error page is shown after submitting either form,
  with a link back to the site.

## 4. Functional Requirements

| ID | Requirement |
|----|-------------|
| FR-1 | The Contact form shall require name, e-mail and message. |
| FR-2 | The Careers form shall require name, e-mail, role and a resume file. |
| FR-3 | E-mail addresses shall be validated on both client and server. |
| FR-4 | Resume uploads shall be limited to PDF/DOC/DOCX and ≤ 5 MB. |
| FR-5 | All submissions shall be e-mailed to the **configured official inbox** (`businessops@hoveriq.co.in` by default). |
| FR-6 | Submitters' e-mail shall be set as **Reply-To** so staff can reply directly. |
| FR-7 | The user shall see a clear success or error message after submitting. |
| FR-8 | The site shall be fully responsive across desktop, tablet and mobile. |

## 5. Non-Functional Requirements

- **Performance:** first paint should be fast; assets are lightweight and mostly
  CDN-hosted.
- **Accessibility:** semantic headings, alt text, keyboard-focusable controls,
  visible focus states on form fields.
- **Security:** server-side validation, output escaping in e-mail bodies,
  restricted upload types, credentials kept out of source control (env vars).
- **Maintainability:** a single configuration file controls the recipient inbox
  and SMTP settings.

## 6. Configuration-driven behaviour

The **official recipient e-mail** is defined once in
[`mailing/mailingvariables.php`](../mailing/mailingvariables.php)
(`$mail_receiver_email`). Changing it there reroutes **all** site e-mail — no
code changes required.
