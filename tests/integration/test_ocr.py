"""End-to-end OCR: a scanned, image-only PDF becomes a .docx with real,
selectable text. Recognition is mocked so these run without the Tesseract
engine; test_ocr_reads_a_real_scanned_page runs the actual engine when it is
installed (as CI installs it)."""

from __future__ import annotations

from collections.abc import Callable

import pymupdf
import pytest
from docx import Document

from pdf2doc import convert
from pdf2doc.cli import main
from pdf2doc.errors import ConversionError
from pdf2doc.layout import LayoutConfig
from tests import hocr


def _text(docx) -> str:
    return "\n".join(p.text for p in Document(docx).paragraphs)


def scanned_pdf(path, *pages: tuple[float, float, Callable[[pymupdf.Page], None]]) -> str:
    """A PDF of image-only pages: each (width, height, draw) draws on a blank
    page that is then rasterized, so the result has no text layer."""
    scanned = pymupdf.open()
    for width, height, draw in pages:
        source = pymupdf.open()
        page = source.new_page(width=width, height=height)
        draw(page)
        raster = page.get_pixmap(dpi=200)
        scanned.new_page(width=width, height=height).insert_image(page.rect, pixmap=raster)
        source.close()
    scanned.save(path)
    scanned.close()
    return str(path)


def image_only_pdf(path, text_lines: list[str], fontname: str = "helv") -> str:
    """A scanned Letter page of text lines."""

    def draw(page: pymupdf.Page) -> None:
        for index, line in enumerate(text_lines):
            page.insert_text((96, 120 + 44 * index), line, fontname=fontname, fontsize=22)

    return scanned_pdf(path, (612, 792, draw))


@pytest.fixture
def fake_tesseract(monkeypatch):
    """Make OCR available and have it recognize the words a test gives, on one line."""
    pytesseract = pytest.importorskip("pytesseract")
    monkeypatch.setattr(pytesseract, "get_tesseract_version", lambda: "5.0.0")
    monkeypatch.setattr(pytesseract, "get_languages", lambda *a, **k: ["eng", "osd"])

    def recognize(words):
        boxes = [(300 + i * 400, 400, 640 + i * 400, 450) for i in range(len(words))]
        line = hocr.line(
            (300, 400, boxes[-1][2], 450),
            *(hocr.word(text, box) for text, box in zip(words, boxes, strict=True)),
            height=46,
            offset=0,
        )
        data = hocr.page(line)
        upright = {"rotate": 0, "orientation_conf": 30.0}
        monkeypatch.setattr(pytesseract, "image_to_pdf_or_hocr", lambda *a, **k: data)
        monkeypatch.setattr(pytesseract, "image_to_osd", lambda *a, **k: upright)

    return recognize


def test_auto_ocr_gives_a_scanned_pdf_selectable_text(tmp_path, fake_tesseract):
    fake_tesseract(["Recognized", "scanned", "text"])
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["ignored, recognition is mocked"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output))

    assert "Recognized scanned text" in _text(str(output))


def test_force_ocr_replaces_a_text_page(tmp_path, fake_tesseract):
    fake_tesseract(["Forced", "words"])
    source = pymupdf.open()
    source.new_page().insert_text((72, 72), "Original digital text")
    pdf = tmp_path / "digital.pdf"
    source.save(pdf)
    source.close()
    output = tmp_path / "digital.docx"

    convert(str(pdf), str(output), ocr="force")

    text = _text(str(output))
    assert "Forced words" in text
    assert "Original digital text" not in text


def test_ocr_off_leaves_a_scanned_page_without_text(tmp_path):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["Some scanned words"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output), ocr="off")

    assert _text(str(output)).strip() == ""


def test_invalid_ocr_mode_is_rejected(tmp_path):
    source = pymupdf.open()
    source.new_page().insert_text((72, 72), "hello")
    pdf = tmp_path / "in.pdf"
    source.save(pdf)
    source.close()

    with pytest.raises(ValueError, match="ocr must be one of"):
        convert(str(pdf), str(tmp_path / "out.docx"), ocr="sometimes")


