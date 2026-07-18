# HoverIQ Services — Documentation

This folder contains the complete documentation set for the HoverIQ Services
marketing website (`hoveriq.co.in`).

| Document | Audience | Purpose |
|----------|----------|---------|
| [Functional Specification](functional-specification.md) | Product / Business | What the site does, page by page, and its requirements. |
| [Technical Design](technical-design.md) | Engineers / Architects | Technology stack, structure, components and design decisions. |
| [Application & Data Flow](flow.md) | Everyone | How a request/form submission moves through the system (diagrams). |
| [User Guide](user-guide.md) | Website visitors / Content owners | How to use and update the site content. |
| [Developer Guide](developer-guide.md) | Developers | How to set up, run, and extend the project locally. |
| [DevOps Guide](devops-guide.md) | DevOps / Deployers | Start-up commands, environment config and deployment. |
| [PHP on Windows](php-installation-windows.md) | Windows developers | Installing PHP locally to run the forms on Windows. |

## The one-paragraph summary

HoverIQ Services is a **static, multi-page marketing website** (HTML + CSS +
jQuery) with a small **PHP back end** (PHPMailer over SMTP) that powers two
forms — **Contact us** and **Careers/Apply**. The static pages can be hosted
anywhere (GitHub Pages via the `CNAME` file); the two `*.php` handlers require a
**PHP-capable host** to actually send e-mail. All outbound mail is routed to the
official inbox configured in [`mailing/mailingvariables.php`](../mailing/mailingvariables.php).

> ⚠️ **Stack note:** Despite occasional references to "Python/Flask/Django",
> this project contains **no Python code**. It is HTML/CSS/JS on the front end
> and PHP on the back end. See [Technical Design](technical-design.md).
