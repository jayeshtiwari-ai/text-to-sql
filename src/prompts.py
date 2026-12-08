FEW_SHOT = [
    (
        "List all customers from Brazil.",
        "SELECT FirstName, LastName, Email FROM Customer WHERE Country = 'Brazil'",
    ),
    (
        "How many invoices are there per billing country?",
        "SELECT BillingCountry, COUNT(*) AS invoice_count FROM Invoice GROUP BY BillingCountry",
    ),
    (
        "Show each album title along with its artist name.",
        "SELECT Album.Title, Artist.Name FROM Album JOIN Artist ON Album.ArtistId = Artist.ArtistId",
    ),
    (
        "List track names with their album title and artist name.",
        "SELECT Track.Name, Album.Title, Artist.Name FROM Track JOIN Album ON Track.AlbumId = Album.AlbumId JOIN Artist ON Album.ArtistId = Artist.ArtistId",
    ),
    (
        "What are the top 5 longest tracks?",
        "SELECT Name, Milliseconds FROM Track ORDER BY Milliseconds DESC LIMIT 5",
    ),
]


# Build the text-to-SQL prompt for versions v0 through v4.
def build_prompt(question, version, schema_text):
    v0 = f"Question: {question}\nWrite one SQLite SELECT query. Return only SQL."
    if version == "v0":
        return v0
    v1 = f"{v0}\n\nSchema:\n{schema_text}"
    if version == "v1":
        return v1
    examples = "\n\n".join(f"Q: {q}\nSQL: {s}" for q, s in FEW_SHOT)
    rules = (
        "Rules:\n"
        "- Use only the tables and columns listed.\n"
        "- SELECT only.\n"
        "- Use SQLite syntax.\n"
        "- No explanation."
    )
    return f"{v1}\n\nExamples:\n{examples}\n\n{rules}"


# Build a prompt asking the model to fix a failed SQL query using the error.
def build_fix_prompt(question, schema_text, bad_sql, error):
    return (
        f"Question: {question}\n\n"
        f"Schema:\n{schema_text}\n\n"
        f"Failed SQL:\n{bad_sql}\n\n"
        f"Error:\n{error}\n\n"
        "Write one corrected SQLite SELECT query only."
    )
