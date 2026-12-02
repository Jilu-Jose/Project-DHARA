"""Import downstream assets from CSV: subbasin_id,name,kind,lat,lon,note   (kind: bridge|settlement|hydropower|road|other)

    python -m scripts.import_assets assets.csv
"""
import csv, sys
from app import db as dbm
from app.models import Asset

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    dbm.init_engine()
    with dbm.session_factory()() as s:
        n = 0
        for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
            s.add(Asset(subbasin_id=int(r["subbasin_id"]), name=r["name"], kind=r.get("kind") or "other",
                        lat=float(r["lat"]) if r.get("lat") else None, lon=float(r["lon"]) if r.get("lon") else None, note=r.get("note")))
            n += 1
        s.commit()
        print("imported", n, "assets")
