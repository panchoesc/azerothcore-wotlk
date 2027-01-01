"""Read the same pool declarations used by the local module-enabled build."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def sources(filename):
    yield ROOT / "project/sql/queries" / filename
    pool = filename.split(".")[0]
    for registration in sorted((ROOT / "modules").glob("*/data/queries/register.cmake")):
        if f"ac_register_pool_queries({pool})" in registration.read_text():
            path = registration.with_name(filename)
            if path.is_file():
                yield path


def contents(filename):
    return "\n\n".join(text for p in sources(filename) if (text := p.read_text().strip()))


def extensions(pool):
    for path in list(sources(pool + ".sql"))[1:]:
        for line in path.with_suffix(".def").read_text().splitlines():
            match = re.fullmatch(r"AC_MODULE_QUERY\(([A-Z0-9_]+), ([0-9]+)\)", line)
            if not match:
                raise ValueError(f"Malformed query declaration in {path}")
            yield int(match[2]), match[1]
