"""Tests for app.ingestion.parsers (file-path-based parsers)."""

import json
from pathlib import Path

import pytest
import yaml

from app.ingestion.parsers import parse_json_file, parse_txt_file, parse_yaml_file


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------

def test_parse_json_file_happy_path(tmp_path: Path):
    data = [{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]
    f = tmp_path / "items.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = parse_json_file(f)
    assert result == data


def test_parse_json_file_not_found():
    with pytest.raises(FileNotFoundError):
        parse_json_file("/nonexistent/path/items.json")


def test_parse_json_file_malformed(tmp_path: Path):
    f = tmp_path / "bad.json"
    f.write_text("not valid json", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        parse_json_file(f)


# ---------------------------------------------------------------------------
# YAML
# ---------------------------------------------------------------------------

def test_parse_yaml_file_happy_path(tmp_path: Path):
    data = [{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]
    f = tmp_path / "items.yaml"
    f.write_text(yaml.dump(data), encoding="utf-8")

    result = parse_yaml_file(f)
    assert result == data


def test_parse_yaml_file_not_found():
    with pytest.raises(FileNotFoundError):
        parse_yaml_file("/nonexistent/path/items.yaml")


def test_parse_yaml_file_malformed(tmp_path: Path):
    f = tmp_path / "bad.yaml"
    f.write_text("key: [unclosed", encoding="utf-8")

    with pytest.raises(yaml.YAMLError):
        parse_yaml_file(f)


# ---------------------------------------------------------------------------
# TXT
# ---------------------------------------------------------------------------

def test_parse_txt_file_happy_path(tmp_path: Path):
    f = tmp_path / "items.txt"
    f.write_text("Dune\nFoundation\nNeuromancer\n", encoding="utf-8")

    result = parse_txt_file(f)
    assert result == [
        {"title": "Dune"},
        {"title": "Foundation"},
        {"title": "Neuromancer"},
    ]


def test_parse_txt_file_skips_blank_lines(tmp_path: Path):
    f = tmp_path / "items.txt"
    f.write_text("Dune\n\nFoundation\n\n\nNeuromancer", encoding="utf-8")

    result = parse_txt_file(f)
    assert [r["title"] for r in result] == ["Dune", "Foundation", "Neuromancer"]


def test_parse_txt_file_not_found():
    with pytest.raises(FileNotFoundError):
        parse_txt_file("/nonexistent/path/items.txt")
