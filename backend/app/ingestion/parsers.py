"""File parsers for ingestion pipeline.

Each parser accepts a file path and returns list[dict].
Errors raise exceptions (FileNotFoundError, json.JSONDecodeError, yaml.YAMLError).
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml


def parse_json_file(path: str | Path) -> list[dict]:
    """Parse a JSON file containing a list of dicts."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return list(data)


def parse_yaml_file(path: str | Path) -> list[dict]:
    """Parse a YAML file containing a list of dicts."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return list(data)


def parse_txt_file(path: str | Path) -> list[dict]:
    """Parse a TXT file where each non-blank line is a title.

    Each line becomes {"title": line.strip()}.
    Blank lines are ignored.
    """
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        lines = f.readlines()
    return [{"title": line.strip()} for line in lines if line.strip()]
