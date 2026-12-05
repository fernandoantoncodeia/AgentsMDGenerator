"""Tests for agentsmd.catalogue."""

from __future__ import annotations

import pytest

from agentsmd import catalogue
from agentsmd.trim import MAX_BULLET_LEN


class TestFrontmatterParsing:
    def test_parses_frontmatter(self):
        text = "---\ntitle: Test\ntrigger: always\n---\n\n- Body bullet."
        data, body = catalogue._parse_frontmatter(text)
        assert data == {"title": "Test", "trigger": "always"}
        assert body == "- Body bullet."

    def test_no_frontmatter(self):
        text = "- Just bullets."
        data, body = catalogue._parse_frontmatter(text)
        assert data == {}
        assert body == "- Just bullets."

    def test_empty_body(self):
        text = "---\ntitle: X\n---\n"
        data, body = catalogue._parse_frontmatter(text)
        assert body == ""

    def test_bad_yaml_raises(self):
        text = "---\n{invalid yaml:\n---\n\n- Body."
        with pytest.raises(catalogue.CatalogueError, match="Invalid YAML"):
            catalogue._parse_frontmatter(text)


class TestWriteReadCategory:
    def test_write_and_read(self, tmp_catalogue):
        path = tmp_catalogue / "curated" / "write_test.md"
        catalogue._write_category(path, {"title": "Write Test", "trigger": "always"}, "Body")
        data, body = catalogue._read_category(path)
        assert body == "Body"


class TestCategoryExtraction:
    def test_extract_bullets(self):
        body = "- First\n- Second"
        bullets = catalogue._extract_bullets(body)
        assert "First" in bullets
        assert "Second" in bullets

    def test_extract_multi_line_bullet(self):
        body = "- First\n  continuation\n- Second"
        bullets = catalogue._extract_bullets(body)
        # Continuation lines are separate bullet elements (not joined)
        assert len(bullets) == 3
        assert "First" in bullets[0]
        assert "continuation" in bullets[1]
        assert "Second" in bullets[2]

    def test_extract_list_items(self):
        body = "- bullet one\nSome prose\n- bullet two"
        items = catalogue._extract_list_items(body)
        assert len(items) == 2

    def test_segment_body(self):
        body = "- bullet one\nprose line\n- bullet two"
        segments = catalogue._segment_body(body)
        assert segments[0][0] == "bullet"
        assert segments[0][1] == "bullet one"
        assert segments[1][0] == "other"
        assert segments[2][0] == "bullet"


class TestListCurated:
    def test_returns_empty_when_no_curated(self, tmp_path):
        # Need a valid catalogue root with a curated/ directory
        (tmp_path / "prompt-catalogue" / "curated").mkdir(parents=True)
        (tmp_path / "prompt-catalogue" / "proposed").mkdir(parents=True)
        catalogue.set_catalogue_root(tmp_path)
        result = catalogue.list_curated()
        assert result == []

    def test_returns_metadata(self, tmp_catalogue):
        result = catalogue.list_curated()
        assert len(result) == 1
        assert result[0].name == "sample"
        assert result[0].title == "Sample Category"


class TestListProposed:
    def test_returns_empty_when_no_proposed(self, tmp_path):
        (tmp_path / "prompt-catalogue" / "curated").mkdir(parents=True)
        (tmp_path / "prompt-catalogue" / "proposed").mkdir(parents=True)
        catalogue.set_catalogue_root(tmp_path)
        result = catalogue.list_proposed()
        assert result == []

    def test_lists_proposed(self, tmp_catalogue):
        (tmp_catalogue / "proposed" / "new.md").write_text(
            "---\nname: new\n---\n\n- New bullet.",
            encoding="utf-8",
        )
        result = catalogue.list_proposed()
        assert "new" in result


class TestReadBody:
    def test_existing_category(self, tmp_catalogue):
        body = catalogue.read_body("sample")
        assert body == "- Test bullet."

    def test_missing_category(self, tmp_catalogue):
        result = catalogue.read_body("nonexistent")
        assert result is None


class TestAddContent:
    def test_appends_to_proposed(self, tmp_catalogue):
        path, logs = catalogue.addcontent(
            "sample",
            "new bullet content",
            title=None,
            no_trim_tails=False,
        )
        assert (tmp_catalogue / "proposed" / "sample.md").exists()
        body = catalogue.read_body("sample", proposed=True)
        assert "new bullet content" in body


