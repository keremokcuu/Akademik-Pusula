"""E-posta gönderimi. SMTP_HOST tanımlıysa SMTP ile gönderir; değilse konsola yazar (geliştirme)."""

import smtplib
from email.message import EmailMessage

from flask import current_app


def send(to, subject, body, headers=None):
    cfg = current_app.config
    outbox = current_app.extensions.setdefault("outbox", [])  # testler buradan okur
    outbox.append({"to": to, "subject": subject, "body": body})
    if not cfg.get("SMTP_HOST"):
        current_app.logger.warning("E-POSTA (SMTP ayarlı değil, gönderilmedi) -> %s | %s\n%s", to, subject, body)
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg["MAIL_FROM"], to, subject
    for k, v in (headers or {}).items():
        msg[k] = v
    msg.set_content(body)
    with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=20) as s:
        s.starttls()
        if cfg.get("SMTP_USER"):
            s.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
        s.send_message(msg)
    return True
