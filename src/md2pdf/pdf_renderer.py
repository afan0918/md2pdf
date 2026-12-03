"""Playwright Chromium PDF rendering engine with clickable TOC page numbers and PDF sidebar outline."""

from __future__ import annotations

import html
import io
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Playwright, sync_playwright
from pypdf import PdfReader, PdfWriter

from md2pdf.config import ConvertConfig
from md2pdf.html_builder import build_html
from md2pdf.markdown_parser import TocItem, parse_markdown


@dataclass
class RenderResult:
    """Summary of a single Markdown-to-PDF conversion."""

    input_path: Path
    output_path: Path
    mermaid_total: int = 0
    mermaid_rendered: int = 0
    mermaid_errors: list[dict[str, Any]] = field(default_factory=list)
    tables_total: int = 0
    tables_adjusted: int = 0
    outline_count: int = 0
    debug_html_path: Path | None = None


def _build_header_template(title: str, enabled: bool) -> str:
    if not enabled:
        return "<div></div>"
    safe_title = html.escape(title)
    return (
        '<div style="width:100%; font-family:\'Segoe UI\',\'Microsoft JhengHei\',sans-serif; '
        'font-size:7.5pt; color:#94a3b8; padding:0 15mm; display:flex; '
        'justify-content:space-between; align-items:center;">'
        f'<span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:80%;">{safe_title}</span>'
        '<span style="color:#cbd5e1;">Technical Report</span>'
        "</div>"
    )


def _build_footer_template(enabled: bool) -> str:
    if not enabled:
        return "<div></div>"
    return (
        '<div style="width:100%; font-family:\'Segoe UI\',\'Microsoft JhengHei\',sans-serif; '
        'font-size:7.5pt; color:#94a3b8; padding:0 15mm; display:flex; '
        'justify-content:flex-end; align-items:center;">'
        '<span>Page <span class="pageNumber"></span> / <span class="totalPages"></span></span>'
        "</div>"
    )


def _extract_anchor_pages(reader: PdfReader) -> dict[str, int]:
    """Map HTML anchor IDs (without leading '/') to 0-based PDF page indices."""
    anchor_pages: dict[str, int] = {}
    for name, dest in reader.named_destinations.items():
        page_num = reader.get_destination_page_number(dest)
        if page_num is not None:
            key = str(name).lstrip("/")
            anchor_pages[key] = page_num
    return anchor_pages