def test_lang_flag_sets_the_languages_tesseract_reads(tmp_path, fake_tesseract, monkeypatch):
    import pytesseract

    fake_tesseract(["Bonjour", "le", "monde"])
    recognize = pytesseract.image_to_pdf_or_hocr
    languages = []

    def record(*args, **kwargs):
        languages.append(kwargs["lang"])
        return recognize(*args, **kwargs)

    monkeypatch.setattr(pytesseract, "image_to_pdf_or_hocr", record)
    monkeypatch.setattr(pytesseract, "get_languages", lambda *a, **k: ["eng", "fra", "osd"])
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["ignored, recognition is mocked"])
    output = tmp_path / "scan.docx"

    exit_code = main([pdf, "-o", str(output), "--lang", "Eng+FRA"])

    assert exit_code == 0
    assert languages == ["eng+fra"]
    assert "Bonjour le monde" in _text(str(output))


def test_ocr_reads_english_by_default(tmp_path, fake_tesseract, monkeypatch):
    import pytesseract

    fake_tesseract(["Recognized"])
    recognize = pytesseract.image_to_pdf_or_hocr
    languages = []

    def record(*args, **kwargs):
        languages.append(kwargs["lang"])
        return recognize(*args, **kwargs)

    monkeypatch.setattr(pytesseract, "image_to_pdf_or_hocr", record)
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["ignored, recognition is mocked"])

    convert(pdf, str(tmp_path / "scan.docx"))

    assert languages == ["eng"]


def test_a_missing_language_pack_explains_how_to_install_it(tmp_path, fake_tesseract, capsys):
    fake_tesseract(["Unused"])
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["ignored, recognition is mocked"])

    exit_code = main([pdf, "-o", str(tmp_path / "scan.docx"), "--lang", "amh"])

    assert exit_code == 1
    error = capsys.readouterr().err
    assert "no language data for amh" in error
    assert "apt install tesseract-ocr-amh" in error


def test_a_text_pdf_needs_no_language_pack(tmp_path):
    source = pymupdf.open()
    source.new_page().insert_text((72, 72), "Plain digital text")
    pdf = tmp_path / "text.pdf"
    source.save(pdf)
    source.close()
    output = tmp_path / "text.docx"

    convert(str(pdf), str(output), lang="amh")

    assert "Plain digital text" in _text(str(output))


def test_invalid_lang_is_rejected(tmp_path):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["words"])

    with pytest.raises(ValueError, match="Tesseract language codes joined by"):
        convert(pdf, str(tmp_path / "scan.docx"), lang="eng fra")


def test_cli_rejects_an_invalid_lang(tmp_path, capsys):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["words"])

    with pytest.raises(SystemExit) as caught:
        main([pdf, "-o", str(tmp_path / "scan.docx"), "--lang", "eng,fra"])

    assert caught.value.code == 2
    assert "Tesseract language codes joined by" in capsys.readouterr().err


def test_auto_ocr_needs_tesseract_when_a_page_is_scanned(tmp_path, monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["words"])

    with pytest.raises(ConversionError, match=r"pip install 'pdf2doc-layout\[ocr\]'"):
        convert(pdf, str(tmp_path / "scan.docx"))


def _tesseract_installed() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_ocr_reads_a_real_scanned_page(tmp_path):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["Invoice Number 12345", "Total Amount Due"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output))

    text = _text(str(output)).lower()
    assert "invoice" in text
    assert "12345" in text


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_a_scanned_picture_keeps_its_image(tmp_path):
    def draw(page: pymupdf.Page) -> None:
        for index in range(6):
            page.draw_circle((306, 396), 40 + 45 * index, color=(0, 0, 0), width=3)
        page.draw_bezier((60, 700), (200, 400), (400, 900), (560, 600), width=4)

    pdf = scanned_pdf(tmp_path / "map.pdf", (612, 792, draw))
    output = tmp_path / "map.docx"

    convert(pdf, str(output))

    document = Document(str(output))
    assert len(document.inline_shapes) == 1
    assert _text(str(output)).strip() == ""


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_a_typewritten_scan_gets_a_monospaced_font(tmp_path):
    lines = [
        "Alle uien, kerrie en zout bij",
        "de linzen voegen. Alles aan de",
        "kook brengen. Van de bloem met",
    ]
    pdf = image_only_pdf(tmp_path / "typed.pdf", lines, fontname="cour")
    output = tmp_path / "typed.docx"

    convert(pdf, str(output))

    document = Document(str(output))
    assert document.styles["Normal"].font.name == "Courier New"
    assert "kerrie" in _text(str(output))


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_a_sideways_scan_becomes_an_upright_page(tmp_path):
    lines = [
        "The sequencer records every track",
        "and plays it back in perfect time.",
        "Each song keeps its tempo and its",
        "sounds, ready for the next session.",
    ]

    def draw(page: pymupdf.Page) -> None:
        for index, line in enumerate(lines * 4):
            page.insert_text((80 + 32 * index, 560), line, fontsize=16, rotate=90)

    pdf = scanned_pdf(tmp_path / "sideways.pdf", (792, 612, draw))
    output = tmp_path / "sideways.docx"

    convert(pdf, str(output))

    section = Document(str(output)).sections[0]
    assert section.page_width < section.page_height
    assert "sequencer records every track" in _text(str(output))


