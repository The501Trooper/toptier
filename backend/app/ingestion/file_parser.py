import json
import re

import yaml

from app.ingestion.mappers import parse_year

# A trailing "(1999)" on a plain-text line is the year, not part of the title.
_TRAILING_YEAR = re.compile(r"^(.*?)\s*\((\d{4})\)$")


def _validate_rows(rows: list) -> tuple[list[dict], list[dict]]:
    valid = []
    errors = []
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or "title" not in row or "media_type" not in row:
            errors.append({"line": idx, "reason": "Row must be an object with 'title' and 'media_type'"})
            continue
        valid.append({
            "title": row["title"],
            "media_type": row["media_type"],
            "tags": row.get("tags", []),
            "year": parse_year(row.get("year")),
        })
    return valid, errors


def parse_json_list(raw: bytes) -> tuple[list[dict], list[dict]]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [], [{"line": 0, "reason": f"Invalid JSON: {exc}"}]

    if not isinstance(data, list):
        return [], [{"line": 0, "reason": "Top-level JSON must be a list"}]

    return _validate_rows(data)


def parse_yaml_list(raw: bytes) -> tuple[list[dict], list[dict]]:
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [], [{"line": 0, "reason": f"Invalid YAML: {exc}"}]

    if not isinstance(data, list):
        return [], [{"line": 0, "reason": "Top-level YAML must be a list"}]

    return _validate_rows(data)


def parse_txt_list(raw: bytes, default_media_type: str | None) -> tuple[list[dict], list[dict]]:
    valid = []
    errors = []
    text = raw.decode("utf-8")
    for idx, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("::")]
        title, year = parts[0], None
        match = _TRAILING_YEAR.match(title)
        if match:
            title, year = match.group(1), int(match.group(2))
        media_type = parts[1] if len(parts) > 1 and parts[1] else default_media_type
        tags = [t.strip() for t in parts[2].split(",")] if len(parts) > 2 and parts[2] else []
        if not media_type:
            errors.append({"line": idx, "reason": "No media_type given and no default_media_type provided"})
            continue
        valid.append({"title": title, "media_type": media_type, "tags": tags, "year": year})
    return valid, errors
