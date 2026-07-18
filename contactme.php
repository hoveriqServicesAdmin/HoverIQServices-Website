<?php
/**
 * Contact-us form handler.
 * Receives the enquiry, validates it and e-mails it to the official inbox
 * configured in mailing/mailingvariables.php.
 */
require("./mailing/mailfunction.php");
require("./mailing/statuspage.php");

// Only accept POST submissions.
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    render_status(false, 'Invalid request', 'Please submit the contact form from the website.');
}

// Collect and trim input.
$name    = trim($_POST["name"]    ?? '');
$phone   = trim($_POST['phone']   ?? '');
$email   = trim($_POST["email"]   ?? '');
$message = trim($_POST["message"] ?? '');

// Server-side validation (never trust the browser alone).
if ($name === '' || $email === '' || $message === '') {
    render_status(false, 'Missing details', 'Please fill in your name, e-mail and message before submitting.');
}
if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
    render_status(false, 'Invalid e-mail', 'The e-mail address you entered does not look valid. Please check and try again.');
}

// Escape everything that goes into the HTML e-mail body.
$e = fn($v) => htmlspecialchars($v, ENT_QUOTES, 'UTF-8');
$body = "<h2>New contact enquiry</h2>
<ul>
  <li><strong>Name:</strong> {$e($name)}</li>
  <li><strong>Phone:</strong> {$e($phone)}</li>
  <li><strong>Email:</strong> {$e($email)}</li>
  <li><strong>Message:</strong> {$e($message)}</li>
</ul>";

// "" => deliver to the official inbox from the config file.
$status = mailfunction("", "", $body, false, "New contact enquiry from {$name}", $email);

if ($status) {
    render_status(true, 'Thank you!', "Thanks for reaching out, {$e($name)}. Our team will get back to you shortly.", 'index.html#contact');
} else {
    render_status(false, 'Something went wrong', 'We could not send your message right now. Please try again later or e-mail us directly at businessops@hoveriq.co.in.', 'index.html#contact');
}
?>
