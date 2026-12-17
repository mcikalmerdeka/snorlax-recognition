# Word MCP Tool Quirks

Behavior verified against `word-mcp-live` 1.6.22 on Windows. Treat these as implementation facts, not preferences.

## Backup and `save_as`

`word_live_save(save_as=...)` renames the **active** document. After that, calls with `filename="original.docx"` fail because `find_document` looks for the original basename. Back up on disk instead:

```powershell
Copy-Item word.docx word.backup.docx
```

Use `save_as` only when you intend to switch the working document, then use the new name for every later call.

## Cursor and text

### `word_live_get_text` is not a document map

For large documents (200+ paragraphs) it returns only the first three pages. Never use its last index as an insertion cursor.

```python
info = await call("word_live_get_info", {"filename": doc})
count = info["paragraphs"]          # true 1-based paragraph count
await call("word_live_insert_paragraphs", {
    "filename": doc,
    "paragraphs": ["..."],
    "target_paragraph_index": count - 1,   # 0-based API
    "position": "after",
    "style": "Normal",
})
```

Use `word_live_get_page_text` to read specific pages, and COM `Paragraph.Range.Information(3)` for the page of a known paragraph when MCP does not expose it.

### Index bases differ

- `word_live_insert_paragraphs.target_paragraph_index`: **0-based**.
- `word_live_format_text`, `set_paragraph_spacing`, `insert_image`, `insert_cross_reference`, `add_bookmark`: **1-based**.
- `word_live_get_text` indices are 1-based.

Read back after the first insert and keep one convention in your builder.

## `insert_paragraphs` with `position="before"`

It reverses the list. This is an implementation artifact:

```python
# desired final order: A, B, C
await call("word_live_insert_paragraphs", {
    "paragraphs": ["C", "B", "A"],   # pass reversed
    "position": "before",
    ...
})
```

Prefer appending with `position="after"` and inserting front-to-back.

## Whole-document side effects

### `word_live_set_paragraph_spacing` with only a start paragraph

If `end_paragraph` is omitted, the tool applies the change to **every paragraph**:

```python
# WRONG: changes the whole document
await call("word_live_set_paragraph_spacing", {
    "start_paragraph": 24, "space_before_pt": 0, "space_after_pt": 6,
})

# RIGHT
await call("word_live_set_paragraph_spacing", {
    "start_paragraph": 24, "end_paragraph": 24,
    "space_before_pt": 0, "space_after_pt": 6,
})
```

`line_spacing_rule="multiple"` takes **points**, not a multiplier: 11 pt at 1.15 = `12.65`; 12 pt at 1.15 = `13.8`.

## Tables

### Diagonals: the X-border bug

`word_live_format_table(border_style="single")` loops Word border IDs `-1..-8`. IDs `-7` and `-8` are diagonal down/up, so every cell gets an X.

```python
table = doc.Tables(index)
for bid in (-7, -8):
    table.Borders(bid).LineStyle = 0
for cell in table.Range.Cells:
    for bid in (-7, -8):
        cell.Borders(bid).LineStyle = 0
```

### `cell_bold` ignores column 0

Column `0` means “all columns” in `cell_alignment`, but **not** in `cell_bold`. List every cell:

```python
"cell_bold": [[1, c, True] for c in range(1, cols + 1)]
```

### Widths need fixed autofit

The tool applies autofit before widths. Pass both in one call:

```python
{"autofit": "fixed", "column_widths": [150, 120, 167]}
```

`column_widths` are points. For A4 with 1.2/1.0 in left/right margins, the text width is **437 pt**; keep the total at or below that. The tool returns success without verifying that Word honored the widths.

### Table text font is independent of body font

`format_table` does not set font. Apply Times New Roman explicitly to the table range, captions, and sources:

```python
table.Range.Font.Name = "Times New Roman"
table.Range.Font.Size = 9
table.Range.Font.Color = 0
```

A table range can report mixed font/size because of the end-of-table mark; check actual cells if needed.