def searchable_scan(path, *, hidden: bool = True) -> str:
    """Build a scan, a separate figure, and the scan's OCR text layer."""
    pdf = image_only_pdf(path, ["Visible scanned words"])
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        page.insert_text(
            (96, 120),
            "Visible scanned words",
            fontname="cour",
            fontsize=20,
            render_mode=3 if hidden else 0,
        )
        figure = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 64, 64), False)
        figure.clear_with(150)
        page.insert_image(pymupdf.Rect(100, 250, 164, 314), pixmap=figure)
        doc.saveIncr()
    return pdf


@pytest.mark.parametrize("ocr", ["auto", "off"])
def test_searchable_scan_reuses_text_without_duplicate_image(tmp_path, monkeypatch, ocr):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    pdf = searchable_scan(tmp_path / "searchable.pdf")
    output = tmp_path / "searchable.docx"

    convert(pdf, str(output), ocr=ocr)

    result = Document(output)
    assert _text(output).count("Visible scanned words") == 1
    assert len(result.inline_shapes) == 1
    assert result.inline_shapes[0].width.pt == pytest.approx(64)
    assert result.styles["Normal"].font.name != "Courier New"


def test_searchable_scan_force_ocr_replaces_embedded_words(tmp_path, fake_tesseract):
    fake_tesseract(["Fresh", "recognition"])
    pdf = searchable_scan(tmp_path / "searchable.pdf")
    output = tmp_path / "searchable.docx"

    convert(pdf, str(output), ocr="force")

    assert "Fresh recognition" in _text(output)
    assert "Visible scanned words" not in _text(output)
    assert len(Document(output).inline_shapes) == 1


def test_visible_text_does_not_make_a_large_picture_a_searchable_scan(tmp_path):
    pdf = searchable_scan(tmp_path / "not-a-hidden-layer.pdf", hidden=False)
    output = tmp_path / "not-a-hidden-layer.docx"

    convert(pdf, str(output))

    assert "Visible scanned words" in _text(output)
    assert len(Document(output).inline_shapes) == 2


@pytest.mark.parametrize("ocr", ["auto", "off"])
def test_searchable_scan_with_multiple_raster_layers(tmp_path, monkeypatch, ocr):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    pdf = searchable_scan(tmp_path / "layers.pdf")
    with pymupdf.open(pdf) as source:
        page = source[0]
        layer = pymupdf.Pixmap(pymupdf.csRGB, page.rect.irect, False)
        layer.clear_with(235)
        page.insert_image(page.rect, pixmap=layer, overlay=False)
        source.saveIncr()
    output = tmp_path / "layers.docx"

    convert(pdf, str(output), ocr=ocr)

    result = Document(output)
    assert _text(output).count("Visible scanned words") == 1
    assert len(result.inline_shapes) == 1
    assert result.inline_shapes[0].width.pt == pytest.approx(64)


def test_sparse_hidden_text_does_not_replace_illustration(tmp_path):
    def draw(page):
        page.draw_circle((306, 396), 166, color=(0, 0, 1), width=8)

    pdf = scanned_pdf(tmp_path / "illustration.pdf", (612, 792, draw))
    with pymupdf.open(pdf) as source:
        source[0].insert_text((80, 120), "Map", fontsize=14, render_mode=3)
        source.saveIncr()
    output = tmp_path / "illustration.docx"

    convert(pdf, str(output), ocr="off")

    assert len(Document(output).inline_shapes) == 1
    assert not _text(output).strip()


def test_a_stray_hidden_word_does_not_stop_auto_ocr(tmp_path, fake_tesseract):
    fake_tesseract(["Recognized", "scanned", "text"])
    pdf = image_only_pdf(tmp_path / "stray.pdf", ["ignored, recognition is mocked"])
    with pymupdf.open(pdf) as source:
        source[0].insert_text((280, 780), "Scan", fontsize=8, render_mode=3)
        source.saveIncr()
    output = tmp_path / "stray.docx"

    convert(pdf, str(output), ocr="auto")

    assert "Recognized scanned text" in _text(output)
    assert len(Document(output).inline_shapes) == 0