class TestAddCategory:
    def test_creates_proposed(self, tmp_catalogue):
        path, logs = catalogue.addcategory(
            "test-cat",
            trigger="always",
            body="Starter body bullet.",
        )
        assert (tmp_catalogue / "proposed" / "test-cat.md").exists()
        data = catalogue.read_frontmatter("test-cat", proposed=True)
        assert data["trigger"] == "always"

    def test_refuses_existing_proposed(self, tmp_catalogue):
        # Create a proposed category first
        catalogue.addcategory(
            "dup-test",
            trigger="always",
            body="First.",
        )
        with pytest.raises(catalogue.RefusalError, match="already in proposed"):
            catalogue.addcategory(
                "dup-test",
                trigger="always",
                body="Second.",
            )

    def test_refuses_existing_curated(self, tmp_catalogue):
        with pytest.raises(catalogue.RefusalError, match="already in curated"):
            catalogue.addcategory(
                "sample",
                trigger="always",
                body="Should fail.",
            )


class TestCurateContent:
    def test_merges_proposed_into_curated(self, tmp_catalogue):
        # Create a proposed category first
        catalogue.addcategory("sample-proposed", trigger="always", body="proposal bullet.")
        # Add content to its proposed version
        catalogue.addcontent("sample-proposed", "proposed bullet")
        path = catalogue.curatecontent("sample-proposed")
        assert (tmp_catalogue / "curated" / "sample-proposed.md").exists()
        body = catalogue.read_body("sample-proposed")
        assert "proposal bullet" in body

    def test_refuses_missing_trigger(self, tmp_catalogue):
        """Categories without trigger fields must be refused on curation."""
        cat_dir = tmp_catalogue / "proposed"
        cat_dir.mkdir(parents=True, exist_ok=True)
        (cat_dir / "no-trigger.md").write_text(
            "---\ntitle: No Trigger\n---\n\n- Bullet without trigger.",
            encoding="utf-8",
        )
        with pytest.raises(catalogue.RefusalError, match="missing trigger"):
            catalogue.curatecontent("no-trigger")

    def test_curatecontent_creates_category(self, tmp_catalogue):
        """curatecontent on a category only in proposed creates it in curated."""
        cat_dir = tmp_catalogue / "proposed"
        cat_dir.mkdir(parents=True, exist_ok=True)
        (cat_dir / "brand-new.md").write_text(
            "---\nname: brand-new\ntitle: Brand New\ntrigger: always\n---\n\n- New proposal.",
            encoding="utf-8",
        )
        path = catalogue.curatecontent("brand-new")
        assert catalogue.read_body("brand-new") == "- New proposal."
        assert catalogue.read_body("brand-new", proposed=True) is None


class TestCurateCategory:
    def test_promotes_proposed_to_curated(self, tmp_catalogue):
        catalogue.addcategory(
            "promote-me",
            trigger="always",
            body="Promote this.",
        )
        path = catalogue.curatecategory("promote-me")
        assert catalogue.read_body("promote-me") == "- Promote this."
        # Should no longer exist in proposed
        assert catalogue.read_body("promote-me", proposed=True) is None

    def test_curatecategory_refuses_no_trigger(self, tmp_catalogue):
        """curatecategory must refuse a proposed category without trigger."""
        cat_dir = tmp_catalogue / "proposed"
        cat_dir.mkdir(parents=True, exist_ok=True)
        (cat_dir / "no-trigger-cat.md").write_text(
            "---\ntitle: No Trigger\n---\n\n- Missing trigger.",
            encoding="utf-8",
        )
        with pytest.raises(catalogue.RefusalError, match="missing trigger"):
            catalogue.curatecategory("no-trigger-cat")


class TestRecate:
    def test_drops_near_duplicates(self, tmp_catalogue):
        (tmp_catalogue / "curated" / "dup.md").write_text(
            "---\nname: dup\ntitle: Dup\ntrigger: always\n---\n\n- First bullet.\n- First bullet.\n",
            encoding="utf-8",
        )
        path, logs = catalogue.recurate("dup")
        body = catalogue.read_body("dup")
        assert "First bullet" in body
        assert logs  # should have at least one log entry


class TestSelfDisciplineScan:
    def test_returns_findings(self, tmp_catalogue):
        results = catalogue.self_discipline_scan()
        # Must include the sample category
        names = [name for name, _ in results]
        assert "sample" in names


class TestResolvedCaps:
    def test_uses_catalogue_root(self, tmp_caps):
        """resolved_caps reads from the catalogue root via config."""
        # Must set the catalogue root so catalogue resolves the caps path
        catalogue.set_catalogue_root(tmp_caps.parent)
        caps = catalogue.resolved_caps()
        assert caps.category_max_lines == 32
