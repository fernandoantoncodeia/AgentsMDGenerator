"""Shared fixtures for agentsmd tests."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest


@pytest.fixture()
def tmp_catalogue(tmp_path: Path):
    """Create a minimal prompt-catalogue directory in a temp dir and set it as root.

    Structure::

        tmp_path/
            prompt-catalogue/
                curated/
                    sample.md
                proposed/
    """
    from agentsmd import catalogue as _catalogue

    cat = tmp_path / "prompt-catalogue"
    cur = cat / "curated"
    pro = cat / "proposed"
    cur.mkdir(parents=True)
    pro.mkdir(parents=True)

    # Write a minimal curated category that real code expects to exist.
    (cur / "sample.md").write_text(
        "---\n"
        "name: sample\n"
        "title: Sample Category\n"
        "trigger: always\n"
        "heuristic: test\n"
        "priority: low\n"
        "---\n"
        "\n"
        "- Test bullet.\n",
        encoding="utf-8",
    )
    _catalogue.set_catalogue_root(tmp_path)
    return cat


@pytest.fixture()
def tmp_caps(tmp_path: Path, tmp_catalogue: Path) -> Path:
    """Write a caps.json into the catalogue root.

    Returns ``(caps_path, tmp_catalogue)`` so the caller can set custom caps.
    """
    caps = {
        "category_max_lines": 32,
        "agents_md_max_lines": 512,
        "agents_md_max_bytes": 65536,
    }
    caps_path = tmp_catalogue / "caps.json"
    caps_path.write_text(json.dumps(caps, indent=2) + "\n", encoding="utf-8")
    return caps_path


@pytest.fixture()
def isolate_python_path(monkeypatch: pytest.MonkeyPatch):
    """Ensure agentsmd imports are isolated from the installed package."""
    # Nothing to do when running from the repo (pytest is invoked with -m),
    # but this fixture gives tests a hook to manipulate sys.path if needed.
    pass


@pytest.fixture()
def mock_sys_platform(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest):
    """Override ``sys.platform`` for platform-specific tests.

    Usage as a function::

        def test_something(mock_sys_platform):
            mock_sys_platform('win32')

    Usage as a parametrize fixture::

        @pytest.mark.parametrize("mock_sys_platform", ["win32", "linux"], indirect=True)
        def test_something(mock_sys_platform):
            assert sys.platform == mock_sys_platform
    """
    old_platform = sys.platform
    if request.param:
        monkeypatch.setattr(sys, "platform", request.param)
    yield sys.platform
    monkeypatch.setattr(sys, "platform", old_platform)
