"""Reusable async client for the live Word MCP server.

The client keeps one stdio session open for the whole build. That matters:
paragraph indices shift after every insert, and reconnecting does not reset
Word's state.

Usage:
    async with WordMCP("report.docx") as word:
        await word.append_paragraphs(["BAB I PENDAHULUAN"], style="Heading 1")
        await word.append_paragraphs(["Body text ..."])
        await word.add_table(
            caption="Tabel 1.1  Contoh",
            headers=["Uraian", "2024", "2025"],
            rows=[["Indikator A", "10,0", "10,5"]],
            widths=[240, 100, 100],
            source="Sumber: Data ilustratif, 2026",
        )
        await word.add_figure(
            path="images/fig-1.png",
            caption="Gambar 1.1  Contoh",
            source="Sumber: Data ilustratif, 2026",
            width_inches=6.1,
        )
        await word.save()

TOC, footer page numbers, and list-page updates need direct COM; see
``finalize_document.py`` in this directory.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


class WordMCP:
    def __init__(
        self,
        document: str,
        *,
        server: str | None = None,
        cwd: str | Path | None = None,
        author: str = "Document Author",
        initials: str = "DA",
    ) -> None:
        self.document = document
        self.cwd = Path(cwd or Path.cwd())
        self.server = Path(server) if server else self.cwd / ".venv" / "Scripts" / "word-mcp-live.exe"
        self.author = author
        self.initials = initials
        self.client: Client | None = None

    async def __aenter__(self) -> "WordMCP":
        transport = StdioTransport(
            command=str(self.server),
            args=[],
            cwd=str(self.cwd),
            env={
                "MCP_AUTHOR": self.author,
                "MCP_AUTHOR_INITIALS": self.initials,
            },
        )
        self.client = Client(transport, timeout=600)
        await self.client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.client is not None:
            await self.client.__aexit__(exc_type, exc, tb)

    async def call(self, tool: str, **arguments):
        if self.client is None:
            raise RuntimeError("Use WordMCP as an async context manager.")
        arguments.setdefault("filename", self.document)
        result = await self.client.call_tool(tool, arguments)
        raw = result.content[0].text if result.content else "{}"
        data = json.loads(raw)
        if not (data.get("success") or data.get("ok")):
            raise RuntimeError(f"{tool} failed: {raw}")
        return data

    async def info(self) -> dict:
        return await self.call("word_live_get_info")

    async def paragraph_count(self) -> int:
        # get_text truncates to the first 3 pages on large documents.
        return int((await self.info())["paragraphs"])

    async def append_paragraphs(self, texts: list[str], *, style: str = "Normal") -> int:
        """Append after the last paragraph; return the 1-based first index."""
        last = await self.paragraph_count()
        await self.call(
            "word_live_insert_paragraphs",
            paragraphs=texts,
            target_paragraph_index=last - 1,  # 0-based API
            position="after",
            style=style,
        )
        return last + 1

    async def format_range(
        self,
        start: int,
        *,
        end: int | None = None,
        font: str | None = None,
        size: float | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        color: str | None = None,
        align: str | None = None,
        page_break: bool | None = None,
        style_name: str | None = None,
    ) -> dict:
        args = {
            "start_paragraph": start,
            "end_paragraph": end or start,
            "font_name": font,
            "font_size": size,
            "bold": bold,
            "italic": italic,
            "font_color": color,
            "paragraph_alignment": align,
            "page_break_before": page_break,
            "style_name": style_name,
        }
        return await self.call(
            "word_live_format_text",
            **{key: value for key, value in args.items() if value is not None},
        )

    async def spacing(
        self,
        start: int,
        *,
        end: int | None = None,
        before: float = 0,
        after: float = 0,
        line: float | None = None,
        keep: bool = False,
    ) -> dict:
        args = {
            "start_paragraph": start,
            "end_paragraph": end or start,  # never omit end: lone start edits the whole doc
            "space_before_pt": before,
            "space_after_pt": after,
            "keep_with_next": keep,
        }
        if line is not None:
            args["line_spacing"] = line
            args["line_spacing_rule"] = "multiple"
        return await self.call("word_live_set_paragraph_spacing", **args)

    async def add_table(
        self,
        *,
        caption: str,
        headers: list[str],
        rows: list[list[str]],
        widths: list[float],
        source: str,
    ) -> None:
        cap = await self.append_paragraphs([caption])
        await self.format_range(cap, font="Times New Roman", size=9, bold=True, align="left")
        await self.spacing(cap, before=10, after=4, line=10.5, keep=True)

        data = [headers] + rows
        await self.call(
            "word_live_add_table",
            rows=len(data),
            cols=len(headers),
            position="end",
            data=data,
            style="Table Grid",
            autofit="window",
        )
        await self.call(
            "word_live_format_table",
            table_index=-1,
            border_style="single",
            cell_bold=[[1, c, True] for c in range(1, len(headers) + 1)],
            cell_alignment=[[0, 0, "center"], [0, 1, "left"]],
            column_widths=widths,
            table_alignment="left",
            autofit="fixed",
            cell_shading=[[1, 0, "#D9E2F3"]],
        )
        src = await self.append_paragraphs([source])
        await self.format_range(src, font="Times New Roman", size=8, italic=True, align="left")
        await self.spacing(src, before=2, after=10, line=9.5)
        # Run polish_tables() after the build for TNR table fonts and the
        # diagonal-border cleanup; format_table sets borders -7/-8 as diagonals.

    async def add_figure(
        self,
        *,
        path: str,
        caption: str,
        source: str,
        width_inches: float = 6.1,
    ) -> None:
        await self.append_paragraphs([""])  # anchor paragraph
        await self.call(
            "word_live_insert_image",
            image_path=path,
            position="end",
            width_inches=width_inches,
            alignment="center",
            wrapping="inline",
        )
        cap = await self.append_paragraphs([caption])
        await self.format_range(cap, font="Times New Roman", size=9, bold=True, align="center")
        await self.spacing(cap, before=4, after=2, line=10.5, keep=True)
        src = await self.append_paragraphs([source])
        await self.format_range(src, font="Times New Roman", size=8, italic=True, align="center")
        await self.spacing(src, before=0, after=10, line=9.5)

    async def save(self, *, save_as: str | None = None) -> dict:
        return await self.call("word_live_save", save_as=save_as)
