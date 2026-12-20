"""
Add latitude/longitude to data/processed/00_district_master.csv from the HDX admin-2 boundary file.
NOT RUN by the author (no internet there) - check the printed match list before trusting it.

1) pip install geopandas
2) Download the shapefile ZIP from https://data.humdata.org/dataset/cod-ab-pak and unzip it
3) python ml/fill_district_coords.py path\\to\\the_admin2_file.shp
"""
import sys, re, difflib
import pandas as pd
import geopandas as gpd

shp = sys.argv[1]
g = gpd.read_file(shp).to_crs(4326)
col = next(c for c in ["ADM2_EN", "adm2_en", "ADM2_NAME", "NAME_2"] if c in g.columns)
g["pt"] = g.geometry.representative_point()          # a point guaranteed to lie inside the district
norm = lambda s: re.sub(r"[^a-z]", "", str(s).lower())
names = {norm(n): i for i, n in zip(g.index, g[col])}

m = pd.read_csv("data/processed/00_district_master.csv")
for i, r in m.iterrows():
    key = norm(r.district)
    hit = key if key in names else (difflib.get_close_matches(key, list(names), n=1, cutoff=0.8) or [None])[0]
    if hit:
        pt = g.loc[names[hit], "pt"]
        m.loc[i, ["latitude", "longitude"]] = [round(pt.y, 4), round(pt.x, 4)]
        m.loc[i, "coordinate_source"] = f"HDX COD-AB, matched to '{g.loc[names[hit], col]}'"
    else:
        m.loc[i, "notes"] = (str(m.loc[i, "notes"]) + " | NO BOUNDARY MATCH - add coordinates by hand").strip(" |")
m.to_csv("data/processed/00_district_master.csv", index=False)
print(m[["province", "district", "latitude", "longitude", "coordinate_source"]].to_string())
print("\nUnmatched:", m[m.latitude.astype(str).isin(["", "nan"])].district.tolist())
