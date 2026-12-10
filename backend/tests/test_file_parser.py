from app.ingestion.file_parser import parse_json_list, parse_txt_list, parse_yaml_list


def test_parse_json_list_valid():
    raw = b'[{"title": "Dune", "media_type": "book", "tags": ["scifi"]}]'
    rows, errors = parse_json_list(raw)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi"], "year": None}]
    assert errors == []


def test_parse_json_list_reports_invalid_json():
    rows, errors = parse_json_list(b"not json")
    assert rows == []
    assert len(errors) == 1


def test_parse_json_list_reports_missing_required_field():
    rows, errors = parse_json_list(b'[{"title": "Dune"}]')
    assert rows == []
    assert errors[0]["line"] == 1


def test_parse_yaml_list_valid():
    raw = b"- title: Dune\n  media_type: book\n  tags: [scifi]\n"
    rows, errors = parse_yaml_list(raw)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi"], "year": None}]
    assert errors == []


def test_parse_txt_list_full_line():
    rows, errors = parse_txt_list(b"Dune :: book :: scifi,classic", default_media_type=None)
    assert rows == [{"title": "Dune", "media_type": "book", "tags": ["scifi", "classic"], "year": None}]
    assert errors == []


def test_parse_txt_list_uses_default_media_type():
    rows, errors = parse_txt_list(b"Dune", default_media_type="book")
    assert rows == [{"title": "Dune", "media_type": "book", "tags": [], "year": None}]


def test_parse_txt_list_errors_without_media_type_or_default():
    rows, errors = parse_txt_list(b"Dune", default_media_type=None)
    assert rows == []
    assert errors[0]["line"] == 1


def test_parse_txt_list_skips_blank_lines():
    rows, errors = parse_txt_list(b"Dune :: book\n\nFoundation :: book", default_media_type=None)
    assert [r["title"] for r in rows] == ["Dune", "Foundation"]


def test_parse_json_list_reads_a_year():
    rows, _ = parse_json_list(b'[{"title": "Dune", "media_type": "movie", "year": 2021}]')
    assert rows[0]["year"] == 2021


def test_parse_txt_list_takes_a_trailing_year_off_the_title():
    rows, _ = parse_txt_list(b"Dune (1984) :: movie", default_media_type=None)
    assert (rows[0]["title"], rows[0]["year"]) == ("Dune", 1984)
