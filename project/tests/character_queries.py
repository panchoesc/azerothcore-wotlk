"""Check the named catalogue against the unmodified C++ registrations at the MySQL reference."""
import argparse
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "project"))
from query_sources import contents, extensions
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
        marker, name, flags = header.split(maxsplit=2)
        if marker != "--" or name not in remaining:
            raise ValueError(f"Unknown or duplicate query {name}")
        if remaining.pop(name) != (sql, flags, sql.count("?")):
            raise ValueError(f"Changed text, flags or bindings for {name}")
    if remaining:
        raise ValueError(f"Missing query {next(iter(remaining))}")



def additions():
    """Keep the reference independent. Verify every extra id against its callers and generated entry."""
    header = ROOT / "src/server/database/Database/Implementation/CharacterQueries.h"
    names = re.findall(r"^    (CHAR_\w+)(?: = (?:MAX_CHARACTERDATABASE_STATEMENTS|[0-9]+))?,", header.read_text(), re.M)
    names.extend(name for _, name in extensions("characters"))
    blocks = contents("characters.sql").split("\n\n")[490:]
    result = {}
    for block in blocks:
        title, sql = block.splitlines()
        marker, name, flags = title.split(maxsplit=2)
        if marker != "--" or flags not in {"ASYNC", "BOTH", "SYNCH", "ASYNC REQUIRE_ONE"} or not sql.strip() or name in result:
            raise ValueError(title)
        result[name] = (sql, flags, sql.count("?"))
    if list(result) != names:
        raise ValueError("Character extension header differs from the SQL catalogue")
    return result


def callers(extra):
    roots = [ROOT / "src/server" / folder for folder in ("game", "apps", "scripts")]
    roots.append(ROOT / "modules/mod-playerbots/src")
    used = set()
    calls = re.compile(r"(?:CharacterDatabase\.(?:Query|DirectExecute|Execute|AsyncQuery|ExecuteOrAppend)|"
                       r"(?:->|\.)Append)\s*\(\s*([^\n;]*)")
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"Missing source tree {root}")
        for path in root.rglob("*"):
            if path.suffix not in (".cpp", ".h", ".inl") or path.name in ("PlayerDump.cpp", "CharacterDatabaseCleaner.cpp"):
                continue
            source = path.read_text(errors="replace")
            if "CharacterDatabase" not in source and "Append" not in source:
                continue
            source = re.sub(r'//[^\n]*|/\*.*?\*/', '', source, flags=re.S)
            used.update(re.findall(r"\bCHAR_\w+", source))
            for match in calls.finditer(source):
                arg = match[1].split(")", 1)[0]
                if '"' in arg or re.search(r'\b(?:str|c_str|StringFormat)\(', arg):
                    raise ValueError(f"Inline database call in {path}: {match[0][:100]}")
    if unused := extra.keys() - used:
        raise ValueError(f"Unused character statements: {sorted(unused)}")
    print(f"{len(extra)} additional named statements. No inline calls or transaction literals in core or module.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="create a new catalogue, never overwrite one")
    expected = original()
    if parser.parse_args().extract:
        with CATALOG.open("x") as output:
            output.write("\n\n".join(f"-- {name} {flags}\n{sql}" for name, (sql, flags, _) in expected.items()) + "\n")
    extra = additions()
    callers(extra)
    if expected.keys() & extra.keys():
        raise ValueError("Duplicate original statement name")
    check(expected | extra, contents("characters.sql"))
    print(f"{len(expected)}/{len(expected)} identical statement names, SQL bytes, flags and parameter counts")
    # Also check the actual generated C++ literals when supplied by the build.
    import os
    if "AC" in os.environ:
        path = Path(os.getenv("AC_BUILD", Path(os.environ["AC"]) / "build")) / "src/server/database/AuthCatalog.inc"
        parts = re.findall(r'\{ "characters.sql", R"sql\((.*?)\)sql" \}', path.read_text(), re.S)
        check(expected | extra, "\n\n".join(part.rstrip("\n") for part in parts))
        if len(parts) != len(expected) + len(extra) or max(map(len, parts)) >= 16384:
            raise ValueError("Expected one short literal per character statement")
        print("Generated catalogue matches, longest literal", max(map(len, parts)))
