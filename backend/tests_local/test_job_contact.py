"""Estrazione dei recapiti di candidatura dalla pagina dell'annuncio."""

from __future__ import annotations

import pytest

from app.integrations import contact


def test_mailto_wins_and_query_is_dropped():
    page = '<a href="mailto:jobs%40acme.it?subject=Candidatura">Scrivici</a>'
    result = contact.extract_contact_from_html(page, page_url="https://acme.it/lavora")

    assert result["emails"] == ["jobs@acme.it"]
    assert result["method"] == "email"
    assert result["source"] == "mailto"


def test_multiple_addresses_are_deduplicated_and_noise_is_dropped():
    page = """
    <a href="mailto:jobs@acme.it">jobs</a>
    <a href="mailto:jobs@acme.it">di nuovo</a>
    <a href="mailto:noreply@acme.it">no reply</a>
    <a href="mailto:privacy@studiolegale.it">privacy</a>
    """

    result = contact.extract_contact_from_html(page, page_url="https://acme.it/lavora")

    assert result["emails"] == ["jobs@acme.it"]


def test_obfuscated_address_in_text_is_understood():
    page = "<p>Invia il CV a recruiting [at] acme [dot] it</p>"

    result = contact.extract_contact_from_html(page, page_url="https://acme.it/lavora")

    assert result["emails"] == ["recruiting@acme.it"]
    assert result["source"] == "text"


def test_aggregator_addresses_are_not_recommended():
    page = """
    <p>Domande? scrivi a support@remotive.com</p>
    <p>La candidatura va a people@acme.io</p>
    """

    result = contact.extract_contact_from_html(page, page_url="https://remotive.com/jobs/1")

    assert result["emails"] == ["people@acme.io"]


def test_portal_chrome_is_excluded_from_the_search():
    page = """
    <header><a href="mailto:assistenza@portale.it">Assistenza</a></header>
    <article>
      <h1>Concorso</h1>
      <p>Invia la domanda a concorsi@comune.it</p>
    </article>
    <footer><a href="mailto:redazione@portale.it">Redazione</a></footer>
    """

    result = contact.extract_contact_from_html(page, page_url="https://portale.it/concorso")

    assert result["emails"] == ["concorsi@comune.it"]


def test_apply_form_link_is_detected_when_there_is_no_email():
    page = '<a href="https://boards.greenhouse.io/acme/jobs/42">Candidati ora</a>'

    result = contact.extract_contact_from_html(page, page_url="https://acme.it/lavora")

    assert result["emails"] == []
    assert result["method"] == "form"
    assert result["applyUrl"] == "https://boards.greenhouse.io/acme/jobs/42"


def test_page_without_contacts_degrades_to_unknown():
    result = contact.extract_contact_from_html("<p>Solo testo.</p>", page_url="https://acme.it/job")

    assert result == {
        "emails": [],
        "applyUrl": None,
        "method": "unknown",
        "source": "none",
        "sourceUrl": "https://acme.it/job",
        "notice": "La pagina non riporta un'email di candidatura.",
    }


def test_private_hosts_are_rejected_before_any_request(monkeypatch):
    def fake_getaddrinfo(host, *_args, **_kwargs):
        return [(2, 1, 6, "", ("127.0.0.1", 0))]

    monkeypatch.setattr(contact.socket, "getaddrinfo", fake_getaddrinfo)

    assert contact._is_public_host("localhost") is False
    with pytest.raises(contact.ContactLookupError):
        contact._read_page("http://localhost:8000/admin")


def test_lookup_never_raises_and_reports_unknown(monkeypatch):
    def fake_getaddrinfo(host, *_args, **_kwargs):
        return [(2, 1, 6, "", ("10.0.0.5", 0))]

    def explode(*_args, **_kwargs):  # pragma: no cover - non deve essere chiamato
        raise AssertionError("nessuna richiesta verso host privati")

    monkeypatch.setattr(contact.socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(contact.httpx, "Client", explode)

    result = contact.contact_for_url("https://internal.example/job")

    assert result["method"] == "unknown"
    assert result["emails"] == []
    assert "inserisci l'email a mano" in result["notice"]
