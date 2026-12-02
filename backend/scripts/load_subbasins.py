"""Load real sub-basin polygons (exported by `dhara-ml`) into the database.

    python -m scripts.load_subbasins path/to/beas_subbasins.geojson [--replace]
Feature properties must follow docs/API_CONTRACT.md (/api/subbasins).
"""
import sys
from app import db as dbm
from app.seed import load_subbasins

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    dbm.init_engine()
    dbm.Base.metadata.create_all(dbm.get_engine())
    with dbm.session_factory()() as s:
        print("loaded/updated", load_subbasins(s, sys.argv[1], "--replace" in sys.argv), "new sub-basins")
