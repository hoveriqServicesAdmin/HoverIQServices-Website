<?php

use PHPMailer\PHPMailer\PHPMailer;
use PHPMailer\PHPMailer\SMTP;

require('./vendor/autoload.php');
require 'mailingvariables.php';

/**
 * Send a website notification e-mail through the configured SMTP server.
 *
 * @param string      $mail_reciever_email Recipient address. Pass "" to use the
 *                                         official inbox from mailingvariables.php.
 * @param string      $mail_reciever_name  Recipient display name.
 * @param string      $mail_msg            HTML message body.
 * @param string|bool $attachment          Optional path to a file to attach.
 * @param string      $subject             Optional custom subject line.
 * @param string      $reply_to            Optional Reply-To address (the visitor's
 *                                         e-mail) so staff can reply directly.
 *
 * @return bool True on success, false on failure.
 */
function mailfunction($mail_reciever_email, $mail_reciever_name, $mail_msg, $attachment = false, $subject = 'Someone Contacted You!', $reply_to = ''){

    // Fall back to the official company inbox when no recipient is supplied.
    if (empty($mail_reciever_email)) {
        $mail_reciever_email = $GLOBALS['mail_receiver_email'];
        $mail_reciever_name  = $GLOBALS['mail_receiver_name'];
    }

    $mail = new PHPMailer(true);

    try {
        $mail->isSMTP();

        //$mail->SMTPDebug = SMTP::DEBUG_SERVER;

        $mail->Host       = $GLOBALS['mail_host'];
        $mail->Port       = $GLOBALS['mail_port'];
        $mail->SMTPSecure = PHPMailer::ENCRYPTION_STARTTLS;
        $mail->SMTPAuth   = true;
        $mail->Username   = $GLOBALS['mail_sender_email'];
        $mail->Password   = $GLOBALS['mail_sender_password'];

        $mail->setFrom($GLOBALS['mail_sender_email'], $GLOBALS['mail_sender_name']);
        $mail->addAddress($mail_reciever_email, $mail_reciever_name);

        // Let staff hit "Reply" and answer the visitor directly.
        if (!empty($reply_to)) {
            $mail->addReplyTo($reply_to);
        }

        $mail->Subject = $subject;
        $mail->isHTML(true);
        $mail->msgHTML($mail_msg);
        $mail->AltBody = strip_tags(str_replace(['</li>', '<br>'], "\n", $mail_msg));

        if ($attachment !== false) {
            $mail->addAttachment($attachment);
        }

        return $mail->send();
    } catch (\Throwable $e) {
        // Surface the reason in server logs without exposing it to the visitor.
        error_log('Mail send failed: ' . $e->getMessage());
        return false;
    }
}
?>
