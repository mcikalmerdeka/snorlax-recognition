# Official Document Formatting for Word MCP

Use this as the default spec for government, institutional, and corporate reports built with the live Word server. Adapt sizes only when the user or brand guide requires it.

## Page

- A4: 8.27 × 11.69 in (21.0 × 29.7 cm).
- Portrait; single column.
- Margins: top 1.0 in, bottom 1.0 in, left 1.2 in, right 1.0 in. Use 1.2–1.4 in left if the document will be bound.
- Running header and footer inside the margins; cover page has neither (`DifferentFirstPageHeaderFooter = True`).

## Page budget

A4 with 1 in top/bottom and 1.2/1 in left/right margins gives:

- text height: **9.69 in** (11.69 − 2.0);
- text width: **6.07 in = 437 pt** (8.27 − 1.2 − 1.0).

Use these estimates for planning, then measure after chapter 4 and trim prose if needed:

- dense body prose: **~500–600 words per page** at Times New Roman 11 / 1.15; calibrate from one measured page before committing to a page target;
- figure block: **~4.5 in** including 6.1 in-wide image, caption, source, and spacing;
- table block: **~2.4 in** for 8–10 rows including caption and source;
- front matter: **8–10 pages** depending on TOC and list length (cover, title, team, preface, TOC 1–2, Daftar Tabel, Daftar Gambar, abbreviations).

Example 25-page target: 9 front matter + 10 prose + 4 figure blocks + 2 table blocks = 25.

Do not count on shrinking fonts at the end; reflow or trim content instead.

## Type

| Element | Font | Size | Weight | Color | Alignment |
|---|---|---|---|---|---|
| Body | Times New Roman | 11 | regular | black | justified |
| H1 / chapter | Arial | 16 | bold | black | left, page break before |
| H2 / section | Arial | 12 | bold | black | left |
| H3 / subsection | Arial | 11 | bold | black | left |
| Table caption | Times New Roman | 9 | bold | black | left, above table |
| Table cells | Times New Roman | 9 | regular; header bold | black | first column left, numbers center |
| Table source | Times New Roman | 8 | italic | black | left, below table |
| Figure caption | Times New Roman | 9 | bold | black | centered, below image |
| Figure source | Times New Roman | 8 | italic | black | centered |
| Header / footer | Arial | 8.5 | regular | black | header centered; footer number centered |

- Body: 1.15 line spacing = 13.8 pt for 12 pt; 12.65 pt for 11 pt. Space after 6 pt.
- H1: space before 0, after 12; keep with next.
- H2: space before 14, after 6; keep with next.
- H3: space before 10, after 4; keep with next.
- Table cells: single spacing; 0–2 pt after; no `keep_with_next` on body rows.
- Do not justify headings or captions.

## Color

Default to **black text**. Color is reserved for:

- table header shading, e.g. `#D9E2F3`;
- a single accent in charts or key figures;
- a deliberate emphasis background.

Do not use navy or blue for headings, captions, page numbers, or body text.

## Tables

- Caption above: `Tabel <chapter>.<n>  <title>`.
- Source below: `Sumber: <source>, <year>`.
- Widths in points; total **≤ 437 pt** for A4 with 1.2/1.0 in left/right margins. Do not follow an old 450–455 pt width table into the narrower layout.
- Format with `autofit="fixed"` and `column_widths` in the same call.
- Header row bold, light shading, no diagonal borders.
- Use 1 decimal for percentages and 0–1 decimals for counts; Indonesian formatting uses comma decimal and dot thousands.
- Set `Rows(1).HeadingFormat = True` so the header repeats if the table crosses a page.
- Set `Rows.AllowBreakAcrossPages = False` to avoid split rows.
- Set the last row’s `ParagraphFormat.KeepWithNext = True` so the `Sumber:` line stays with the table.
- If a table cannot fit below its caption, move the caption **and** table together; do not leave the caption alone.

## Images

| Use | Aspect | Pixels | Insert width |
|---|---|---|---|
| Cover | 2:3 portrait | 1024 × 1536 | 6.2 in |
| Chart / exhibit | 3:2 landscape | 1536 × 1024 | 6.1 in |
| Square schematic | 1:1 | 1024 × 1024 | 5.0–5.5 in |

- Inline placement only; center the image paragraph.
- Empty anchor paragraph → image → caption → source.
- Caption below: `Gambar <chapter>.<n>  <title>`.
- Source below, 8 pt italic.
- Keep the image and caption together; if they cannot fit, start a new page before the section rather than leaving the image alone at the top of the next page.

## Page breaks and pagination

- Page break before: cover→title, title→front matter, each front-matter section, each chapter, references, appendix.
- No page break before: subsections, table/figure captions, list entries.
- Never put `keep_with_next` on every paragraph; `diagnose_layout` flags chains of ≥5 and the layout can dump a whole block onto the next page.
- Lists (`Daftar Tabel`, `Daftar Gambar`) are static text. Keep all entries on their normal list page; clear `PageBreakBefore` and `KeepWithNext` on entries.
- TOC entries come from Heading 1/2 only. Front-matter headings must use direct formatting, not Heading styles.
- Fill list page numbers only after the TOC is stable. Do not update the TOC after filling list numbers unless you also recompute the list numbers.

## Front matter order

1. Cover image (no header/footer)
2. Title page: institution, title, subtitle, volume/year, catalog/ISSN/publication number, publisher, disclaimer
3. Tim Penyusun
4. Kata Pengantar
5. Daftar Isi (TOC field)
6. Daftar Tabel
7. Daftar Gambar
8. Daftar Singkatan
9. Chapters
10. Daftar Pustaka
11. Lampiran / Glosarium

## Data and disclaimers

- If data is illustrative, put a prominent disclaimer on the title page and in the preface: “DOKUMEN DEMONSTRASI. Seluruh angka merupakan data ilustratif dan tidak merepresentasikan statistik resmi.”
- Do not include logos, coats of arms, seals, signatures, or QR codes unless the user supplies an approved asset.
- Do not invent official publication numbers or ISSNs; mark them as illustrative.

## Final verification

- Page count and image count within the stated limits.
- Static metadata (page count, catalog/ISSN, “viii + N halaman”) matches the final document.
- All body/table text black; table cells/captions/sources Times New Roman.
- Table caption, table, and source on the same page.
- Figure image, caption, and source on the same page.
- TOC page numbers and list page numbers match the PDF.
- No `[[token]]` placeholders remain.
- Header/footer suppressed on cover.
- `python-docx` can open the saved file; `word_live_get_info.saved == true`.
