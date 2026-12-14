# HoverIQ website: user guide

This guide explains how each kind of user works with the website: visitors, candidates, client companies, and HoverIQ staff in the admin. No technical knowledge is needed except where noted.

Contents

1. Who uses what
2. Visitors: the public website and chat assistant
3. Candidates: profiles, applying and tracking
4. Clients: portal, demos and the estimate studio
5. Admin basics: signing in, roles, navigation
6. Editing website content
7. Business desk: leads, estimates and replies
8. Recruitment: jobs, recommendations and salary fit
9. Estimation settings: rate card, teams, rules, tax, currency
10. Chat assistant settings and FAQs
11. Email templates
12. Site settings reference
13. Privacy and data requests
14. First-week launch checklist
15. FAQ for staff

---

## 1. Who uses what

| User | Where | Main tasks |
| --- | --- | --- |
| Visitor | Public site | Read about HoverIQ, explore products and services, chat, send enquiries, apply for jobs |
| Candidate | `/careers/me` | Build a private profile, apply with one click, track applications, manage their data |
| Client user | `/clients` | Explore gated product content, book demos, ask questions, generate and download estimates |
| HoverIQ staff | `/admin` | Edit content, handle leads, review estimates, recruit, configure the system |

Every enquiry, chat hand-off, demo request, application (with the CV) and estimate (with the PDF) is emailed to **businessops@hoveriq.co.in** and appears in the admin's **Business desk**.

## 2. Visitors

**Navigation.** The top menu has About, Products, Services, Careers and Contact. Products and Services open a large menu with every item and a featured tile. On phones, the menu icon opens a full-screen menu.

**Contacting HoverIQ.**
- The **Contact** page, the form at the bottom of the home page, the demo form on each product page and the enquiry form on each service page all create an enquiry.
- The visitor sees a reference number (for example `ENQ-2026-482913`) and receives a confirmation email.

**Chat assistant ("Ask HoverIQ").** The blue bubble at the bottom right of every page:
1. Greets the visitor and offers quick buttons (Products, Services, Careers, Pricing & demo, Contact).
2. Answers questions instantly from the FAQ list, with a link to the relevant page and "Was this helpful?" buttons.
3. If it is not confident, or the visitor clicks **Talk to a human**, it asks for name, email, phone, company and the question, then sends an enquiry (including the chat transcript) to businessops.

On product and service pages, a one-time tip appears after 20 seconds ("Questions about Patholab? Ask me.").

## 3. Candidates

### Applying without an account
Open **Careers**, filter by department, location or work mode, open a job, click **Apply now**, fill in the form, attach a CV (PDF, DOC or DOCX, up to 5 MB) and submit. The candidate gets a reference number and a confirmation email; HR gets the application with the CV attached.

No suitable job? **Send us your CV** (general application) at the bottom of the Careers page.

### Creating a profile
1. **Careers → Create your profile** (name, email, password of at least 10 characters with letters and numbers).
2. **Resume.** Upload a CV. The system reads it and pre-fills phone, LinkedIn, skills and work history. Nothing is used until the candidate reviews it.
3. **Basics.** Name, headline, phone, location, links, summary.
4. **Skills.** Type a skill and pick from the list (so "PySpark" matches jobs correctly); set proficiency and years.
5. **Experience.** Roles with start and end months (total experience is calculated from these), education and certifications.
6. **Preferences.** Current CTC, minimum acceptable and target CTC (lakh per annum), whether negotiable, notice period, work mode, preferred locations, relocation, and whether to stay in the talent pool.

Salary details and the profile are visible **only** to HoverIQ admins and hiring managers.

### The candidate dashboard
- **Profile completeness** with links to each step.
- **Recommended for you**: open jobs that match the profile, with a match percentage.
- **Apply with one click** on any job page while signed in (uses the saved profile and CV).
- **My applications** with status (New, Shortlisted, Interview, Offer, Hired, Rejected, Withdrawn) and a Withdraw button.
- **Privacy**: download all my data (JSON) or delete the profile permanently.

## 4. Clients

### Account
**Client login → Create a client account**: company, industry, country and state (used for GST), optional GSTIN, contact details and password. If HoverIQ turns on approval (`CLIENT_APPROVAL_REQUIRED`), Sales approves the company before estimates unlock.

