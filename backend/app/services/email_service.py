"""Outgoing email over SMTP, always encrypted. Off until SMTP_HOST and SMTP_FROM are set."""
import smtplib
import ssl
from email import policy
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from app.core.config import get_settings

settings = get_settings()
WHOLE_LINKS = policy.SMTP.clone(max_line_length=900)  # the usual 78 cuts long links into pieces, which breaks them in headers


def enabled() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM)


def send(to: str, subject: str, body: str, stop_link: str | None = None) -> None:
    message = EmailMessage(policy=WHOLE_LINKS)
    message["From"], message["To"], message["Subject"] = settings.SMTP_FROM, to, subject
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid(domain=parseaddr(settings.SMTP_FROM)[1].rpartition("@")[2] or "localhost")
    message["Auto-Submitted"] = "auto-generated"  # asks mail programs not to send an "out of office" reply
    if stop_link:
        message["List-Unsubscribe"] = f"<{stop_link}>"
    message.set_content(body)
    context = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=context)
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
        server.starttls(context=context)  # fails, and sends nothing, if the server has no encryption
    with server:
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(message)
