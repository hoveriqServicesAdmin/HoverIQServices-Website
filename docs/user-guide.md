# User Guide

This guide is for **website visitors** and **content owners** (non-developers who
maintain the site's wording and contact details).

---

## Part A — For visitors

### Navigating the site
- Use the top navigation bar: **Home, About Us, Services, Projects, Team,
  Career, Contact**.
- On phones/tablets, tap the **☰ menu** icon to open navigation.
- The **↑ button** (bottom-right) returns you to the top of the page.

### Sending an enquiry (Contact us)
1. Scroll to **Contact** (or click **Contact** / **Get in Touch**).
2. Fill in **Name**, **Contact number** (10 digits), **Email**, and your
   **Message**.
3. Click **Submit**.
4. You'll see a **"Thank you!"** confirmation. The HoverIQ team receives your
   message by e-mail and can reply directly to the address you entered.

### Applying for a job (Careers)
1. Open the **Career** page.
2. Fill in your **Name**, **Contact number**, **Email**.
3. Select the **role** you're applying for.
4. Enter **Years of Experience** and any **Other Details**.
5. **Upload your resume** — PDF, DOC or DOCX, up to 5 MB.
6. Click **Submit**. A confirmation page appears when your application is sent.

### If you see an error
- Check that required fields are filled and your e-mail looks correct.
- For resumes, ensure the file is a PDF/DOC/DOCX under 5 MB.
- If problems persist, e-mail **businessops@hoveriq.co.in** directly.

---

## Part B — For content owners

You can safely change wording and contact details without touching code logic.

### Change the company e-mail that receives enquiries
Open [`mailing/mailingvariables.php`](../mailing/mailingvariables.php) and edit:

```php
$mail_receiver_email = getenv('MAIL_RECEIVER_EMAIL') ?: "businessops@hoveriq.co.in";
```
Replace the address in quotes. This one change reroutes **all** contact and
careers e-mail. (In production, prefer setting the `MAIL_RECEIVER_EMAIL`
environment variable — see the [DevOps Guide](devops-guide.md).)

### Update the address / phone shown in the footer
Edit the **Contact Us** block near the bottom of both
[`index.html`](../index.html) and [`careers.html`](../careers.html):

```html
<strong>Phone:</strong> +91-702-8852-151/+91-204-6516-773<br>
<strong>Email:</strong> businessops@hoveriq.co.in<br>
```

### Edit headline / services / project text
- Hero text: the `<section id="home" class="home">` block in `index.html`.
- Services: the six `.item` cards under **Our Services**.
- Projects: the three `.item` cards under **Our Projects**.
- Just change the text inside the tags; leave the tags and `class` names intact.

### Add or change the roles on the Careers form
In [`careers.html`](../careers.html), each role is a `<label class="radio">`
block. Keep the **`value`** and the visible text **the same** so the e-mail
reports the correct role:

```html
<label class="radio">
  <input type="radio" name="status" value="Data Engineer">
  <span class="checkmark"></span>
  Data Engineer
</label>
```

### Tips
- Don't remove `class` or `id` attributes — the styling and scripts rely on them.
- After editing, refresh the page in your browser to confirm it still looks right.
- Keep a backup (or use Git) before large edits.