### Tables at the document end

`word_live_add_table(position="end")` appends before the final paragraph mark and leaves a trailing paragraph. `insert_text(position="end")` resolves to `Content.End - 1`, which can land inside the last cell; confirm a body paragraph follows before using it. For images, use an empty anchor paragraph and `wrapping="inline"` instead of relying on `position="end"` alone.

### Long tables

The MCP surface does not expose header-repeat or no-split controls, but COM does:

```python
table.Rows(1).HeadingFormat = True          # repeat header row on page breaks
table.Rows.AllowBreakAcrossPages = False    # do not split rows
table.Rows.Last.Range.ParagraphFormat.KeepWithNext = True  # keep source line
```

Keep the table plus caption plus source together. If they cannot fit, move the section start rather than leaving a lonely caption or source.

## Images

- `word_live_insert_image(paragraph_index=N)` inserts into paragraph N. If N is the caption, image and caption share a paragraph.
- Use an empty anchor paragraph:

```python
await append_paragraphs([""])
await call("word_live_insert_image", {
    "filename": doc,
    "image_path": path,
    "position": "end",
    "width_inches": 6.1,
    "alignment": "center",
    "wrapping": "inline",
})
await append_paragraphs([caption, source])
```

- `wrapping="inline"` is the only reliable option for a document flow. Floating shapes need manual anchoring.
- Cover images: insert at `position="start"` with width ~6.2 in; hide the first-page header/footer with `DifferentFirstPageHeaderFooter = True`.

## Style provenance

Built-in styles may be off-brand: `Heading 1` can be Arial 20 pt `#2F5496`, and `Normal` may have no explicit font. Paragraphs appended with `style="Heading 1"` inherit that style, and later direct formatting does not fix the underlying style for *new* content. Define `Normal`, `Heading 1`, `Heading 2`, and `Heading 3` through COM **before** appending, then use direct formatting only for exceptions.

## TOC

There is no live TOC tool. `add_table_of_contents` is a cross-platform python-docx tool that rewrites the file; do not use it on the open document.

If a TOC already exists, delete it before inserting the new field, or you will get two TOCs:

```python
for index in range(doc.TablesOfContents.Count, 0, -1):
    doc.TablesOfContents(index).Delete()
```

Insert a real field with one COM step:

```python
# Find the [[TOC]] paragraph
para = find_paragraph(doc, "[[TOC]]")
rng = para.Range
rng.MoveEnd(1, -1)          # keep paragraph mark
rng.Text = ""
rng.Collapse(1)
toc = doc.TablesOfContents.Add(rng, True, 1, 2, True, "", True, True)
toc.Update()
```

Rules:

- Chapter headings use Heading 1; sections use Heading 2.
- Front-matter headings (`DAFTAR ISI`, `KATA PENGANTAR`, `DAFTAR TABEL`, `DAFTAR GAMBAR`) must **not** use Heading 1/2, or they appear in the TOC.
- Updating the TOC can change its own length. Loop until stable:

```python
previous = None
for _ in range(5):
    doc.Repaginate()
    toc.Update()
    doc.Repaginate()
    signature = (doc.ComputeStatistics(2), toc.Range.Text)
    if signature == previous:
        break
    previous = signature
```

## Table/figure lists and page numbers

- The `Tabel X.X`/`Gambar X.X` entries are static text, not fields.
- Fill them only **after** the TOC is stable.
- Replacing a whole paragraph with `Range.Text = "..."` includes the paragraph mark and can merge/add paragraphs. Exclude it:

```python
rng = entry.Range
rng.MoveEnd(1, -1)          # exclude paragraph mark
rng.Text = f"{base_text} {page}"
```

- After the front matter stabilizes, clear accidental breaks on list entries:

```python
for para in list_entry_paragraphs:
    para.Format.PageBreakBefore = False
    para.Format.KeepWithNext = False
```

Leftover `PageBreakBefore` is what puts one entry alone on a new page.

