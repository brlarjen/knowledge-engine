"""Tests for the markdown parser."""

import textwrap
from datetime import date as _date
from pathlib import Path

from rag_mcp.markdown_parser import _extract_highlights, _parse_summary_points, parse_markdown


def test_parse_basic_document(tmp_knowledge: Path):
    doc = parse_markdown(tmp_knowledge / "python" / "basics.md")
    assert doc.meta.title == "Python Basics"
    assert doc.meta.category == "python"
    assert doc.meta.categories == ["python"]
    assert doc.meta.author == "tester"
    assert doc.meta.date == "2024-01-15"
    assert doc.meta.status == "approved"
    assert doc.meta.approved_by == "AB"
    assert len(doc.chunks) > 0


def test_parse_multi_category(tmp_knowledge: Path):
    doc = parse_markdown(tmp_knowledge / "python" / "advanced.md")
    assert doc.meta.categories == ["python", "engineering"]
    assert doc.meta.category == "python"  # primary is first


def test_parse_no_categories(tmp_knowledge: Path):
    doc = parse_markdown(tmp_knowledge / "no-cats.md")
    assert doc.meta.categories == []
    assert doc.meta.category is None
    assert doc.meta.author == "Local"
    assert doc.meta.status == "draft"
    assert doc.meta.date == _date.today().isoformat()


def test_parse_no_frontmatter_defaults(tmp_path: Path):
    f = tmp_path / "plain.md"
    f.write_text("# Plain Heading\n\nContent without frontmatter.", encoding="utf-8")
    doc = parse_markdown(f)
    assert doc.meta.title == "Plain Heading"
    assert doc.meta.category is None
    assert doc.meta.author == "Local"
    assert doc.meta.status == "draft"
    assert doc.meta.date == _date.today().isoformat()


def test_chunks_have_heading_paths(tmp_knowledge: Path):
    doc = parse_markdown(tmp_knowledge / "python" / "basics.md")
    headings = [" > ".join(c.heading_path) for c in doc.chunks if c.heading_path]
    assert any("Variables" in h for h in headings)
    assert any("Functions" in h for h in headings)


def test_chunk_ids_unique(tmp_knowledge: Path):
    doc = parse_markdown(tmp_knowledge / "python" / "basics.md")
    ids = [c.chunk_id for c in doc.chunks]
    assert len(ids) == len(set(ids))


def test_title_fallback_to_h1(tmp_path: Path):
    f = tmp_path / "test.md"
    f.write_text("---\ncategories: [test]\n---\n\n# My Title\n\nSome content.\n", encoding="utf-8")
    doc = parse_markdown(f)
    assert doc.meta.title == "My Title"


def test_title_fallback_to_filename(tmp_path: Path):
    f = tmp_path / "my-doc.md"
    f.write_text("---\ncategories: [test]\n---\n\nNo heading here.\n", encoding="utf-8")
    doc = parse_markdown(f)
    assert doc.meta.title == "my-doc"


def test_single_chunk_no_headings(tmp_path: Path):
    f = tmp_path / "flat.md"
    f.write_text(
        textwrap.dedent("""\
            ---
            title: Flat Doc
            categories: [test]
            ---

            Just plain text with no headings at all.
        """),
        encoding="utf-8",
    )
    doc = parse_markdown(f)
    assert len(doc.chunks) == 1
    assert doc.chunks[0].heading_path == []


def test_categories_as_csv_string(tmp_path: Path):
    f = tmp_path / "csv.md"
    f.write_text(
        "---\ntitle: CSV Cats\ncategories: python, devops\n---\n\nContent.\n",
        encoding="utf-8",
    )
    doc = parse_markdown(f)
    assert doc.meta.categories == ["python", "devops"]


# ── Progressive summarization tests ─────────────────────────────────────────


def test_extract_single_highlight():
    assert _extract_highlights("This is ==key concept== text.") == ["key concept"]


def test_extract_multiple_highlights():
    result = _extract_highlights("==alpha== and ==beta== and ==alpha== again")
    # Deduplicated, order-preserved
    assert result == ["alpha", "beta"]


def test_extract_highlights_empty():
    assert _extract_highlights("No highlights here.") == []
    assert _extract_highlights("") == []


def test_extract_highlights_strips_whitespace():
    result = _extract_highlights("==  spaced  ==")
    assert result == ["spaced"]


def test_parse_summary_points_yaml_list():
    result = _parse_summary_points(["Point A", "Point B", "Point C"])
    assert result == ["Point A", "Point B", "Point C"]


def test_parse_summary_points_comma_separated():
    result = _parse_summary_points("A, B, C")
    assert result == ["A", "B", "C"]


def test_parse_summary_points_yaml_string():
    result = _parse_summary_points("[X, Y, Z]")
    assert result == ["X", "Y", "Z"]


def test_parse_summary_points_empty():
    assert _parse_summary_points([]) == []
    assert _parse_summary_points("") == []
    assert _parse_summary_points(None) == []


def test_parse_markdown_with_all_summary_fields(tmp_path: Path):
    f = tmp_path / "summarized.md"
    f.write_text(
        textwrap.dedent("""\
            ---
            title: Docker Networking
            categories: [devops]
            summary_short: "How Docker containers communicate"
            summary_points:
              - "Bridge networks isolate containers"
              - "Overlay networks span hosts"
            summary: "Docker provides networking modes for container communication."
            ---

            This document explains ==container networking== and ==overlay networks==.
        """),
        encoding="utf-8",
    )
    doc = parse_markdown(f)
    assert doc.meta.summary_short == "How Docker containers communicate"
    assert doc.meta.summary_points == ["Bridge networks isolate containers", "Overlay networks span hosts"]
    assert doc.meta.summary == "Docker provides networking modes for container communication."
    assert "container networking" in doc.meta.highlights
    assert "overlay networks" in doc.meta.highlights


def test_parse_markdown_missing_summaries(tmp_path: Path):
    f = tmp_path / "plain.md"
    f.write_text(
        "---\ntitle: Plain\ncategories: [test]\n---\n\nNo summaries here.\n",
        encoding="utf-8",
    )
    doc = parse_markdown(f)
    assert doc.meta.summary_short == ""
    assert doc.meta.summary_points == []
    assert doc.meta.summary == ""
    assert doc.meta.highlights == []

