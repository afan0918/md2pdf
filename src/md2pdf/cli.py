"""Command-line interface for md2pdf."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console

from md2pdf.config import ConvertConfig, ThemeName, WideTableMode
from md2pdf.pdf_renderer import PdfRenderer

app = typer.Typer(
    name="md2pdf",
    help="Convert Markdown (with heavy tables, Mermaid diagrams, and code blocks) into clean technical PDF reports.",
    add_completion=False,
)
console = Console()


def _collect_inputs(source: Path, output: Path | None) -> list[tuple[Path, Path]]:
    if source.is_file():
        if output is None:
            return [(source, source.with_suffix(".pdf"))]
        if output.is_dir() or str(output).endswith(("/", "\\")):
            return [(source, output / source.with_suffix(".pdf").name)]
        return [(source, output)]

    if source.is_dir():
        md_files = sorted(source.rglob("*.md"))
        if not md_files:
            return []
        out_root = output or (source / "pdf_out")
        pairs: list[tuple[Path, Path]] = []
        for md_file in md_files:
            rel = md_file.relative_to(source).with_suffix(".pdf")
            pairs.append((md_file, out_root / rel))
        return pairs

    raise typer.BadParameter(f"Path does not exist: {source}")


@app.command()
def convert(
    source: Annotated[
        Path,
        typer.Argument(help="Markdown file (.md) or directory containing Markdown files."),
    ],
    output: Annotated[
        Optional[Path],
        typer.Option("-o", "--output", help="Output PDF file path or output directory."),
    ] = None,
    toc: Annotated[
        bool,
        typer.Option("--toc/--no-toc", help="Include automatic cover banner and Table of Contents page."),
    ] = True,
    toc_depth: Annotated[
        int,
        typer.Option("--toc-depth", min=1, max=4, help="Maximum heading level in TOC (1-4)."),
    ] = 3,
    theme: Annotated[
        str,
        typer.Option("--theme", help="Visual theme: 'tech-light' (default) or 'compact'."),
    ] = "tech-light",
    wide_table: Annotated[
        str,
        typer.Option("--wide-table", help="Wide table strategy: 'scale' (Portrait A4 default) or 'auto-landscape'."),
    ] = "scale",
    landscape: Annotated[
        bool,
        typer.Option("--landscape", help="Render entire document in landscape orientation."),
    ] = False,
    strict: Annotated[
        bool,
        typer.Option("--strict", help="Fail conversion if any Mermaid diagram has syntax errors."),
    ] = False,
    header: Annotated[
        bool,
        typer.Option("--header/--no-header", help="Show running header with document title."),
    ] = True,
    footer: Annotated[
        bool,
        typer.Option("--footer/--no-footer", help="Show running footer with page numbers."),
    ] = True,
    title: Annotated[
        Optional[str],
        typer.Option("--title", help="Override running header title."),
    ] = None,
    debug_html: Annotated[
        bool,
        typer.Option("--debug-html", help="Save intermediate HTML next to the output PDF for debugging."),
    ] = False,
) -> None:
    """Convert Markdown file(s) to clean, light-themed technical PDF report(s)."""
    if theme not in ("tech-light", "compact"):
        raise typer.BadParameter("theme must be 'tech-light' or 'compact'")
    if wide_table not in ("scale", "auto-landscape"):
        raise typer.BadParameter("wide-table must be 'scale' or 'auto-landscape'")

    pairs = _collect_inputs(source, output)
    if not pairs:
        console.print(f"[yellow]No Markdown (.md) files found in {source}[/yellow]")
        raise typer.Exit(code=1)

    config = ConvertConfig(
        landscape=landscape,
        toc=toc,
        toc_max_depth=toc_depth,
        theme=theme,  # type: ignore[arg-type]
        wide_table=wide_table,  # type: ignore[arg-type]
        strict_mermaid=strict,
        show_header=header,
        show_footer=footer,
        header_title=title,
        debug_html=debug_html,
    )

    with PdfRenderer() as renderer:
        for src, dst in pairs:
            console.print(f"[cyan]Converting[/cyan] {src} -> {dst}")
            result = renderer.convert_file(src, dst, config)
            summary = (
                f"  [green]Done[/green] | "
                f"Tables: {result.tables_total} (auto-fit: {result.tables_adjusted}) | "
                f"Mermaid: {result.mermaid_rendered}/{result.mermaid_total}"
            )
            console.print(summary)
            if result.mermaid_errors:
                for err in result.mermaid_errors:
                    console.print(
                        f"  [yellow]Warning[/yellow] Mermaid #{err['index']}: {err['message']}"
                    )
            if result.debug_html_path:
                console.print(f"  [dim]Debug HTML saved:[/dim] {result.debug_html_path}")


if __name__ == "__main__":
    app()
