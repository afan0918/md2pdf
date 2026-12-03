"""Assemble self-contained HTML documents using Jinja2 templates and Pygments CSS."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from md2pdf.config import ConvertConfig
from md2pdf.markdown_parser import ParsedDocument, get_pygments_css

_ASSETS_DIR = Path(__file__).parent / "assets"
_JINJA_ENV = Environment(
    loader=FileSystemLoader(str(_ASSETS_DIR / "templates")),
    autoescape=select_autoescape(["html", "xml"]),
)


def _read_asset(rel_path: str) -> str:
    return (_ASSETS_DIR / rel_path).read_text(encoding="utf-8")


def build_html(doc: ParsedDocument, config: ConvertConfig) -> str:
    """Build a complete self-contained HTML string ready for Chromium rendering."""
    css_parts = [
        _read_asset("css/base.css"),
        get_pygments_css("friendly"),
    ]
    if config.theme == "compact":
        css_parts.append(_read_asset("css/compact.css"))

    orientation = "landscape" if config.landscape else "portrait"
    css_parts.append(
        f"@page {{\n"
        f"  size: {config.page_size} {orientation};\n"
        f"  margin: {config.margin_top} {config.margin_right} {config.margin_bottom} {config.margin_left};\n"
        f"}}\n"
    )

    mermaid_js_uri: str | None = None
    if doc.mermaid_count > 0:
        local_mermaid = (_ASSETS_DIR / "js" / "mermaid.min.js").resolve()
        mermaid_js_uri = (
            local_mermaid.as_uri()
            if local_mermaid.exists()
            else "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"
        )

    template = _JINJA_ENV.get_template("report.html.j2")
    return template.render(
        doc=doc,
        config=config,
        today=date.today().isoformat(),
        combined_css="\n".join(css_parts),
        mermaid_js_uri=mermaid_js_uri,
        layout_fix_js=_read_asset("js/layout_fix.js"),
    )
