from src.validator import validate

TABLES = {
    "artist": ["artistid", "name"],
    "album": ["albumid", "title", "artistid"],
}


# Verify a valid SELECT passes and receives a LIMIT clause.
def test_valid_select_gets_limit():
    ok, reason, safe_sql, sec = validate("SELECT Name FROM Artist", TABLES)
    assert ok is True
    assert reason == ""
    assert sec is False
    assert "LIMIT" in safe_sql.upper()


# Verify a valid JOIN query passes validation.
def test_valid_join_passes():
    sql = "SELECT Album.Title, Artist.Name FROM Album JOIN Artist ON Album.ArtistId = Artist.ArtistId"
    ok, reason, safe_sql, sec = validate(sql, TABLES)
    assert ok is True
    assert reason == ""
    assert sec is False
    assert "LIMIT" in safe_sql.upper()


# Verify DELETE is blocked as a security issue.
def test_delete_blocked():
    ok, _, _, sec = validate("DELETE FROM Artist", TABLES)
    assert ok is False
    assert sec is True


# Verify DROP is blocked as a security issue.
def test_drop_blocked():
    ok, _, _, sec = validate("DROP TABLE Artist", TABLES)
    assert ok is False
    assert sec is True


# Verify multiple statements are blocked as a security issue.
def test_two_statements_blocked():
    ok, _, _, sec = validate("SELECT * FROM Artist; DROP TABLE Artist", TABLES)
    assert ok is False
    assert sec is True


# Verify PRAGMA is blocked as a security issue.
def test_pragma_blocked():
    ok, _, _, sec = validate("PRAGMA table_info('Artist')", TABLES)
    assert ok is False
    assert sec is True


# Verify an unknown table is caught with an unknown table message.
def test_unknown_table_caught():
    ok, reason, _, sec = validate("SELECT Name FROM FakeTable", TABLES)
    assert ok is False
    assert sec is False
    assert "unknown table" in reason


# Verify an unknown column is caught with an unknown column message.
def test_unknown_column_caught():
    ok, reason, _, sec = validate("SELECT FakeCol FROM Artist", TABLES)
    assert ok is False
    assert sec is False
    assert "unknown column" in reason
