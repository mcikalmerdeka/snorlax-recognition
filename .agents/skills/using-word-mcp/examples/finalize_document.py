"""Direct-COM finalization steps the live Word MCP server does not expose.

Use this after the MCP content/formatting pass. The document must be open in
Word. Run in this order: table/footer layout → TOC → list pages → export.
Anything that changes page flow must happen before the TOC is frozen.

Usage:
    from finalize_document import (
        open_document, polish_tables, set_footer_page_numbers,
        insert_toc, stabilize_toc, update_list_pages,
        export_pdf, verify_pdf,
    )

    doc = open_document("report.docx")
    polish_tables(doc)
    set_footer_page_numbers(doc, header_text="STATISTIK EKONOMI 2026")
    insert_toc(doc)
    stabilize_toc(doc)
    update_list_pages(
        doc,
        entries=[
            ("Tabel 2.1  Jumlah Penduduk ...", "Tabel 2.1  Jumlah Penduduk ..."),
            ("Gambar 6.2  Realisasi Investasi ...", "Gambar 6.2  Realisasi Investasi ..."),
        ],
        before_text="BAB I PENDAHULUAN",
    )
    doc.Save()
    export_pdf(doc, "report-check.pdf", update_fields=False)
    verify_pdf("report-check.pdf")
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader
from word_document_server.core.word_com import find_document, get_word_app


def open_document(name: str):
    app = get_word_app()
    app.Visible = True
    return find_document(app, name)


def _text(paragraph) -> str:
    return paragraph.Range.Text.rstrip("\r\x07")


def find_paragraph(doc, needle: str, *, before: int | None = None):
    limit = before or doc.Paragraphs.Count
    for i in range(1, limit + 1):
        paragraph = doc.Paragraphs(i)
        if _text(paragraph) == needle:
            return paragraph
    return None


def insert_toc(doc, placeholder: str = "[[TOC]]") -> None:
    # Validate first: a draft can have a TOC but no placeholder. Do not delete
    # the existing TOC before proving the replacement anchor exists.
    if find_paragraph(doc, placeholder) is None:
        raise RuntimeError(f"TOC placeholder {placeholder!r} not found")

    for index in range(doc.TablesOfContents.Count, 0, -1):
        doc.TablesOfContents(index).Delete()

    para = find_paragraph(doc, placeholder)
    if para is None:
        raise RuntimeError(f"TOC placeholder {placeholder!r} disappeared")

    rng = para.Range
    rng.MoveEnd(1, -1)  # keep the paragraph mark
    rng.Text = ""
    rng.Collapse(1)
    toc = doc.TablesOfContents.Add(rng, True, 1, 2, True, "", True, True)
    toc.Update()


def stabilize_toc(doc, max_iterations: int = 5) -> int:
    """Update the TOC until its text and the page count stop changing."""
    if not doc.TablesOfContents.Count:
        raise RuntimeError("No TOC field found")

    toc = doc.TablesOfContents(1)
    previous = None
    converged = False
    for _ in range(max_iterations):
        doc.Repaginate()
        toc.Update()
        doc.Repaginate()
        signature = (doc.ComputeStatistics(2), toc.Range.Text)
        if signature == previous:
            converged = True
            break
        previous = signature

    if not converged:
        raise RuntimeError(
            f"TOC did not stabilize after {max_iterations} iterations; "
            "check heading styles and page breaks before exporting."
        )
    return doc.ComputeStatistics(2)


def polish_tables(doc, *, font: str = "Times New Roman", size: float = 9) -> None:
    """Apply table fonts and remove the format_table diagonal-border bug."""
    for index in range(1, doc.Tables.Count + 1):
        table = doc.Tables(index)
        table.Range.Font.Name = font
        table.Range.Font.Size = size
        table.Range.Font.Color = 0

        try:
            table.Rows(1).Range.Font.Bold = True
        except Exception as exc:
            print(f"WARN table {index} header bold: {exc}")
        try:
            table.Rows(1).HeadingFormat = True
        except Exception as exc:
            print(f"WARN table {index} repeat header: {exc}")
        try:
            table.Rows.AllowBreakAcrossPages = False
        except Exception as exc:
            print(f"WARN table {index} allow break: {exc}")
        try:
            table.Rows(table.Rows.Count).Range.ParagraphFormat.KeepWithNext = True
        except Exception as exc:
            print(f"WARN table {index} keep source: {exc}")

        for border_id in (-7, -8):  # diagonal down / diagonal up
            try:
                table.Borders(border_id).LineStyle = 0
            except Exception as exc:
                print(f"WARN table {index} diagonal {border_id}: {exc}")
        for cell in table.Range.Cells:
            for border_id in (-7, -8):
                try:
                    cell.Borders(border_id).LineStyle = 0
                except Exception:
                    pass


def _page_of(doc, text: str) -> int | None:
    para = find_paragraph(doc, text)
    if para is None:
        return None
    return int(para.Range.Information(3))


def update_list_pages(doc, entries, before_text: str) -> None:
    """Fill static list page numbers.

    entries: iterable of (entry_base_text, full_caption_text). The base text is
    the list line without its page number; the caption is the body paragraph
    used to find the real page.
    """
    before = find_paragraph(doc, before_text)
    limit = before.Range.Start if before else doc.Content.End

    for base, caption in entries:
        actual = _page_of(doc, caption)
        if actual is None:
            continue

        target = None
        for i in range(1, doc.Paragraphs.Count + 1):
            para = doc.Paragraphs(i)
            if para.Range.Start >= limit:
                break
            if _text(para).startswith(base[:40]):
                target = para
                break
        if target is None:
            continue

        rng = target.Range
        rng.MoveEnd(1, -1)  # exclude paragraph mark; avoids adding a blank paragraph
        rng.Text = f"{base} {actual}"
        target.Range.Font.Name = "Times New Roman"
        target.Range.Font.Size = 10
        target.Range.Font.Color = 0
        target.Format.PageBreakBefore = False
        target.Format.KeepWithNext = False
        target.Format.SpaceAfter = 2
        target.Format.LineSpacingRule = 5
        target.Format.LineSpacing = 11.5

    doc.Repaginate()


def _update_header_footer_fields(doc) -> None:
    for section in doc.Sections:
        for part in (section.Headers(1), section.Footers(1)):
            try:
                part.Range.Fields.Update()
            except Exception:
                pass


def set_footer_page_numbers(
    doc,
    *,
    header_text: str | None = None,
    footer_prefix: str = "Halaman ",
    section_index: int = 1,
    number_style: int = 0,       # 0 = arabic, 2 = lowercase roman
    starting_number: int = 1,
    different_first_page: bool = True,
    unlink: bool = False,
) -> None:
    """Build a primary header/footer and a real PAGE field.

    This configures one section. For roman front matter plus arabic body, split
    the document into sections and call this once per section:

        set_footer_page_numbers(doc, section_index=1, number_style=2,
                                different_first_page=True)
        set_footer_page_numbers(doc, section_index=2, number_style=0,
                                different_first_page=False, unlink=True)

    The cover consumes the first number of its section; give the cover its own
    section if it must be unnumbered. Do not enable different-first-page on a
    body section: that blanks the first page of the chapter.
    """
    section = doc.Sections(section_index)
    if unlink:
        section.Headers(1).LinkToPrevious = False
        section.Footers(1).LinkToPrevious = False

    section.PageSetup.DifferentFirstPageHeaderFooter = different_first_page
    if different_first_page:
        section.Headers(2).Range.Text = ""
        section.Footers(2).Range.Text = ""

    if header_text:
        header = section.Headers(1)
        header.Range.Text = header_text
        header.Range.ParagraphFormat.Alignment = 1
        header.Range.Font.Name = "Arial"
        header.Range.Font.Size = 8.5
        header.Range.Font.Color = 0

    page_numbers = section.Footers(1).PageNumbers
    page_numbers.NumberStyle = number_style
    page_numbers.RestartNumberingAtSection = True
    page_numbers.StartingNumber = starting_number

    footer = section.Footers(1)
    footer.Range.Text = footer_prefix
    footer.Range.ParagraphFormat.Alignment = 1
    footer.Range.Font.Name = "Arial"
    footer.Range.Font.Size = 8.5
    footer.Range.Font.Color = 0

    rng = footer.Range
    rng.Collapse(0)
    field = doc.Fields.Add(Range=rng, Type=33)  # wdFieldPage
    field.Update()
    doc.Repaginate()
    _update_header_footer_fields(doc)


def export_pdf(doc, path: str | Path, *, update_fields: bool = True) -> Path:
    path = Path(path)

    if update_fields:
        doc.Application.Options.UpdateFieldsAtPrint = True
        doc.Fields.Update()
        if doc.TablesOfContents.Count:
            doc.TablesOfContents(1).Update()
    else:
        # The final export happens after list page numbers are frozen. Word's
        # update-at-print would refresh the TOC and invalidate them.
        doc.Application.Options.UpdateFieldsAtPrint = False

    _update_header_footer_fields(doc)
    doc.Repaginate()
    doc.ExportAsFixedFormat(
        OutputFileName=str(path),
        ExportFormat=17,  # wdExportFormatPDF
        OpenAfterExport=False,
        OptimizeFor=0,
        Range=0,
        From=1,
        To=doc.ComputeStatistics(2),
        Item=0,
        IncludeDocProps=True,
        KeepIRM=True,
        CreateBookmarks=0,
        DocStructureTags=True,
        BitmapMissingFonts=True,
        UseISO19005_1=False,
    )
    return path


def verify_pdf(path: str | Path, pages: tuple[int, ...] | None = None) -> None:
    reader = PdfReader(str(path))
    page_count = len(reader.pages)
    print("pages:", page_count)

    checks = pages or tuple(dict.fromkeys((1, 2, page_count)))
    all_text = []
    for page_number in checks:
        if page_number > page_count:
            continue
        text = (reader.pages[page_number - 1].extract_text() or "").strip()
        all_text.append(text)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        print(f"page {page_number}: first={lines[:2]} last={lines[-2:]}")

    print("tokens_left:", "[[" in "\n".join(all_text))


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        raise SystemExit("usage: python finalize_document.py report.docx")
    document = open_document(sys.argv[1])
    polish_tables(document)
    set_footer_page_numbers(document, header_text="OFFICIAL DOCUMENT")
    insert_toc(document)
    pages = stabilize_toc(document)
    document.Save()

    pdf = Path("final-check.pdf")
    export_pdf(document, pdf, update_fields=False)
    verify_pdf(pdf)
    print("finalized:", sys.argv[1], "pages:", pages)