def test_hidden_word_traces_share_line_size(tmp_path):
    from pdf2doc.layout.config import LayoutConfig
    from pdf2doc.layout.extract import OcrMode, extract_page

    pdf = image_only_pdf(tmp_path / "words.pdf", ["A searchable scan"])
    with pymupdf.open(pdf) as source:
        page = source[0]
        for y in (120, 160):
            x = 96
            for i, word in enumerate(("Varied", "sized", "words", "share", "one", "line")):
                # Tesseract's PDF writer emits a separate trace per positioned word.
                size = 13 + i * 2
                page.insert_text((x, y + (i % 2)), word, fontsize=size, render_mode=3)
                x += pymupdf.get_text_length(word, fontsize=size) + 6
        assert len(page.get_texttrace()) == 12

        extracted = extract_page(page, LayoutConfig(), ocr=OcrMode.OFF)

    assert not extracted.pictures
    rows = {}
    for span in extracted.spans:
        rows.setdefault(span.baseline, []).append(span)
    assert len(rows) == 2
    assert all(len({span.size for span in row}) == 1 for row in rows.values())
    assert all(
        "".join(span.text for span in row) == "Varied sized words share one line"
        for row in rows.values()
    )


@pytest.mark.parametrize(
    ("art", "ocr"),
    [
        ("color", "off"),
        ("grayscale", "auto"),
        ("gradient", "auto"),
        ("shadow", "off"),
        ("rule", "off"),
        ("separate", "off"),
    ],
)
def test_searchable_scan_crops_only_isolated_raster_art(tmp_path, monkeypatch, art, ocr):
    from pdf2doc.layout.config import LayoutConfig
    from pdf2doc.layout.extract import OcrMode, extract_page

    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    lines = tuple(
        (75, y, "Printed text remains editable after conversion.")
        for y in (*range(68, 230, 22), *range(553, 730, 22))
    ) + tuple((392, y, "Text by the figure") for y in range(320, 465, 23))
    figure = pymupdf.Rect(90, 275, 363, 498)

    def draw(page):
        if art == "gradient":
            for x in range(612):
                shade = 0.66 + 0.33 * x / 611
                page.draw_rect(pymupdf.Rect(x, 0, x + 1, 792), color=None, fill=(shade,) * 3)
        elif art == "shadow":
            page.draw_polyline(
                [(0, 0), (410, 0), (100, 792), (0, 792), (0, 0)],
                color=None,
                fill=(0.66,) * 3,
            )
        elif art == "rule":
            page.draw_line((70, 376), (370, 376), color=(0, 0, 0))
        elif art != "separate":
            colors = [(0.1, 0.4, 0.65), (0.9, 0.8, 0.2), (0.4, 0.15, 0.1)]
            if art == "grayscale":
                colors = [(value,) * 3 for value in (0.2, 0.5, 0.8)]
            page.draw_rect(figure, fill=colors[0], width=2)
            page.draw_circle((181, 361), 56, color=None, fill=colors[1])
            page.draw_polyline(
                [(237, 461), (276, 319), (327, 461), (237, 461)],
                color=(0, 0, 0),
                fill=colors[2],
            )
        for x, y, line in lines:
            page.insert_text((x, y), line, fontsize=15)

    pdf = scanned_pdf(tmp_path / "flattened.pdf", (612, 792, draw))
    with pymupdf.open(pdf) as source:
        page = source[0]
        assert len(page.get_images()) == 1
        if art == "separate":
            illustration = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 270, 220), False)
            illustration.clear_with(100)
            page.insert_image(figure, pixmap=illustration)
        for x, y, line in lines:
            for word in line.split():
                page.insert_text((x, y), word, fontsize=15, render_mode=3)
                x += pymupdf.get_text_length(word + " ", fontsize=15)
        mode = OcrMode(ocr)
        extracted = extract_page(page, LayoutConfig(), ocr=mode)
        source.saveIncr()

    output = tmp_path / "flattened.docx"
    convert(pdf, str(output), ocr=ocr)
    assert "Printed text remains editable after conversion." in _text(output)
    assert "Text by the figure" in _text(output)
    count = len(Document(output).inline_shapes)
    if art in {"color", "grayscale"}:
        assert count == len(extracted.pictures) == 1
        picture = extracted.pictures[0]
        box = pymupdf.Rect(picture.x0, picture.y0, picture.x1, picture.y1)
        assert box.contains(figure)
        assert box.get_area() < 1.3 * figure.get_area()
    elif art == "separate":
        assert count == len(extracted.pictures) == 1
    else:
        assert count == len(extracted.pictures) == 0


