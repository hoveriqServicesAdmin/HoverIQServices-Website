<?php
/**
 * Careers / job-application form handler.
 * Validates the application, stores the uploaded resume safely and e-mails
 * the details (with the resume attached) to the official inbox.
 */
require("./mailing/mailfunction.php");
require("./mailing/statuspage.php");

// Only accept POST submissions.
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    render_status(false, 'Invalid request', 'Please submit the application from the Careers page.', 'careers.html');
}

// Collect and trim input.
$name        = trim($_POST["name"]      ?? '');
$phone       = trim($_POST['phone']     ?? '');
$email       = trim($_POST["email"]     ?? '');
$applyfor    = trim($_POST["status"]    ?? '');
$experience  = trim($_POST["experience"]?? '');
$details     = trim($_POST["details"]   ?? '');

// Server-side validation.
if ($name === '' || $email === '' || $applyfor === '') {
    render_status(false, 'Missing details', 'Please fill in your name, e-mail and the role you are applying for.', 'careers.html');
}
if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
    render_status(false, 'Invalid e-mail', 'The e-mail address you entered does not look valid. Please check and try again.', 'careers.html');
}

// Validate the uploaded resume.
if (!isset($_FILES["fileToUpload"]) || $_FILES["fileToUpload"]["error"] !== UPLOAD_ERR_OK) {
    render_status(false, 'Resume required', 'Please attach your resume (PDF or Word document).', 'careers.html');
}

$allowed  = ['pdf' => 'application/pdf',
             'doc' => 'application/msword',
             'docx'=> 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
$ext      = strtolower(pathinfo($_FILES["fileToUpload"]["name"], PATHINFO_EXTENSION));
$tempfile = $_FILES["fileToUpload"]["tmp_name"];

if (!array_key_exists($ext, $allowed)) {
    render_status(false, 'Unsupported file', 'Please upload your resume as a PDF, DOC or DOCX file.', 'careers.html');
}
if ($_FILES["fileToUpload"]["size"] > 5 * 1024 * 1024) { // 5 MB cap
    render_status(false, 'File too large', 'Your resume exceeds the 5 MB limit. Please upload a smaller file.', 'careers.html');
}

// Move the upload into a private folder with a safe, unique name.
$uploadDir = __DIR__ . "/tmp-uploads";
if (!is_dir($uploadDir)) {
    mkdir($uploadDir, 0755, true);
}
$safeName = preg_replace('/[^A-Za-z0-9_-]/', '_', $name);
$storedFile = $uploadDir . "/" . $safeName . "_" . time() . "." . $ext;

if (!move_uploaded_file($tempfile, $storedFile)) {
    render_status(false, 'Upload failed', 'We could not process your resume. Please try again.', 'careers.html');
}

// Build the notification e-mail.
$e = fn($v) => htmlspecialchars($v, ENT_QUOTES, 'UTF-8');
$body = "<h2>New job application</h2>
<ul>
  <li><strong>Name:</strong> {$e($name)}</li>
  <li><strong>Phone:</strong> {$e($phone)}</li>
  <li><strong>Email:</strong> {$e($email)}</li>
  <li><strong>Applying for:</strong> {$e($applyfor)}</li>
  <li><strong>Experience:</strong> {$e($experience)} yrs.</li>
  <li><strong>Details:</strong> {$e($details)}</li>
  <li><strong>Resume:</strong> attached</li>
</ul>";

// "" => deliver to the official inbox from the config file.
$status = mailfunction("", "", $body, $storedFile, "New job application: {$applyfor} — {$name}", $email);

// Clean up the stored resume after the mail attempt.
if (is_file($storedFile)) {
    unlink($storedFile);
}

if ($status) {
    render_status(true, 'Application received!', "Thanks for applying, {$e($name)}. Our hiring team will review your profile and get in touch.", 'careers.html');
} else {
    render_status(false, 'Something went wrong', 'We could not submit your application right now. Please try again later or e-mail us at businessops@hoveriq.co.in.', 'careers.html');
}
?>