### Client portal
- **Explore products**: each product has a resources page with a walkthrough video (when configured), detailed features, brochure and key facts.
- **Request a demo**: choose products, a preferred date and time (IST) and attendees, and describe the focus. The client can download a calendar hold (.ics). HoverIQ confirms the final time by email.
- **Ask a question**: goes to businessops and appears under "Questions and replies" with its status.

### Estimate studio
1. **New estimate.** Give the project a name and describe what you need (bullet points work best), or upload a PDF, DOCX or TXT requirement document. Choose the product type and platforms. Optional: expected users, integrations, target launch, currency. **Use an example** fills in a sample.
2. **Generate estimate.** Watch it build live:
   - The status list shows each step with a spinner, then a tick.
   - Epics and user stories appear as they are written.
   - Sprint blocks light up as the plan is made; the amounts on the right count up.
3. **Summary.** When complete, the tabs show:
   - **Overview**: total, timeline, team and a cost split.
   - **Backlog**: every epic and story with points and acceptance criteria. Untick a story to see the estimate without it.
   - **Delivery plan**: a sprint-by-sprint timeline (two-week sprints, at most six stories each, plus a set-up sprint and a hardening/go-live sprint).
   - **Cost breakdown**: resourcing, contingency, development cost, maintenance, GST and total, each with how it was calculated; cost by epic; suggested payment milestones.
   - **Assumptions**: what the client must provide (infrastructure is always provided and paid for by the client), risks and open questions.
4. **What if.** Change maintenance years (0 to 3), team size (1 or 2 squads; two is faster and costs more per sprint) or currency, or untick stories; the numbers update instantly. **Save as new version** keeps a new numbered version with its own PDF.
5. **Export PDF**, **Email me** or **Request formal proposal**.

If the AI service is unavailable, a rule-based engine produces the estimate and a HoverIQ analyst reviews it. Estimates are indicative, valid for 30 days, and confirmed after a discovery workshop.

## 5. Admin basics

**Sign in** at `/admin` with your email and password. The first administrator is created at installation (ask your DevOps contact for the initial password and change it immediately: **Settings → Admin users → your account → Set new password**).

### Roles

| Role | Can use |
| --- | --- |
| Super admin | Everything, including admin users and site settings |
| Content editor | Content, Products, Services, Company (people, offices), FAQs, Pages, Media, Email templates |
| HR | Recruitment, Applications, Candidates, Job openings, Skills, Match weights, Salary bands |
| Hiring manager | Recruitment and Applications for their own jobs or department; notes and decisions |
| Sales / Business ops | Business desk (all leads, replies, statuses), Client companies and users, Enquiries, Demo requests, FAQs |
| Key people (CEO, CTO, CFO) | Dashboard, Business desk (read and comment), every estimate and PDF, Rate card and Tax rules (view and edit), Audit log |
| Delivery analyst | Estimates (review, approve, re-issue), Rate card, Team templates, Estimation rules, Standard epics, Claude prompts |

Create users in **Settings → Admin users → Add new**: name, email, role, department (used to scope hiring managers), active, and a password.

### Navigation
- **Dashboard**: leads this week, open estimate pipeline, estimate-to-won rate, leads past the 24-hour reply target, recent activity, top requested products, hiring numbers.
- **Business desk**, **Recruitment**, **Applications**.
- **Data** groups: every editable table (Content, Products, Services, Company, Chat, Recruitment, Business desk, Estimation, Settings).
- The search bar finds leads by reference, company, contact or email, and candidates by name or headline.

Every table screen lists records with search and paging; **Add new** creates one; opening a record lets you edit, save or delete. Text fields ending in "html" accept simple formatting: `<p>`, `<strong>`, `<em>`, `<ul><li>`, `<a href="...">`, `<h3>`. Image fields have an **Upload** button.

## 6. Editing website content

