"""Tests for agentsmd.trim."""

from __future__ import annotations

import pytest

from agentsmd import trim


class TestLevenshtein:
    def test_identical(self):
        assert trim.levenshtein("hello", "hello") == 0

    def test_empty(self):
        assert trim.levenshtein("", "hello") == 5
        assert trim.levenshtein("hello", "") == 5

    def test_single_char(self):
        assert trim.levenshtein("a", "b") == 1

    def test_substitution(self):
        assert trim.levenshtein("kitten", "sitten") == 1

    def test_transposition(self):
        assert trim.levenshtein("abc", "acb") == 2

    def test_longer(self):
        assert trim.levenshtein("sunday", "saturday") == 3


class TestTrimTrailer:
    def test_where_clause(self):
        bullet = "Use pytest, where the runner is configurable."
        trimmed, trailer = trim._trim_trailer(bullet)
        assert trimmed == "Use pytest."
        assert "where" in trailer.lower()

    def test_in_which_case(self):
        bullet = "The test passes, in which case the fixture is reused."
        trimmed, trailer = trim._trim_trailer(bullet)
        assert trimmed == "The test passes."
        assert "in which case" in trailer.lower()

    def test_note_that(self):
        bullet = "Add the marker,; note that the CLI sets AGENTSMD_MCP_URL."
        trimmed, trailer = trim._trim_trailer(bullet)
        assert trimmed == "Add the marker."
        assert "note that" in trailer.lower()

    def test_no_trailer(self):
        bullet = "Just a simple statement."
        trimmed, trailer = trim._trim_trailer(bullet)
        assert trimmed == bullet
        assert trailer is None

    def test_multisentence(self):
        """Trailers are only matched in the final sentence."""
        bullet = "The first sentence. The second, where a trailer follows."
        trimmed, trailer = trim._trim_trailer(bullet)
        assert trimmed == "The first sentence. The second."
        assert "where" in trailer.lower()


class TestTrimTail:
    def test_single_trailer(self):
        bullet = "Use pytest, where the runner is configurable."
        trimmed, trailer = trim.trim_tail(bullet)
        assert trimmed == "Use pytest."
        assert trailer is not None

    def test_no_trailers(self):
        bullet = "Just a simple statement."
        trimmed, trailer = trim.trim_tail(bullet)
        assert trimmed == bullet
        assert trailer is None


class TestSplitLongBullet:
    def test_short_bullet(self):
        assert len("short") <= trim.MAX_BULLET_LEN
        assert trim.split_long_bullet("short") == ["short"]

    def test_split_at_period(self):
        bullet = "A" * (trim.MAX_BULLET_LEN + 10) + ". B" * 20
        result = trim.split_long_bullet(bullet)
        assert len(result) == 2

    def test_no_period_returns_one(self):
        long = "a" * (trim.MAX_BULLET_LEN + 10)
        result = trim.split_long_bullet(long)
        assert result == [long]


class TestIsNearDuplicate:
    def test_identical(self):
        assert trim.is_near_duplicate("hello", "hello") is True

    def test_different(self):
        assert trim.is_near_duplicate("hello world", "goodbye universe") is False

    def test_short_distinct(self):
        """Short bullets can be near-duplicates due to small absolute distance.

        "use pytest" (10 chars) and "use unittest" (12 chars) have Levenshtein
        distance 4, and 4 ≤ 0.4 * 10 = 4.0, so they ARE near-duplicates.
        """
        dist = trim.levenshtein("use pytest", "use unittest")
        assert dist == 4
        shorter = min(len("use pytest"), len("use unittest"))
        assert dist <= trim.NEAR_DUP_RATIO * shorter
        assert trim.is_near_duplicate("use pytest", "use unittest") is True

    def test_short_truly_distinct(self):
        """Very different short bullets are NOT near-duplicates."""
        assert trim.is_near_duplicate("hello", "world") is False

    def test_long_similar_is_duplicate(self):
        """Long bullets with small edits are near-duplicates."""
        a = "Use pytest for all new project testing across the team"
        b = "Use unittest for all new project testing across the team"
        # Only 1 word differs ("pytest" vs "unittest") in a long sentence
        dist = trim.levenshtein(a, b)
        shorter = min(len(a), len(b))
        assert dist <= trim.DEDUPE_DISTANCE
        assert dist <= trim.NEAR_DUP_RATIO * shorter
        assert trim.is_near_duplicate(a, b) is True


class TestDedupe:
    def test_no_duplicates(self):
        bullets = ["a", "b", "c"]
        kept, dropped = trim.dedupe(bullets, [])
        assert kept == bullets
        assert dropped == 0

    def test_existing_excludes(self):
        existing = ["existing bullet"]
        kept, dropped = trim.dedupe(["existing bullet"], existing)
        assert kept == []
        assert dropped == 1

    def test_self_dedupe(self):
        """dedupe only checks against existing, not within itself."""
        bullets = ["first", "first"]
        kept, dropped = trim.dedupe(bullets, [])
        assert kept == ["first", "first"]
        assert dropped == 0

    def test_cross_excludes(self):
        """New bullets NOT near-duplicate of existing are kept."""
        existing = ["known bullet"]
        kept, dropped = trim.dedupe(["write tests", "fix lint errors"], existing)
        assert kept == ["write tests", "fix lint errors"]
        assert dropped == 0


class TestPreTrim:
    def test_returns_tuple(self):
        result, logs = trim.pre_trim(["a", "b"])
        assert isinstance(result, list)
        assert isinstance(logs, list)

    def test_simple_input_unchanged(self):
        bullets = ["short bullet one", "short bullet two"]
        result, logs = trim.pre_trim(bullets, trim_tails=False)
        assert result == bullets
        assert logs == []

    def test_drops_dupes(self):
        bullets = ["same"]
        result, logs = trim.pre_trim(bullets, existing_curated=["same"])
        assert result == []
        assert "dedupe" in logs[0].lower()


class TestScanBullets:
    def test_short_no_findings(self):
        assert trim.scan_bullets(["short"]) == []

    def test_long_bullet_reported(self):
        long = "a" * (trim.MAX_BULLET_LEN + 1)
        findings = trim.scan_bullets([long])
        assert len(findings) == 1
        assert "exceeds" in findings[0]
