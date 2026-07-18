<?php
/**
 * -----------------------------------------------------------------------------
 * HoverIQ Services – Mail configuration
 * -----------------------------------------------------------------------------
 * Central configuration for every outbound e-mail sent by the website
 * (Contact-us form and Careers/apply form).
 *
 * SECURITY NOTE
 *   Do NOT commit real SMTP credentials to source control. In production,
 *   provide the sender credentials through environment variables
 *   (MAIL_SENDER_EMAIL / MAIL_SENDER_PASSWORD). The values below are only
 *   used as a fallback for local development.
 *
 *   For Gmail SMTP you must use a Google "App Password", not the account
 *   password. See docs/devops-guide.md for setup instructions.
 * -----------------------------------------------------------------------------
 */

/* ---- SMTP server (how we send) --------------------------------------- */
$mail_host = getenv('MAIL_HOST') ?: "smtp.gmail.com";
$mail_port = getenv('MAIL_PORT') ?: "587";

/* ---- Sender mailbox (the account that authenticates with the SMTP) --- */
$mail_sender_email    = getenv('MAIL_SENDER_EMAIL')    ?: "";   // e.g. notifications@hoveriq.co.in
$mail_sender_password = getenv('MAIL_SENDER_PASSWORD') ?: "";   // SMTP / Gmail app password
$mail_sender_name     = getenv('MAIL_SENDER_NAME')     ?: "HoverIQ Website";

/* ---- Official recipient (who receives the enquiries) ----------------- *
 * This is the company inbox that Contact-us and Careers submissions are
 * delivered to. Change it here in one place to reroute all site e-mail.   */
$mail_receiver_email = getenv('MAIL_RECEIVER_EMAIL') ?: "businessops@hoveriq.co.in";
$mail_receiver_name  = getenv('MAIL_RECEIVER_NAME')  ?: "HoverIQ Services";
?>