| To change | Go to | Notes |
| --- | --- | --- |
| Home banner slides | Content → Hero slides | Headline, subline, image, two buttons, order, active |
| Home counters | Content → Home counters | Label, number, suffix |
| Text sections | Content → Content blocks | Identified by **page** + **key**, see below |
| Vision, mission, values, story | Content → Content blocks (page `about`) | keys `vision`, `values`, `story`, `hero` |
| Why HoverIQ (home) | Content blocks (page `home`) | keys `intro`, `why_intro`, `why`, `estimate_cta` |
| Careers hero and benefits | Content blocks (page `careers`) | keys `hero`, `benefit`, `culture_image` |
| Products | Products → Products | Name, slug (URL), industry, tagline, summary, description, images, accent colour, platforms, audience, integrations, brochure URL, walkthrough video URL (client portal), featured, order |
| Product features | Products → Product features | Title, text, icon, highlight (shown in the overview) |
| Services | Services → Services, Service capabilities | Icon name, summary, problem statement, tech stack (comma separated) |
| Leadership and key people | Company → People | Group `leadership` (executive row) or `key` (grouped by department). Featured = shown on the home page. Photo URL or upload; LinkedIn |
| Offices and map pins | Company → Offices | Address, phone, email, latitude/longitude (right-click a place in Google Maps to copy them), headquarters flag, photo |
| Case studies | Content → Case studies | Set **active** to publish; appears on the home page and the linked service page |
| Milestones timeline (About) | Content → Story milestones | Year, title, description |
| Privacy, terms, cookies | Content → Pages | Have them reviewed by legal counsel |
| Images | Content → Media library | Record alt text and licence for every image |

**Tips.** Keep the slug lowercase with hyphens (`patholab`); changing it changes the URL. Use 2400 px wide images for heroes. Set CTO/CFO names and photos in People when appointed (they show "To be announced" until then).

## 7. Business desk

Every enquiry, chat hand-off, demo request, estimate and job application becomes a **lead** with a reference, type, value (estimates), owner, status and a 24-hour reply target.

**Lead list.** Quick views: All, My open leads, Past SLA, Estimates above ₹25 lakh. Filters: search, type, status, owner, minimum value (lakh). **Export CSV** downloads the filtered list. Overdue new leads show a red age badge.

**Lead page.**
- Contact details and the original message, demo details, application details or requirement text.
- **Estimate versions and PDFs**: view (opens in the browser) or download every version.
- **Notes** for the team (internal only).
- **Status and owner** (Sales): New → Contacted → Demo / Discovery → Proposal sent → Won / Lost.
- **Reply by email**: sends from the website with your address as Reply-To and logs a note; a New lead becomes Contacted.
- **Company timeline**: all leads from the same client company.

**Estimate review (delivery analyst / sales).** Open an estimate from the lead or the email link:
- Rule-based estimates show "needs review". Check the backlog, then **Approve and send to client**, or adjust maintenance years and squads and **Re-issue as new version**.
- To change prices, update the Rate card or Team templates first, then re-issue.

Key people can read every lead and PDF and add notes, but not change status or owner.

## 8. Recruitment

### Posting a job
**Recruitment → New job** (or Data → Recruitment → Job openings):
- Title, slug, department, location, work mode, employment type, experience range.
- Summary, responsibilities, requirements, nice-to-have, benefits (HTML lists).
- **Budget**: minimum and maximum CTC (lakh per annum), currency, **stretch %** (how far above the maximum is still acceptable), **salary is hard filter** (yes = candidates whose minimum expectation is above budget plus stretch are excluded).
- Maximum notice period, relocation OK, hiring manager, open/close dates, status (draft, open, closed).
Then add **Job skills** (must or nice-to-have, minimum years) and optional **Job questions** (shown on the apply form). Jobs close automatically after the close date.

### Recommendations
Open a job in **Recruitment** to see candidates ranked by a 0–100 score:

| Component | Default weight | Meaning |
| --- | --- | --- |
| Skills | 35% | Must-have skills present with enough years (80%) plus nice-to-haves (20%); bonus for advanced proficiency |
| Experience | 20% | 100 inside the range; lower below it; slight drop above (over-qualified flag) |
| Salary fit | 20% | See below |
| Resume match | 15% | Text similarity between the job description and the candidate's resume and history |
| Location, notice | 10% | Location or remote match, relocation, notice period within the maximum |

**Salary fit** (B = budget, S = stretch, target and minimum from the candidate):

| Situation | Score | Label |
| --- | --- | --- |
| Target within budget | 100 | Within budget |
| Target below budget | 100 | Below band: check level fit |
| Minimum within budget, target above | 70–99 | Negotiable |
| Minimum above budget but within stretch | 40–69 | Above budget, within stretch |
| Minimum above budget + stretch | 0 (excluded if hard filter) | Out of budget |

