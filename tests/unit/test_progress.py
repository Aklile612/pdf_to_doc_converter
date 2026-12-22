"""The CLI's progress bar and color helpers."""

from __future__ import annotations

import pytest

from pdf2doc.cli import _color_enabled, _Progress


class _Stream:
    def __init__(self, tty: bool) -> None:
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


def test_color_needs_a_tty():
    assert _color_enabled(_Stream(tty=False)) is False


def test_color_is_enabled_for_a_tty(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)

    assert _color_enabled(_Stream(tty=True)) is True


def test_no_color_env_var_disables_color_even_on_a_tty(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")

    assert _color_enabled(_Stream(tty=True)) is False


def test_progress_without_bars_or_announce_does_nothing(capsys):
    progress = _Progress("'x.pdf'", bars=False, announce=False)

    progress(0, 3)
    progress(3, 3)
    progress.close()

    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def test_progress_announces_the_total_exactly_once(capsys):
    progress = _Progress("'x.pdf'", bars=False, announce=True)

    progress(0, 4)
    progress(2, 4)
    progress(4, 4)
    progress.close()

    err = capsys.readouterr().err
    assert err.count("Converting") == 1
    assert "'x.pdf' (4 page(s))..." in err


def test_progress_bar_tracks_pages_done_and_closes():
    progress = _Progress("'x.pdf'", bars=True, announce=False, position=2)

    progress(0, 5)
    progress(2, 5)
    progress(5, 5)

    assert progress._bar is not None
    assert progress._bar.n == 5
    assert progress._bar.total == 5
    progress.close()  # should not raise


@pytest.mark.parametrize("bars", [False, True])
def test_progress_is_a_valid_on_progress_callback(bars):
    """convert()'s on_progress is called as (done, total); _Progress must accept
    that shape whether or not it is actually showing anything."""
    progress = _Progress("'x.pdf'", bars=bars, announce=bars)
    for done in (0, 1, 2):
        progress(done, 2)
    progress.close()
