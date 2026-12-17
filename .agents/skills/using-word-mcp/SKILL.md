---
name: using-word-mcp
description: "Use when creating, editing, formatting, or verifying a Microsoft Word .docx through the word-mcp-live / word-mcp MCP server on Windows — long official reports, headings, tables, images, TOC, table/figure lists, page numbers, or live edits. Triggers: word-mcp-live, word_live_*, Word MCP, .docx, live Word editing."
compatibility: Windows + Microsoft Word + Python 3.11+ + word-mcp-live + pywin32 + pypdf.
metadata:
  version: "0.1.0"
---

# Using Word MCP

## Overview

`word-mcp-live` edits the **open** Word document through COM. It is stateful: paragraph indices shift, some tools mutate more than their names suggest, and there is no TOC tool. Build long documents with one scripted MCP session, append front-to-back, then run a deterministic formatting and finalization pass. Treat the exported **PDF** as the ground truth for pagination and footer numbers.

This skill covers the traps that cost the most time: cursor drift, silent whole-document mutations, diagonal table borders, TOC/page-number feedback loops, and image/caption splitting.

## When to use

- Building a long official report, policy paper, annual report, or statistical publication in an open `.docx`.
- Adding headings, tables, charts, images, a TOC, table/figure lists, headers, footers, or page numbers.
- Editing a document live while the user watches it in Word.
- Debugging layout issues such as orphaned captions, single-entry list pages, wrong page numbers, or odd table borders.

**Do not use** for closed-file batch generation where `python-docx` is enough, or on macOS/Linux (the live tools are Windows COM only).

## Preflight

1. Install and configure the server once:
   ```json
   "word": {
     "type": "local",
     "command": ["uv", "run", "--directory", "<repo>", "word-mcp-live"],
     "environment": {"MCP_AUTHOR": "Your Name", "MCP_AUTHOR_INITIALS": "YN"}
   }
   ```
2. Confirm Word is running and the target is open:
   - `word_live_list_open`
   - `word_live_get_info` → `pages`, `paragraphs`, `tables`, `saved`
3. If the document already has content, back it up on disk with `Copy-Item` (or `cp`). Do **not** use `word_live_save(save_as=...)` for backup: it renames the open document and later `filename="..."` lookups fail.
4. Inspect the existing structure: `TablesOfContents.Count`, `Tables.Count`, `InlineShapes.Count`. Plan edits, not duplicates.
5. Decide the TOC approach before writing front matter. There is no TOC tool; use one COM `TablesOfContents.Add` step (see references).

## Editing an existing document

- Read-only preflight first; do not rebuild blindly over a draft.
- Delete existing `TablesOfContents` fields before inserting a new one, or you will create a second TOC.
- If list entries already exist, clear their page numbers, `PageBreakBefore`, and `KeepWithNext` before refilling.
- If the document is a draft, trim/reflow it; appending a second document creates duplicate headings, lists, and TOC entries.
- Update static page-count text (for example “viii + 28 halaman”) only after the final pagination is known.

## Build loop

1. **Generate assets outside Word** — charts via matplotlib, images via the image generator. This keeps the Word pass deterministic.
2. **Connect once.** Use FastMCP `Client` + `StdioTransport` and keep the session open for the whole build. A new process per tool call loses context and is slow. See `examples/word_mcp_client.py`.
3. **Append front-to-back.** Never precompute indices. Immediately before each block:
   ```python
   count = get_info()["paragraphs"]
   insert_paragraphs(target_paragraph_index=count - 1, position="after")
   ```
   The target is 0-based; most formatting tools are 1-based.
4. **Define styles before appending.** Set `Normal`, `Heading 1`, `Heading 2`, and `Heading 3` in COM first. Built-in `Heading 1` can be Arial 20 pt `#2F5496`, and `Normal` may have no explicit font; paragraphs that inherit those styles will silently ignore your later direct formatting. Page breaks belong on the first paragraph of a chapter (`PageBreakBefore`), not in a separate break paragraph.
5. **Tables:** caption above, table, source below. Format with `autofit="fixed"` and explicit `column_widths` in the same call. Set `Rows(1).HeadingFormat = True`, `Rows.AllowBreakAcrossPages = False`, and keep the last row with the source paragraph.
6. **Figures:** append an empty anchor paragraph, insert the image inline into it, then append the caption and source. Never target the caption paragraph with `paragraph_index` — the image lands inside it.
7. **Format once, then override.** Apply body typography to the whole document, then override headings, tables, captions, and front matter by recorded paragraph indices.
8. **Finalize in flow order:** finish table layout and header/footer first. Insert and stabilize the TOC, then fill table/figure list page numbers. For the final export, call `export_pdf(..., update_fields=False)`: it disables `UpdateFieldsAtPrint` and refreshes only header/footer fields. If you export before filling the lists, set `UpdateFieldsAtPrint = True` and update fields/TOC first.
9. **Verify against the PDF**, not against cached COM footer text.

## Non-negotiable rules

