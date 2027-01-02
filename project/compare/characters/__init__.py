"""Characters fixtures and bindings for the parity runner. ../README.md says how to add a statement."""
import importlib.util
from pathlib import Path
import sys

from . import groups, players, progress, startup

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sql/postgres"))
import snapshot  # noqa: E402

schema = "wow_characters"
# Statements are still being added. Each area lists in "todo" what PostgreSQL cannot run yet.
partial = True


def postgres_schemas():
    yield snapshot.ROOT / "project/sql/postgres/characters/schema.sql"
    yield from sorted((snapshot.ROOT / "modules").glob("*/data/postgres/characters/schema.sql"))


def load_mysql(run):
    snapshot.load("characters", run)


def module_areas():
    """A module keeps the cases of its own statements next to them."""
    for path in sorted((snapshot.ROOT / "modules").glob("*/data/queries/characters_cases.py")):
        spec = importlib.util.spec_from_file_location("cases_of_" + path.parents[2].name.replace("-", "_"), path)
        area = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(area)
        yield area


def combine(areas):
    """Join the areas. A repeated name would silently replace somebody else's case."""
    all_rows, all_cases, all_todo = dict(rows), {}, []
    for area in areas:
        for target, found in ((all_rows, area.rows), (all_cases, area.cases)):
            if repeated := target.keys() & found.keys():
                raise ValueError(f"{area.__name__} repeats {sorted(repeated)}")
            target.update(found)
        all_todo += area.todo
    return all_rows, all_cases, all_todo


note = "O'Brien\\café"
maximum = 4294967295

# What several areas need. Parents precede children. Columns that are not named keep their defaults.
rows = {
    "characters(guid,account,name,taximask,innTriggerId)": [(1, 1, "Élène", "", 0), (2, 1, "Other", "", 0),
                                                            (3, 2, "Third", "", 0)],
    "item_instance(guid,owner_guid,enchantments)": [(10, 1, ""), (11, 1, ""), (12, 2, ""),
                                                    (15, 1, "")],
    "character_inventory(guid,bag,slot,item)": [(1, 0, 23, 10), (1, 0, 24, 11), (2, 0, 23, 12),
                                                (1, 10, 23, 15)],
    "guild(guildid,name,leaderguid,info,motd)": [(1, "Élite", 1, note, "")],
}
identities = {}
rows, cases, todo = combine([players, groups, progress, startup, *module_areas()])
