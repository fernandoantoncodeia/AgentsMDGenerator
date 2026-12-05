"""Tests for agentsmd.config."""

from __future__ import annotations

import os

import pytest

from agentsmd import config


class TestCoercePositiveInt:
    def test_int(self):
        assert config._coerce_positive_int(5, "caps.json", "category_max_lines") == 5

    def test_string(self):
        assert config._coerce_positive_int("10", "caps.json", "category_max_lines") == 10

    def test_bool_rejected(self):
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config._coerce_positive_int(True, "caps.json", "category_max_lines")

    def test_zero_rejected(self):
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config._coerce_positive_int(0, "caps.json", "category_max_lines")

    def test_negative_rejected(self):
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config._coerce_positive_int(-1, "caps.json", "category_max_lines")

    def test_float_str_rejected(self):
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config._coerce_positive_int("1.5", "caps.json", "category_max_lines")

    def test_empty_str_rejected(self):
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config._coerce_positive_int("", "caps.json", "category_max_lines")


class TestLoadFile:
    def test_none_root(self, tmp_path):
        assert config._load_file(None) == {}

    def test_missing_caps(self, tmp_path):
        assert config._load_file(tmp_path) == {}

    def test_invalid_json(self, tmp_path):
        caps = tmp_path / config.CAPS_FILENAME
        caps.write_text("{not valid json", encoding="utf-8")
        with pytest.raises(config.ConfigError, match="invalid JSON"):
            config._load_file(tmp_path)

    def test_non_dict_top_level(self, tmp_path):
        caps = tmp_path / config.CAPS_FILENAME
        caps.write_text("[1, 2]", encoding="utf-8")
        with pytest.raises(config.ConfigError, match="top-level JSON must be an object"):
            config._load_file(tmp_path)

    def test_valid_caps(self, tmp_path):
        caps = tmp_path / config.CAPS_FILENAME
        caps.write_text('{"category_max_lines": 40}', encoding="utf-8")
        result = config._load_file(tmp_path)
        assert result == {"category_max_lines": 40}


class TestResolveCaps:
    def test_defaults(self, tmp_catalogue):
        caps = config.resolve_caps(tmp_catalogue)
        assert caps.category_max_lines == config.DEFAULT_CATEGORY_MAX_LINES
        assert caps.agents_md_max_lines == config.DEFAULT_AGENTS_MD_MAX_LINES
        assert caps.agents_md_max_bytes == config.DEFAULT_AGENTS_MD_MAX_BYTES

    def test_caps_json_wins_over_default(self, tmp_caps):
        """caps.json values are used when no env is set."""
        caps = config.resolve_caps(tmp_caps.parent)
        assert caps.category_max_lines == 32
        assert caps.sources["category_max_lines"] == "caps.json"

    def test_env_wins_over_caps_json(self, tmp_caps, monkeypatch):
        """Env var takes precedence over caps.json."""
        monkeypatch.setenv("AGENTSMD_CATEGORY_MAX_LINES", "99")
        caps = config.resolve_caps(tmp_caps.parent)
        assert caps.category_max_lines == 99
        assert caps.sources["category_max_lines"] == "env"

    def test_caps_json_malformed_value(self, tmp_path, monkeypatch):
        caps = tmp_path / config.CAPS_FILENAME
        caps.write_text('{"category_max_lines": "not_a_number"}', encoding="utf-8")
        with pytest.raises(config.ConfigError, match="must be a positive integer"):
            config.resolve_caps(tmp_path)

    def test_caps_json_empty_object(self, tmp_path, monkeypatch):
        """When caps.json is {}, values come from default, not caps.json."""
        caps = tmp_path / config.CAPS_FILENAME
        caps.write_text("{}", encoding="utf-8")
        resolved = config.resolve_caps(tmp_path)
        for key in ("category_max_lines", "agents_md_max_lines", "agents_md_max_bytes"):
            assert resolved.sources[key] == "default"

    def test_no_catalogue_root(self):
        """resolve_caps(None) returns defaults."""
        caps = config.resolve_caps(None)
        assert caps.category_max_lines == config.DEFAULT_CATEGORY_MAX_LINES