FIGURE = pymupdf.Rect(150, 290, 450, 520)


def _draw_photo(page: pymupdf.Page, box: pymupdf.Rect = FIGURE) -> None:
    page.draw_rect(box, fill=(0.3, 0.5, 0.7))
    for radius in range(10, 90, 10):
        page.draw_circle((300, 405), radius, color=(radius / 90, 0.2, 0.1), width=4)


def _draw_photo_at_the_edge(page: pymupdf.Page) -> None:
    _draw_photo(page, pymupdf.Rect(0, 290, 450, 520))


def _draw_hatching(page: pymupdf.Page) -> None:
    for x in range(150, 430, 8):
        for y in range(290, 480, 40):
            page.draw_line((x, y), (x + 20, y + 40))


def _draw_bars(page: pymupdf.Page) -> None:
    page.draw_line((150, 520), (450, 520))
    for x, height in ((170, 90), (240, 150), (310, 210), (380, 120)):
        page.draw_rect(pymupdf.Rect(x, 520 - height, x + 40, 520), fill=(0.2, 0.4, 0.7))


def _draw_box(page: pymupdf.Page) -> None:
    page.draw_rect(FIGURE)


def _draw_table(page: pymupdf.Page) -> None:
    for y in range(290, 521, 23):
        page.draw_line((150, y), (450, y))
    for x in (150, 250, 350, 450):
        page.draw_line((x, 290), (x, 520))


@pytest.mark.parametrize(
    ("draw", "label", "keeps_scan"),
    [
        (_draw_photo, (160, 310), True),
        (_draw_photo_at_the_edge, None, True),
        (_draw_hatching, (280, 400), True),
        (_draw_bars, (312, 306), True),
        (_draw_box, (170, 320), False),
        (_draw_table, (156, 307), False),
    ],
    ids=["labelled-photo", "photo-at-edge", "line-art", "bar-chart", "boxed-text", "table"],
)
def test_searchable_scan_is_kept_only_for_a_picture_without_a_clean_crop(
    tmp_path, draw, label, keeps_scan
):
    texts = [(72, y, "Printed text remains editable") for y in (*range(70, 250, 20), 620, 640)]
    if label:
        texts.append((*label, "Label"))

    def scan(page):
        draw(page)
        for x, y, text in texts:
            page.insert_text((x, y), text, fontsize=13)

    pdf = scanned_pdf(tmp_path / "figure.pdf", (612, 792, scan))
    with pymupdf.open(pdf) as source:
        for x, y, text in texts:
            source[0].insert_text((x, y), text, fontsize=13, render_mode=3)
        source.saveIncr()
    output = tmp_path / "figure.docx"

    convert(pdf, str(output), ocr="off")

    widths = [shape.width.pt for shape in Document(output).inline_shapes]
    assert widths == ([pytest.approx(612, abs=1)] if keeps_scan else [])
    assert _text(output).count("Printed text remains editable") == 11


def mixed_pdf(path, stamp: str = "") -> str:
    """Two text pages with a scanned page between them, optionally stamped in
    its bottom margin."""
    scan = image_only_pdf(path.with_suffix(".scan.pdf"), ["Scanned page in the middle"])
    with pymupdf.open() as pdf:
        pdf.new_page(width=612, height=792).insert_text((72, 100), "First digital page")
        with pymupdf.open(scan) as scanned:
            pdf.insert_pdf(scanned)
        if stamp:
            pdf[1].insert_text((270, 770), stamp, fontsize=9)
        pdf.new_page(width=612, height=792).insert_text((72, 100), "Last digital page")
        pdf.save(path)
    return str(path)


@pytest.mark.parametrize(
    ("ocr", "native", "read"), [("auto", 2, 1), ("force", 0, 3), ("off", 3, 0)]
)
def test_a_mixed_pdf_reports_which_pages_were_read_by_ocr(
    tmp_path, fake_tesseract, ocr, native, read
):
    fake_tesseract(["Recognized", "words"])
    output = tmp_path / "mixed.docx"

    result = convert(mixed_pdf(tmp_path / "mixed.pdf"), str(output), ocr=ocr)

    assert (result.pages_converted, result.native_pages, result.ocr_pages) == (3, native, read)
    text = _text(output)
    assert text.count("Recognized words") == read
    assert ("First digital page" in text and "Last digital page" in text) == (native > 0)


