<?php
/**
 * Shared helper: renders a small, branded status page for form submissions
 * and terminates the request. Used by contactme.php and careers.php.
 */
if (!function_exists('render_status')) {
    function render_status($ok, $title, $message, $back = 'index.html') {
        $accent = $ok ? '#00bfff' : '#e74c3c';
        $icon   = $ok ? '&#10003;' : '&#33;';
        http_response_code($ok ? 200 : 400);
        echo <<<HTML
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>$title &middot; HoverIQ Services</title>
<link rel="icon" href="./images/logo.PNG">
<style>
  *{margin:0;padding:0;box-sizing:border-box;font-family:'Poppins',system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
  body{min-height:100vh;display:grid;place-items:center;background:linear-gradient(135deg,#002e5f,#004a94);padding:24px}
  .card{background:#fff;max-width:460px;width:100%;border-radius:20px;padding:48px 36px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.25)}
  .badge{width:76px;height:76px;border-radius:50%;display:grid;place-items:center;margin:0 auto 24px;font-size:38px;color:#fff;background:$accent}
  h1{color:#002e5f;font-size:24px;margin-bottom:12px}
  p{color:#555;font-size:16px;line-height:1.6;margin-bottom:28px}
  a{display:inline-block;background:#002e5f;color:#fff;text-decoration:none;padding:12px 28px;border-radius:50px;font-size:15px;transition:.25s}
  a:hover{background:#00bfff;transform:translateY(-2px)}
</style>
</head>
<body>
  <div class="card">
    <div class="badge">$icon</div>
    <h1>$title</h1>
    <p>$message</p>
    <a href="$back">Back to website</a>
  </div>
</body>
</html>
HTML;
        exit;
    }
}
?>
