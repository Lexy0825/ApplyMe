"""Cost per call and the shared logout denylist."""

from __future__ import annotations

from app.core import token_revocation
from app.llm.pricing import estimate_cost_usd


def test_cost_is_none_without_a_configured_price():
    assert (
        estimate_cost_usd(1000, 500, input_per_million=0, output_per_million=0) is None
    )


def test_cost_uses_both_token_prices():
    # 1M input at 0.10 and 1M output at 0.40.
    cost = estimate_cost_usd(
        1_000_000, 500_000, input_per_million=0.10, output_per_million=0.40
    )
    assert cost == 0.3


def test_negative_tokens_never_produce_a_negative_cost():
    cost = estimate_cost_usd(-50, 10, input_per_million=1.0, output_per_million=1.0)
    assert cost == 0.00001


class _Exec:
    def __init__(self, data):
        self.data = data


class _Rpc:
    def __init__(self, client):
        self.client = client

    def execute(self):
        return _Exec(self.client.data)


class _Client:
    def __init__(self, data):
        self.data = data
        self.calls: list[tuple[str, dict]] = []

    def rpc(self, name, params):
        self.calls.append((name, params))
        return _Rpc(self)


class _Broken:
    def rpc(self, name, params):
        raise RuntimeError("schema missing")


def setup_function() -> None:
    token_revocation.clear_revocations()


def test_shared_store_reports_a_revoked_token():
    client = _Client(data=True)

    assert token_revocation.is_revoked("token-abc", client=client) is True
    assert client.calls[0][0] == "is_access_token_revoked"
    assert len(client.calls[0][1]["p_fingerprint"]) == 64


def test_missing_table_degrades_to_the_local_list_without_raising():
    assert token_revocation.is_revoked("token-abc", client=_Broken()) is False


def test_logout_writes_to_the_shared_store():
    client = _Client(data=None)
    token_revocation.revoke_token("token-abc", 2_000_000_000, client=client)

    assert client.calls[0][0] == "revoke_access_token"
    assert token_revocation.is_revoked("token-abc") is True
