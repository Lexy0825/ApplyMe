"""Keyset pagination: cursor round-trip, malformed input, PostgREST filter."""

from __future__ import annotations

import pytest

from app.core import errors
from app.core.pagination import apply_keyset, decode_cursor, encode_cursor


class Builder:
    """Records the PostgREST filter a repository would send."""

    def __init__(self) -> None:
        self.filters: list[str] = []

    def or_(self, expression: str) -> Builder:
        self.filters.append(expression)
        return self


def test_cursor_round_trip():
    cursor = encode_cursor("2026-11-11T10:00:00Z", "job-1")
    assert decode_cursor(cursor) == ("2026-11-11T10:00:00Z", "job-1")
    assert "=" not in cursor, "the cursor must be URL-safe without padding"


def test_timestamp_offsets_are_normalised_to_utc_z():
    cursor = encode_cursor("2026-11-11T10:00:00+00:00", "job-1")
    assert decode_cursor(cursor) == ("2026-11-11T10:00:00Z", "job-1")


@pytest.mark.parametrize("bad", ["", "not-base64!!", "e30", "eyJrIjoiMSJ9"])
def test_malformed_cursor_is_a_validation_error(bad):
    with pytest.raises(errors.ApiError) as info:
        decode_cursor(bad)
    assert info.value.status_code == 400
    assert info.value.code == errors.VALIDATION_ERROR


def test_without_a_cursor_the_query_is_untouched():
    builder = Builder()
    assert apply_keyset(builder, cursor=None) is builder
    assert builder.filters == []


def test_timestamp_column_is_quoted_in_the_keyset_filter():
    builder = Builder()
    cursor = encode_cursor("2026-11-11T10:00:00Z", "job-1")

    apply_keyset(builder, cursor=cursor, column="posted_at", id_column="id")

    assert builder.filters == [
        'posted_at.lt."2026-11-11T10:00:00Z",'
        'and(posted_at.eq."2026-11-11T10:00:00Z",id.lt.job-1)'
    ]


def test_non_timestamp_column_is_not_quoted():
    builder = Builder()
    cursor = encode_cursor("alpha", "row-9")
    apply_keyset(builder, cursor=cursor, column="title", id_column="id")
    assert builder.filters == [
        "title.lt.alpha,and(title.eq.alpha,id.lt.row-9)"
    ]