def test_cli_summarizes_native_and_ocr_pages(tmp_path, fake_tesseract, capsys):
    fake_tesseract(["Recognized", "words"])

    assert main([mixed_pdf(tmp_path / "mixed.pdf"), "-o", str(tmp_path / "out.docx")]) == 0

    assert "Converted 3 page(s)" in (printed := capsys.readouterr().out)
    assert "2 native, 1 via OCR" in printed


def test_text_pages_never_look_for_tesseract(multi_page_pdf, tmp_path, monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)

    result = convert(multi_page_pdf, str(tmp_path / "out.docx"))

    assert result.ocr_pages == 0


def test_a_stamped_scan_is_read_and_keeps_its_stamp(tmp_path, fake_tesseract):
    fake_tesseract(["Recognized", "scanned", "words"])
    output = tmp_path / "stamped.docx"

    result = convert(
        mixed_pdf(tmp_path / "stamped.pdf", stamp="Page 2 of 3"),
        str(output),
        config=LayoutConfig(ocr_unsure_min_words=3),
    )

    assert result.ocr_pages == 1
    assert "Recognized scanned words" in _text(output)
    assert _text(output).count("Page 2 of 3") == 1
    assert not Document(output).inline_shapes


def test_a_captioned_picture_with_few_words_keeps_its_image(tmp_path, fake_tesseract):
    fake_tesseract(["Open", "24", "hours"])
    output = tmp_path / "picture.docx"

    result = convert(mixed_pdf(tmp_path / "picture.pdf", stamp="(c) ACME Corporation"), str(output))

    assert result.ocr_pages == 0
    assert len(Document(output).inline_shapes) == 1
    assert "(c) ACME Corporation" in _text(output)
    assert "Open 24 hours" not in _text(output)


def test_a_stamped_page_converts_without_tesseract(tmp_path, monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    output = tmp_path / "stamped.docx"

    result = convert(mixed_pdf(tmp_path / "stamped.pdf", stamp="Page 2 of 3"), str(output))

    assert result.ocr_pages == 0
    assert len(Document(output).inline_shapes) == 1
    assert "Page 2 of 3" in _text(output)


@pytest.mark.parametrize("ocr", ["auto", "off"])
def test_a_searchable_scan_with_a_stamp_reuses_its_text(tmp_path, monkeypatch, ocr):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    pdf = searchable_scan(tmp_path / "searchable.pdf")
    with pymupdf.open(pdf) as source:
        source[0].insert_text((270, 770), "Page 3 of 12", fontsize=9)
        source.saveIncr()
    output = tmp_path / "searchable.docx"

    result = convert(pdf, str(output), ocr=ocr)

    assert result.ocr_pages == 0
    assert _text(output).count("Visible scanned words") == 1
    assert _text(output).count("Page 3 of 12") == 1
    assert len(Document(output).inline_shapes) == 1


def test_a_scan_with_an_unusable_hidden_layer_is_read(tmp_path, fake_tesseract):
    fake_tesseract(["Recognized", "scanned", "words"])
    pdf = image_only_pdf(tmp_path / "tilted.pdf", ["ignored, recognition is mocked"])
    with pymupdf.open(pdf) as source:
        point = pymupdf.Point(96, 120)
        source[0].insert_text(
            point,
            "Hidden words that lean",
            fontsize=22,
            render_mode=3,
            morph=(point, pymupdf.Matrix(1.5)),
        )
        source.saveIncr()
    output = tmp_path / "tilted.docx"

    convert(pdf, str(output), config=LayoutConfig(ocr_unsure_min_words=3))

    assert "Recognized scanned words" in _text(output)
    assert "Hidden words" not in _text(output)


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_a_real_mixed_pdf_converts_fully_in_any_number_of_workers(tmp_path):
    pdf = mixed_pdf(tmp_path / "mixed.pdf")
    single, parallel = tmp_path / "single.docx", tmp_path / "parallel.docx"

    results = [convert(pdf, str(single)), convert(pdf, str(parallel), workers=3)]

    assert [(r.native_pages, r.ocr_pages) for r in results] == [(2, 1), (2, 1)]
    assert single.read_bytes() == parallel.read_bytes()
    text = _text(single).lower()
    for expected in ("first digital page", "scanned page in the middle", "last digital page"):
        assert expected in text