| Operation | Rule |
|---|---|
| Cursor / paragraph count | Use `word_live_get_info()["paragraphs"]`. `word_live_get_text` truncates to the first 3 pages on large documents. |
| `word_live_set_paragraph_spacing` | Always pass `start_paragraph` **and** `end_paragraph`. A lone start applies the change to the entire document. |
| `word_live_insert_paragraphs` with `position="before"` | It inserts the list in reverse order. Pass a reversed list. |
| `word_live_format_table` `cell_bold` | Column `0` is ignored. List every column explicitly. |
| `word_live_format_table` borders | It applies the style to Word border IDs `-7` (diagonal down) and `-8` (diagonal up), producing an X in every cell. Clear both after formatting. |
| Table text | Times New Roman 9, black. Captions Times New Roman 9 bold; sources Times New Roman 8 italic. |
| Headings / captions / body | Black, not navy. Color only table-header shading or deliberate emphasis. |
| TOC | No MCP tool. Insert a real `TOC` field via COM and update it until its text and page count stop changing. |
| Table/figure list page numbers | Fill after the TOC is stable. Replace text with `Range.MoveEnd(1, -1)` first, or you add an extra paragraph mark. |
| Daftar Tabel/Gambar entries | Clear `PageBreakBefore` and `KeepWithNext` on entries. Leftover breaks put one entry on its own page. |
| Footer page numbers | COM `Range.Text` can return a cached value. Export to PDF and read the footer with `pypdf`. |
| Images | Inline only; width ~6.1 in for A4 text; preserve aspect ratio. Non-inline shapes are hard to pin. |
| `insert_text(position="end")` | Avoid when the last block is a table; it can land inside the last cell. Ensure the document ends with a body paragraph. |
| Long tables | `Rows(1).HeadingFormat = True`; `Rows.AllowBreakAcrossPages = False`; keep the last row with the source paragraph. |
| Export / fields | Set `Application.Options.UpdateFieldsAtPrint = True` before the TOC freeze. For the final export after list page numbers are filled, set it **false** and refresh only header/footer fields. |
| Backup | Use a disk copy, not `save_as`; `save_as` renames the active document. |

## Typography quick reference

- A4 (8.27 × 11.69 in); margins ~1 in top/bottom, 1.2 in left, 1 in right.
- Text box: 9.69 × 6.07 in (437 pt wide). Plan **~500–600 words/page** at 11 pt, then calibrate from one measured page.
- Body: Times New Roman 11, justified, 1.15 lines (12.65 pt; 13.8 pt is the 12 pt value), 6 pt after.
- H1: Arial 16 bold black; page break before. H2: Arial 12 bold black. H3: Arial 11 bold black.
- Table cells: Times New Roman 9; header row bold, light shading allowed (`#D9E2F3`).
- Table caption: Times New Roman 9 bold, left, above. Source: Times New Roman 8 italic, below.
- Figure caption: Times New Roman 9 bold, centered, below. Source: Times New Roman 8 italic.
- Charts: 1536×1024 landscape; cover: 1024×1536 portrait; width 6.1–6.2 in.

## Verification checklist

- `word_live_get_info`: pages, words, tables, paragraphs, `saved`.
- `word_live_list_revisions` and `word_live_get_comments`: expect none unless intentional.
- COM: `InlineShapes.Count`, `Tables.Count`, `TablesOfContents.Count` (exactly one).
- `Table.Borders(-7).LineStyle == 0` and `Borders(-8).LineStyle == 0`.
- `Table.Rows(1).HeadingFormat == True` and `Table.Rows.AllowBreakAcrossPages == False` for multi-page tables.
- `TablesOfContents(1).Range.Text` contains the expected chapter page numbers.
- Static metadata (page count, catalog/ISSN, “viii + N halaman”) matches the final document.
- Export to PDF and confirm:
  - footer numbers on several pages (`pypdf`);
  - each TOC entry matches the actual page;
  - every table/figure list entry matches the actual asset page;
  - no single-entry list pages;
  - page count and image count are within limits.
- Open the saved `.docx` with `python-docx` to confirm it is a valid package.

## Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Later tables appear in the middle of earlier chapters | Cursor came from `get_text` after 200+ paragraphs | Use `get_info()["paragraphs"]` |
| Every paragraph has 18 pt before / keep-with-next | `set_paragraph_spacing` called with only `start_paragraph` | Always pass `end_paragraph` |
| Header order is reversed | `insert_paragraphs(position="before")` reverses the list | Pass `reversed(list)` |
| Header cells are not bold | `cell_bold` used column `0` | List each column: `[1,1,true]`, `[1,2,true]`, … |
| X-shaped diagonal borders in every table cell | `format_table` set border IDs `-7`/`-8` | Set both to `LineStyle = 0` at table and cell level |
| TOC page numbers are off by 1–3 | TOC updated before it grew to its final length | Update TOC in a loop until `(page_count, toc_text)` is stable |
| One list entry sits alone on a page | Leftover `PageBreakBefore` / `KeepWithNext` on the entry | Clear both on every Daftar Tabel/Gambar entry |
| List page numbers are stale | Updated before the TOC stabilized | TOC first, then list numbers; do not update TOC after |
| Footer shows “Halaman 1” everywhere | COM read a cached footer field | Verify with PDF export; rebuild the PAGE field in the footer pane if needed |
| Table font differs from body | `format_table`/table range left at Arial | Set table/caption/source fonts to Times New Roman explicitly |
| Image shares a paragraph with its caption | Image inserted with `paragraph_index` at the caption | Insert into an empty anchor paragraph, then add the caption after |
| Table caption is on one page, table on the next | Table has no room; caption `keep_with_next` not set | Keep caption with table; format tables before final pagination |

## Supporting files

- `references/tool-quirks.md` — exact tool behavior, border IDs, TOC/list fixed-point procedure, PDF verification snippets.
- `references/official-doc-formatting.md` — A4 report typography, table/image/caption layout, page-break rules.
- `examples/word_mcp_client.py` — reusable async MCP client with append/table/figure/format helpers.
- `examples/finalize_document.py` — COM TOC/header/footer/list-page finalizer and PDF verifier.
