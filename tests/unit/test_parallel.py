"""The chunking that divides pages among workers."""

from __future__ import annotations

from pdf2doc.layout.parallel import _chunk


def test_chunks_are_contiguous_and_cover_every_page_in_order():
    chunks = _chunk([0, 1, 2, 3, 4, 5], workers=3)

    assert chunks == [[0, 1], [2, 3], [4, 5]]


def test_remainder_is_spread_across_the_leading_chunks():
    chunks = _chunk([0, 1, 2, 3, 4], workers=3)

    assert chunks == [[0, 1], [2, 3], [4]]
    assert [page for chunk in chunks for page in chunk] == [0, 1, 2, 3, 4]


def test_never_makes_more_chunks_than_pages():
    assert _chunk([0, 1], workers=8) == [[0], [1]]
