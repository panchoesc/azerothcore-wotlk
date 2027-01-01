"""Check the named catalogue against the unmodified C++ registrations at the MySQL reference."""
import argparse
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "src/server/database/Database/Implementation/CharacterDatabase.cpp"
REFERENCE = "085327f328d6c997e6c6b69bb3b789c2e2afd15f"
CATALOG = ROOT / "project/sql/queries/characters.sql"
REGISTER = re.compile(r'PrepareStatement\(\s*(CHAR_\w+),\s*((?:"[^"\\]*"\s*)+),\s*CONNECTION_(\w+)\s*\);')


def original():
    source = subprocess.check_output(["git", "show", f"{REFERENCE}:{SOURCE}"], cwd=ROOT, text=True)
    entries = {}
    for name, literals, flags in REGISTER.findall(source):
        sql = "".join(re.findall(r'"([^"]*)"', literals))
        if name in entries or "\n" in sql:
            raise ValueError(name)
        entries[name] = (sql, flags, sql.count("?"))
    if len(entries) != source.count("PrepareStatement(") or len(entries) != 490:
        raise ValueError(f"Parsed {len(entries)} registrations, expected 490")
    return entries


def check(expected, text):
    remaining = expected.copy()
    for block in text.rstrip("\n").split("\n\n"):
        header, sql = block.split("\n")
        marker, name, flags = header.split()
        if marker != "--" or name not in remaining:
            raise ValueError(f"Unknown or duplicate query {name}")
        if remaining.pop(name) != (sql, flags, sql.count("?")):
            raise ValueError(f"Changed text, flags or bindings for {name}")
    if remaining:
        raise ValueError(f"Missing query {next(iter(remaining))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="create a new catalogue, never overwrite one")
    expected = original()
    if parser.parse_args().extract:
        with CATALOG.open("x") as output:
            output.write("\n\n".join(f"-- {name} {flags}\n{sql}" for name, (sql, flags, _) in expected.items()) + "\n")
    check(expected, CATALOG.read_text())
    print(f"{len(expected)}/{len(expected)} identical statement names, SQL bytes, flags and parameter counts")
    # Also check the actual generated C++ literals when supplied by the build.
    import os
    if "AC" in os.environ:
        path = Path(os.environ["AC"]) / "build/src/server/database/AuthCatalog.inc"
        parts = re.findall(r'\{ "characters.sql", R"sql\((.*?)\)sql" \}', path.read_text(), re.S)
        check(expected, "\n\n".join(part.rstrip("\n") for part in parts))
        if len(parts) != len(expected) or max(map(len, parts)) >= 16384:
            raise ValueError("Expected one short literal per character statement")
        print("Generated catalogue matches, longest literal", max(map(len, parts)))