## Footers and page numbers

`word_live_add_page_numbers(prefix="Halaman ")` deletes and rebuilds the footer, and `Footers(1).Range.Text` can return a cached value (often `Halaman 1` even on page 9). Do not trust COM text for proof.

Use a clean field and verify from PDF:

```python
section = doc.Sections(1)
section.PageSetup.DifferentFirstPageHeaderFooter = True
pn = section.Footers(1).PageNumbers
pn.RestartNumberingAtSection = True
pn.StartingNumber = 1

footer = section.Footers(1)
footer.Range.Text = "Halaman "
footer.Range.ParagraphFormat.Alignment = 1
rng = footer.Range
rng.Collapse(0)
field = doc.Fields.Add(rng, 33)   # wdFieldPage
field.Update()
doc.Repaginate()
```

Export and read the footer text with `pypdf`; that is the ground truth. If the field does not update, enter the footer pane (`ActivePane.View.SeekView = 4`), update, then return to the main document (`SeekView = 0`).

Update fields **before** the list-page freeze:

```python
doc.Application.Options.UpdateFieldsAtPrint = True
doc.Fields.Update()
if doc.TablesOfContents.Count:
    doc.TablesOfContents(1).Update()
doc.Repaginate()
```

For the final export after list page numbers are filled, turn update-at-print **off** and refresh only the header/footer fields:

```python
doc.Application.Options.UpdateFieldsAtPrint = False
for section in doc.Sections:
    for part in (section.Headers(1), section.Footers(1)):
        part.Range.Fields.Update()
doc.Repaginate()
```

If `UpdateFieldsAtPrint` stays on, Word can refresh the TOC during PDF export and invalidate the static list numbers you just wrote.

### Section-based page numbering

For roman front matter and arabic body numbering, use two sections. The real path is `doc.Sections(n).Footers(1).PageNumbers`, not `Section.PageNumbers`.

```python
# Front matter section: roman numbering, hide the cover's first-page parts.
doc.Sections(1).PageSetup.DifferentFirstPageHeaderFooter = True
front = doc.Sections(1).Footers(1).PageNumbers
front.NumberStyle = 2                  # wdPageNumberStyleLowercaseRoman
front.RestartNumberingAtSection = True
front.StartingNumber = 1

# Body section: unlink before writing, then use arabic numbering.
body_section = doc.Sections(2)
body_section.Headers(1).LinkToPrevious = False
body_section.Footers(1).LinkToPrevious = False
body_section.PageSetup.DifferentFirstPageHeaderFooter = False
body = body_section.Footers(1).PageNumbers
body.NumberStyle = 0                  # wdPageNumberStyleArabic
body.RestartNumberingAtSection = True
body.StartingNumber = 1
```

The cover consumes the first number in its section: if the cover and title page share section 1, the title page is “ii”, not “i”. Put the cover in its own section if it must be unnumbered. For a body section, keep `DifferentFirstPageHeaderFooter = False`; otherwise the first page of the body loses its header/footer. Verify numbering from the PDF.

## Page placement diagnostics

- Page: `Range.Information(3)` (wdActiveEndPageNumber).
- Vertical position: `Range.Information(6)` (points from page top).
- Caption/table orphan check: compare `caption.Range.Information(3)` with `table.Rows(1).Range.Information(3)`.
- Figure orphan check: compare `InlineShape.Range.Information(3)` with the caption page.
- `word_live_diagnose_layout` is useful for `keep_with_next` chains, but it does not replace a PDF check.

## PDF verification

```python
doc.ExportAsFixedFormat(
    OutputFileName=str(pdf_path),
    ExportFormat=17,          # wdExportFormatPDF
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
```

Then use `pypdf.PdfReader(pdf).pages` to:
- confirm footer numbers on selected pages;
- find TOC entries and compare them with actual chapter pages;
- find the `Tabel`/`Gambar` list entries and compare them with actual asset pages;
- confirm the page count and that there are no single-entry list pages.
