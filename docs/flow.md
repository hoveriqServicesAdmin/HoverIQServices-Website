# Application & Data Flow

This document describes how information moves through the site — from a visitor
loading a page to an enquiry landing in the company inbox.

## 1. Page-load flow

```mermaid
flowchart LR
    A[Visitor] -->|GET /index.html| B[Static host]
    B --> C[index.html]
    C --> D[css/style.css]
    C --> E[js/main.js + jQuery]
    C --> F[CDN: Fonts, FontAwesome, Ionicons, Bootstrap grid]
    C --> G[lib/* carousels, easing, counterup]
    D & E & F & G --> H[Rendered, interactive page]
```

No server-side rendering is involved for page loads — the HTML is static and the
browser assembles styles/scripts.

## 2. Contact-us submission flow

```mermaid
sequenceDiagram
    participant U as Visitor
    participant B as Browser (index.html)
    participant P as contactme.php
    participant M as mailfunction.php
    participant C as mailingvariables.php (config)
    participant S as SMTP server
    participant I as Official inbox

    U->>B: Fill Name, Phone, Email, Message
    B->>B: HTML5 validation (required, email, phone pattern)
    B->>P: POST form data
    P->>P: Verify POST, trim + validate, escape fields
    alt Invalid input
        P-->>U: Branded error page (statuspage.php)
    else Valid
        P->>M: mailfunction("", "", body, subject, replyTo=visitor)
        M->>C: Read SMTP + official recipient
        M->>S: Authenticated SMTP (STARTTLS) send
        S->>I: Deliver enquiry e-mail (Reply-To: visitor)
        M-->>P: true / false
        P-->>U: Branded success or error page
    end
```

## 3. Careers application flow

```mermaid
sequenceDiagram
    participant U as Applicant
    participant B as Browser (careers.html)
    participant P as careers.php
    participant D as tmp-uploads/ (disk)
    participant M as mailfunction.php
    participant S as SMTP server
    participant I as Official inbox

    U->>B: Fill details + choose role + attach resume
    B->>P: POST (multipart/form-data)
    P->>P: Validate fields + e-mail
    P->>P: Validate resume (pdf/doc/docx, ≤ 5 MB)
    alt Invalid
        P-->>U: Branded error page
    else Valid
        P->>D: move_uploaded_file → sanitized unique name
        P->>M: mailfunction("", "", body, resume, subject, replyTo=applicant)
        M->>S: SMTP send with attachment
        S->>I: Deliver application + resume
        M-->>P: result
        P->>D: unlink(resume)  %% delete after send
        P-->>U: Branded success or error page
    end
```

## 4. Configuration resolution

```mermaid
flowchart TD
    Start[Handler needs recipient] --> Env{Env var<br/>MAIL_RECEIVER_EMAIL set?}
    Env -- Yes --> UseEnv[Use env value]
    Env -- No --> UseDefault[Use businessops@hoveriq.co.in]
    UseEnv --> Send[PHPMailer addAddress]
    UseDefault --> Send
```

## 5. Data handled & retention

| Data | Where it goes | Retention |
|------|---------------|-----------|
| Name, phone, e-mail, message | E-mail body → inbox | As long as the inbox keeps it |
| Selected role, experience, details | E-mail body → inbox | Same |
| Resume file | Temp disk → e-mail attachment | **Deleted immediately after send** |
| SMTP credentials | Environment variables | Not persisted in code |

No cookies, analytics, or tracking are set by the site's own code.