def _write_pdf_with_outline(
    pdf_bytes: bytes,
    out_path: Path,
    toc_items: list[TocItem],
    *,
    include_toc_bookmark: bool,
) -> int:
    """Attach hierarchical PDF sidebar bookmarks (Outline) and open-outline PageMode."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    anchor_pages = _extract_anchor_pages(reader)

    writer = PdfWriter()
    writer.append(reader)

    count = 0
    if include_toc_bookmark and len(reader.pages) > 0:
        writer.add_outline_item(title="目錄 / Table of Contents", page_number=0)
        count += 1

    # Maintain a stack of (heading_level, outline_ref) for proper nesting
    stack: list[tuple[int, Any]] = []
    for item in toc_items:
        page_idx = anchor_pages.get(item.anchor)
        if page_idx is None:
            continue
        while stack and stack[-1][0] >= item.level:
            stack.pop()
        parent = stack[-1][1] if stack else None
        ref = writer.add_outline_item(title=item.title, page_number=page_idx, parent=parent)
        stack.append((item.level, ref))
        count += 1

    if count > 0:
        writer.page_mode = "/UseOutlines"

    with out_path.open("wb") as f:
        writer.write(f)
    return count


class PdfRenderer:
    """Reusable Headless Chromium renderer for single or batch PDF generation."""

    def __init__(self) -> None:
        self._pw: Playwright | None = None
        self._browser: Browser | None = None

    def __enter__(self) -> PdfRenderer:
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._pw is not None:
            self._pw.stop()
            self._pw = None

    def convert_file(
        self,
        input_path: Path,
        output_path: Path,
        config: ConvertConfig | None = None,
    ) -> RenderResult:
        """Convert a Markdown file to PDF with clickable TOC and PDF sidebar bookmarks."""
        if self._browser is None:
            raise RuntimeError("PdfRenderer must be used as a context manager (`with PdfRenderer() as r:`).")

        cfg = config or ConvertConfig()
        src_path = input_path.resolve()
        out_path = output_path.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        markdown_text = src_path.read_text(encoding="utf-8")
        parsed = parse_markdown(
            markdown_text,
            source_path=src_path,
            toc_max_depth=cfg.toc_max_depth,
        )
        full_html = build_html(parsed, cfg)

        debug_html_path: Path | None = None
        if cfg.debug_html:
            debug_html_path = out_path.with_suffix(".debug.html")
            debug_html_path.write_text(full_html, encoding="utf-8")

        viewport_w = 1000 if cfg.landscape else 794
        viewport_h = 794 if cfg.landscape else 1123
        content_w_px = 920 if cfg.landscape else 680
        max_diagram_h_px = 580 if cfg.landscape else 860

        with tempfile.TemporaryDirectory(prefix="md2pdf_") as tmp_dir:
            tmp_html = Path(tmp_dir) / "render.html"
            tmp_html.write_text(full_html, encoding="utf-8")

            context = self._browser.new_context(
                viewport={"width": viewport_w, "height": viewport_h},
                device_scale_factor=2,
            )
            try:
                page = context.new_page()
                page.goto(tmp_html.as_uri(), wait_until="load", timeout=cfg.timeout_ms)
                page.emulate_media(media="print")

                report = page.evaluate(
                    "async (opts) => await window.__md2pdfPrepare(opts)",
                    {
                        "wideTableMode": cfg.wide_table,
                        "maxDiagramHeightPx": max_diagram_h_px,
                        "contentWidthPx": content_w_px,
                    },
                )

                mermaid_errors = report.get("mermaidErrors", [])
                if cfg.strict_mermaid and mermaid_errors:
                    details = "; ".join(
                        f"Diagram #{e['index']}: {e['message']}" for e in mermaid_errors
                    )
                    raise RuntimeError(f"Mermaid render error(s) in strict mode: {details}")

                header_title = cfg.header_title or parsed.title
                pdf_kwargs: dict[str, Any] = {
                    "format": cfg.page_size,
                    "landscape": cfg.landscape,
                    "print_background": True,
                    "prefer_css_page_size": True,
                    "display_header_footer": cfg.show_header or cfg.show_footer,
                    "header_template": _build_header_template(header_title, cfg.show_header),
                    "footer_template": _build_footer_template(cfg.show_footer),
                    "margin": {
                        "top": cfg.margin_top,
                        "bottom": cfg.margin_bottom,
                        "left": cfg.margin_left,
                        "right": cfg.margin_right,
                    },
                }

                # Pass 1: render PDF bytes to discover exact page numbers of all anchors
                pdf_bytes = page.pdf(**pdf_kwargs)

                # Pass 2 (fast, reuses already-rendered DOM): fill exact page numbers into Page 1 TOC
                if cfg.toc and parsed.toc_items:
                    anchor_pages = _extract_anchor_pages(PdfReader(io.BytesIO(pdf_bytes)))
                    page_num_map = {k: str(v + 1) for k, v in anchor_pages.items()}
                    page.evaluate(
                        """(map) => {
                            document.querySelectorAll('.toc-page-num[data-anchor]').forEach((el) => {
                                const key = el.getAttribute('data-anchor');
                                if (key && map[key]) el.textContent = map[key];
                            });
                        }""",
                        page_num_map,
                    )
                    pdf_bytes = page.pdf(**pdf_kwargs)

                outline_count = _write_pdf_with_outline(
                    pdf_bytes,
                    out_path,
                    parsed.toc_items,
                    include_toc_bookmark=cfg.toc,
                )
            finally:
                context.close()

        return RenderResult(
            input_path=src_path,
            output_path=out_path,
            mermaid_total=report.get("mermaidTotal", 0),
            mermaid_rendered=report.get("mermaidRendered", 0),
            mermaid_errors=mermaid_errors,
            tables_total=report.get("tablesTotal", 0),
            tables_adjusted=report.get("tablesAdjusted", 0),
            outline_count=outline_count,
            debug_html_path=debug_html_path,
        )


def convert_markdown_to_pdf(
    input_path: Path,
    output_path: Path | None = None,
    config: ConvertConfig | None = None,
) -> RenderResult:
    """Convenience wrapper to convert a single Markdown file to PDF."""
    out = output_path or input_path.with_suffix(".pdf")
    with PdfRenderer() as renderer:
        return renderer.convert_file(input_path, out, config)
