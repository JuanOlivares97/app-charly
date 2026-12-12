import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("mailer")


def send_mail(to: str, subject: str, text: str) -> bool:
    """Correo por SMTP (Google Workspace). Sin SMTP configurado, lo deja en el log (desarrollo)."""
    s = get_settings()
    if not s.smtp_host or not s.smtp_password:
        log.warning("SMTP sin configurar. Correo a %s: %s\n%s", to, subject, text)
        return False
    msg = EmailMessage()
    msg["From"] = s.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(s.smtp_user, s.smtp_password)
        smtp.send_message(msg)
    return True
