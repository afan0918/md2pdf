"""Configuration models for md2pdf."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ThemeName = Literal["tech-light", "compact"]
WideTableMode = Literal["scale", "auto-landscape"]


@dataclass
class ConvertConfig:
    """Options controlling Markdown to PDF conversion."""

    page_size: str = "A4"
    landscape: bool = False
    margin_top: str = "18mm"
    margin_bottom: str = "18mm"
    margin_left: str = "15mm"
    margin_right: str = "15mm"
    toc: bool = True
    toc_max_depth: int = 3
    theme: ThemeName = "tech-light"
    wide_table: WideTableMode = "scale"
    strict_mermaid: bool = False
    show_header: bool = True
    show_footer: bool = True
    header_title: str | None = None
    debug_html: bool = False
    timeout_ms: int = 60_000
