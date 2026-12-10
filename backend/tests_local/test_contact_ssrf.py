"""The contact lookup must never read an internal host."""

from __future__ import annotations

import socket

import pytest

from app.integrations import contact


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    """Any hostname resolves to a public address unless the test says otherwise."""

    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]

    monkeypatch.setattr(contact.socket, "getaddrinfo", fake_getaddrinfo)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/job",
        "http://10.0.0.5/job",
        "http://169.254.169.254/latest/meta-data",
        "http://localhost/job",
        "http://printer.local/job",
        "http://intranet.internal/job",
        "http://example.com:8443/job",
        "http://user:secret@example.com/job",
        "file:///etc/passwd",
    ],
)
def test_internal_or_unusual_targets_are_refused(url: str):
    with pytest.raises(contact.ContactLookupError):
        contact.read_public_page(url)


def test_private_dns_answer_is_refused(monkeypatch):
    def private(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", 0))]

    monkeypatch.setattr(contact.socket, "getaddrinfo", private)

    with pytest.raises(contact.ContactLookupError):
        contact.read_public_page("https://jobs.example.org/role")
