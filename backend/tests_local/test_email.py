"""SMTP email helper: message shape, attachments and safe failures."""

from __future__ import annotations

import smtplib

import pytest
from helpers import build_settings

from app.core import errors
from app.integrations.email import Attachment, normalize_address, send_email


class FakeSMTP:
    instances: list[FakeSMTP] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.started_tls = False
        self.login_args: tuple[str, str] | None = None
        self.message = None
        FakeSMTP.instances.append(self)

    def starttls(self, *, context) -> None:  # noqa: ANN001 - stdlib-shaped double
        self.started_tls = True

    def login(self, username: str, password: str) -> None:
        self.login_args = (username, password)

    def send_message(self, message) -> None:  # noqa: ANN001
        self.message = message

    def quit(self) -> None:
        return None


def test_send_email_builds_attachments_and_logs_in(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    settings = build_settings(
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_username="me@example.test",
        smtp_password="secret",
        smtp_security="starttls",
        mail_from="me@example.test",
        mail_from_name="Leonardo",
    )

    send_email(
        settings=settings,
        to_email="jobs@example.test",
        subject="Candidatura",
        body="Testo",
        attachments=[Attachment(filename="CV.pdf", content=b"%PDF-1.7")],
    )

    smtp = FakeSMTP.instances[0]
    assert smtp.started_tls is True
    assert smtp.login_args == ("me@example.test", "secret")
    assert smtp.message["To"] == "jobs@example.test"
    assert smtp.message["Subject"] == "Candidatura"
    attachments = list(smtp.message.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "CV.pdf"


def test_unconfigured_email_fails_with_a_stable_code():
    with pytest.raises(errors.ApiError) as info:
        send_email(
            settings=build_settings(),
            to_email="jobs@example.test",
            subject="Candidatura",
            body="Testo",
        )

    assert info.value.status_code == 503
    assert info.value.code == "email_not_configured"


@pytest.mark.parametrize("value", ["not-an-email", "a@b", "a@b.test\nBcc: x@y.test"])
def test_address_validation_rejects_bad_values(value: str):
    with pytest.raises(errors.ApiError):
        normalize_address(value)
