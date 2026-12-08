import re
import sqlglot
from sqlglot import exp
from src.config import ROW_LIMIT

FORBIDDEN_KEYWORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "ATTACH",
    "PRAGMA",
    "REPLACE",
)


# Validate a SQL query against read-only rules and the database schema.
def validate(sql, tables):
    try:
        trees = [t for t in sqlglot.parse(sql, read="sqlite") if t is not None]
    except sqlglot.errors.ParseError as err:
        return False, f"syntax error: {err}", "", False
    if not trees:
        return False, "syntax error: empty query", "", False
    if len(trees) > 1:
        return False, "multiple statements are not allowed", "", True

    tree = trees[0]
    if not isinstance(tree, exp.Select):
        return False, "only SELECT statements are allowed", "", True

    stripped = re.sub(r"'[^']*'", "", sql).upper()
    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{kw}\b", stripped):
            return False, f"forbidden keyword: {kw}", "", True

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    used_tables = []
    aliases = {}
    for tbl in tree.find_all(exp.Table):
        tname = tbl.name.lower()
        if tname in cte_names:
            continue
        if tname not in tables:
            return False, f"unknown table: {tbl.name}", "", False
        used_tables.append(tname)
        if tbl.alias:
            aliases[tbl.alias.lower()] = tname

    select_aliases = {a.alias.lower() for a in tree.find_all(exp.Alias)}
    allowed_cols = {col for t in used_tables for col in tables[t]}
    for col in tree.find_all(exp.Column):
        if isinstance(col.this, exp.Star) or col.name == "*":
            continue
        cname = col.name.lower()
        if col.table:
            qual = aliases.get(col.table.lower(), col.table.lower())
            if qual in cte_names:
                continue
            if qual not in tables or cname not in tables[qual]:
                return False, f"unknown column: {col.name}", "", False
        elif cname not in select_aliases and cname not in allowed_cols:
            return False, f"unknown column: {col.name}", "", False

    if tree.args.get("limit") is None:
        tree = tree.limit(ROW_LIMIT)
    return True, "", tree.sql(dialect="sqlite"), False
