"""Integration tests for md2pdf conversion."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from md2pdf.config import ConvertConfig
from md2pdf.markdown_parser import parse_markdown
from md2pdf.pdf_renderer import convert_markdown_to_pdf

FIXTURE_MD = Path(__file__).parent / "fixtures" / "sample_heavy.md"


def test_parse_markdown_extracts_metadata_toc_and_mermaid() -> None:
    text = FIXTURE_MD.read_text(encoding="utf-8")
    doc = parse_markdown(text, source_path=FIXTURE_MD, toc_max_depth=3)

    assert doc.has_frontmatter is True
    assert doc.title == "分散式資料平台架構評估與遷移報告"
    assert doc.mermaid_count == 4
    assert len(doc.toc_items) >= 6
    assert "markdown-alert-important" in doc.body_html
    assert 'class="code-block"' in doc.body_html


def test_convert_heavy_sample_to_portrait_a4_pdf(tmp_path: Path) -> None:
    out_pdf = tmp_path / "sample_heavy.pdf"
    config = ConvertConfig(
        toc=True,
        theme="tech-light",
        wide_table="scale",
        strict_mermaid=True,
    )

    result = convert_markdown_to_pdf(FIXTURE_MD, out_pdf, config)

    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 20_000
    assert result.mermaid_total == 4
    assert result.mermaid_rendered == 4
    assert result.mermaid_errors == []
    assert result.tables_total == 2
    assert result.tables_adjusted >= 1

    reader = PdfReader(str(out_pdf))
    assert len(reader.pages) >= 5

    # Verify all pages are consistent Portrait A4 (width < height)
    for page in reader.pages:
        box = page.mediabox
        assert float(box.width) < float(box.height)

    # Verify TOC text and page numbers appear on page 1, with clickable links and PDF sidebar outline
    page1_text = reader.pages[0].extract_text() or ""
    assert "Table of Contents" in page1_text
    assert "系統架構總覽" in page1_text

    annots = reader.pages[0].get("/Annots")
    assert annots is not None and len(annots) >= 6
    assert len(reader.outline) >= 6
    assert reader.page_mode == "/UseOutlines"


def test_mermaid_error_tolerance_and_strict_mode(tmp_path: Path) -> None:
    bad_md = tmp_path / "bad_mermaid.md"
    bad_md.write_text(
        "# Broken Diagram Test\n\n```mermaid\nflowchart TD\n  A --> --> B\n```\n",
        encoding="utf-8",
    )

    # Non-strict mode should still produce a PDF and report the error
    out_pdf = tmp_path / "bad_mermaid.pdf"
    res = convert_markdown_to_pdf(bad_md, out_pdf, ConvertConfig(strict_mermaid=False))
    assert out_pdf.exists()
    assert res.mermaid_total == 1
    assert len(res.mermaid_errors) == 1

    # Strict mode should raise RuntimeError
    with pytest.raises(RuntimeError, match="strict mode"):
        convert_markdown_to_pdf(bad_md, tmp_path / "strict.pdf", ConvertConfig(strict_mermaid=True))