Each card shows the score ring, the five bars, a **salary band bar** (green = budget, hatched = stretch, pins = candidate minimum and target, plus the hike asked over current CTC), matched (✓) and missing (✗) skills, and **Why this candidate**.

**Tabs and filters.** Recommended, Applicants, Not recommended (with the reason: out of budget, missing must-have skills, notice too long, location clash). Filter by minimum score, maximum notice and within budget. Tick up to three candidates and **Compare**.

**Candidate profile.** Full profile, resume download, compensation and availability, team notes and ratings. Actions: **Shortlist**, **Reject** (updates their application), **Invite to apply** (emails a talent-pool candidate a link to the job).

**Tuning.** Data → Recruitment → **Match weights** (the row without a job is the default; add a row with a job to override it), **Salary bands** (benchmarks by role and level), **Skills taxonomy** (add aliases like "py spark" so resumes match). Site setting `match.must_have_min_ratio` (default 0.5) sets the share of must-have skills needed to be recommended. Use **Recalculate all scores** after big changes (it also runs nightly).

Fairness: name, photo, gender, age and college are never used in scoring. Scores support people's decisions; they never make them.

### Applications
**Applications** lists every application with CTC, notice and CV; change status from the dropdown; filter by job and status; export CSV.

## 9. Estimation settings

| Setting | Where | What it controls |
| --- | --- | --- |
| Day rates | Estimation → Rate card | Day rate per role (INR). **Replace the sample rates with HoverIQ's real rates before launch.** |
| Team per project type | Estimation → Team templates | Roles and FTE per squad for `web`, `mobile`, `data`, `ai`. The studio picks the template from the client's product type |
| Sprint rules | Settings → Site settings `est.*` | `est.sprint_days` (10), `est.max_stories_per_sprint` (6), `est.max_story_points` (8, larger stories are split), `est.sprint0`, `est.hardening` |
| Contingency | `est.contingency_pct` (10), `est.contingency_rules_pct` (20) | Claude-assisted vs rule-based estimates |
| Maintenance | `est.maintenance_pct` (18) | % of development cost per year |
| Validity | `est.validity_days` (30) | Shown on the estimate and PDF |
| Show instantly | `est.show_instantly` (true) | false = rule-based estimates wait for analyst approval before the client receives them |
| High-value alert | `est.alert_value_inr` (2500000) | Extra email to businessops above this total |
| GST | Estimation → Tax rules + `company.state` + `est.lut_for_exports` | Same state as HoverIQ = CGST 9% + SGST 9%; other Indian state = IGST 18%; overseas = export rule (0% under a Letter of Undertaking). **Confirm with your chartered accountant.** |
| Currencies | Estimation → Currency rates | Rate to INR and symbol (USD, AED, EUR, GBP). Update periodically |
| Standard epics | Estimation → Standard epics | Stories added to every estimate (set-up/CI/CD in Sprint 0, UAT and go-live in the hardening sprint) |
| Fallback rules | Estimation → Estimation rules | `epic` rules group requirements by keywords; `complexity` rules add points (integrations +2; payments, real-time, AI, security, migration +3); `simple` rules subtract (simple view/list −1). Patterns are regular expressions |
| Claude prompt | Estimation → Claude prompts | The instructions Claude follows. Create a new version rather than editing in place; the highest active version is used |

Infrastructure is never priced: estimates always state that it is provided and paid for by the client.

## 10. Chat assistant settings and FAQs

- **FAQs** (Chat → FAQs): question, answer (HTML), **keywords** (comma separated; add the words people actually type), category, scope (`global`, `product:<slug>`, `service:<slug>`, `careers`), related link and label, order, active. Helpful and not-helpful counts show which answers need work.
- **Chat sessions / messages**: read transcripts. Messages marked unanswered are good candidates for new FAQs.
- Site settings: `chat.greeting`, `chat.quick_replies` (a JSON list), `chat.threshold` (0–1; raise it to hand over to people more often), `chat.business_hours`, `chat.handoff` (message shown before asking for details).

## 11. Email templates

The website sends these emails. Each has built-in wording; to change it, add a row in **Settings → Email templates** with the key below. Subject and body accept placeholders in double braces. The body is placed inside the branded email layout automatically.

