"""Outgoing email for job applications.

The application email is sent through the user's configured SMTP mailbox. This
keeps the feature provider-neutral and avoids putting a third-party API key in
the browser. Only the final PDFs and the cover-letter text are attached; no CV
content is written to logs.
"""

from __future__ import annotations

import re
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from app.config import Settings
from app.core import errors
from app.logging import get_logger

logger = get_logger("email")

_ADDRESS_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HEADER_RE = re.compile(r"[\r\n]+")


@dataclass(slots=True)
class Attachment:
    filename: str
    content: bytes
    mime_type: str = "application/pdf"


def normalize_address(value: str) -> str:
    """Return a bare, validated address; reject header-injection attempts."""
    address = (value or "").strip()
    if _HEADER_RE.search(address):
        raise errors.bad_request("L'indirizzo email contiene caratteri non validi.")
    _name, parsed = parseaddr(address)
    candidate = (parsed or address).strip()
    if len(candidate) > 320 or not _ADDRESS_RE.match(candidate):
        raise errors.bad_request("Inserisci un indirizzo email valido.")
    return candidate


def build_message(
    *,
    settings: Settings,
    to_email: str,
    subject: str,
    body: str,
    attachments: list[Attachment] | None = None,
) -> EmailMessage:
    sender = normalize_address(settings.mail_from or settings.smtp_username)
    message = EmailMessage()
    message["From"] = formataddr((settings.mail_from_name or "ApplyMe", sender))
    message["To"] = normalize_address(to_email)
    message["Subject"] = _HEADER_RE.sub(" ", subject).strip()[:200] or "Candidatura"
    message.set_content(body or "")
    for attachment in attachments or []:
        maintype, _, subtype = attachment.mime_type.partition("/")
        message.add_attachment(
            attachment.content,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=_safe_filename(attachment.filename),
        )
    return message


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "", (value or "").replace("\\", "/").rsplit("/", 1)[-1])
    cleaned = cleaned.strip(" .")[:120]
    return cleaned or "allegato.pdf"


def send_email(
    *,
    settings: Settings,
    to_email: str,
    subject: str,
    body: str,
    attachments: list[Attachment] | None = None,
) -> None:
    if not settings.email_configured:
        raise errors.ApiError(
            503,
            "email_not_configured",
            "L'invio email non è configurato. Imposta SMTP_HOST e MAIL_FROM.",
        )
    message = build_message(
        settings=settings,
        to_email=to_email,
        subject=subject,
        body=body,
        attachments=attachments,
    )
    security = (settings.smtp_security or "starttls").lower()
    try:
        if security == "ssl":
            server: smtplib.SMTP = smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
                context=ssl.create_default_context(),
            )
        else:
            server = smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            )
        try:
            if security == "starttls":
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
        finally:
            try:
                server.quit()
            except Exception:  # noqa: BLE001 - closing must not mask a send error
                pass
    except errors.ApiError:
        raise
    except (OSError, smtplib.SMTPException) as exc:
        logger.warning("email_send_failed", extra={"reason": exc.__class__.__name__})
        raise errors.ApiError(
            502,
            "email_send_failed",
            "Non è stato possibile inviare l'email. Controlla la configurazione SMTP e riprova.",
        ) from exc
    logger.info("email_sent", extra={"attachments": len(attachments or [])})