| Key | Sent to | Placeholders |
| --- | --- | --- |
| `new_enquiry` | businessops | `e.ref_no`, `e.name`, `e.email`, `e.phone`, `e.company`, `e.interest`, `e.message`, `tag` |
| `enquiry_ack` | visitor | `e.*` |
| `new_application` | businessops (CV attached) | `a.full_name`, `a.email`, `a.phone`, `a.reference_no`, `a.expected_ctc`, `job_title` |
| `application_ack` | candidate | `a.*`, `job_title` |
| `new_demo` | businessops | `d.ref_no`, `d.products`, `d.preferred_date`, `d.preferred_slot`, `u.name`, `u.company.name` |
| `demo_ack` | client | `d.*`, `u.*` |
| `new_estimate` | businessops (PDF attached) | `est.ref_no`, `est.version`, `est.total_inr`, `est.sprints`, `est.weeks`, `est.company.name`, `lakh(...)` |
| `estimate_ack` | client (PDF attached) | `est.*`, `lakh(...)` |
| `invite_to_apply` | candidate | `c.full_name`, `j.title`, `j.slug`, `site_url` |

Example subject: `New application: {{ job_title }} – {{ a.full_name }}`.

**Email log** (Settings) shows every message with status: `sent`, `outbox` (no SMTP configured), `failed` (with the error; retried automatically up to three times).

## 12. Site settings reference

**Settings → Site settings** (super admin):

| Key | Default | Purpose |
| --- | --- | --- |
| `company.name`, `company.legal_name`, `company.tagline` | HoverIQ… | Shown in header, footer, emails, PDFs |
| `company.email`, `company.phone` | businessops@… | Footer and contact details |
| `company.state` | Maharashtra | GST registration state |
| `company.linkedin`, `company.x`, `company.youtube`, `company.instagram` | empty | Footer social links |
| `mail.businessops` | businessops@hoveriq.co.in | **Where all leads are emailed** |
| `chat.*` | see section 10 | Chat behaviour |
| `est.*` | see section 9 | Estimation |
| `careers.cv_retention_months` | 12 | Guest CVs deleted after this |
| `careers.hike_flag_pct` | 40 | Flag candidates asking for a larger hike |
| `leads.sla_hours` | 24 | Reply target for new leads |
| `match.must_have_min_ratio` | 0.5 | Must-have skill share needed for recommendation |

## 13. Privacy and data requests

- Candidates can download or delete their own data from their dashboard. Clients and visitors can email businessops.
- To delete a candidate on request: Data → Recruitment → Candidates → open → Delete (their applications are kept without the profile link).
- Guest CVs are deleted automatically after `careers.cv_retention_months`.
- Every view of candidate profiles, CVs and estimate PDFs is recorded in **Settings → Audit log** (who, what, when, IP).
- Do not export candidate data to personal devices; use the CSV exports only for work.

## 14. First-week launch checklist

- [ ] Change the initial admin password; create accounts for each person with the right role.
- [ ] Replace the sample **rate card** and confirm team templates, maintenance %, contingency %.
- [ ] Confirm GST treatment and `company.state` with your chartered accountant; set `est.lut_for_exports`.
- [ ] Review all product and service copy (it was drafted from the brief), especially OTTF's positioning.
- [ ] Add CTO and CFO names, bios and photos; upload professional portraits for all leaders.
- [ ] Enter the full office address, phone and exact coordinates.
- [ ] Replace the sample job openings with real ones (or close them).
- [ ] Review the FAQs, privacy notice, terms and cookie policy.
- [ ] Upload your own photography where possible.
- [ ] Send a test enquiry, application and estimate; confirm all arrive at businessops.
- [ ] Add social links in Site settings.

## 15. FAQ for staff

**A client says the estimate is too high.** Open it in the admin, check the story points and team, then re-issue with adjusted options, or ask the client to untick optional stories and save a new version.

**The chat gives a wrong answer.** Find the FAQ in Chat → FAQs, fix the answer or keywords, or lower its priority by editing keywords. Check Chat messages for the exact wording visitors use.

**A candidate isn't showing for a job.** Check the Not recommended tab for the reason; check the candidate has added the job's must-have skills (with enough years) and is in the talent pool; click Recalculate.

**How do I take a job offline?** Set its status to `closed` (or set a close date).

**How do I change where leads are emailed?** Settings → Site settings → `mail.businessops`.

**Why did an estimate use the rule-based engine?** The AI service was unavailable or not configured. The estimate is flagged for review; approve or re-issue it.
