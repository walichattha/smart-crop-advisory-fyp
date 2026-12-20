"""
Re-try SoilGrids for districts whose centre point returned NO soil values (ph empty in 02_soil_properties.csv).
It tries points a little to the north/south/east/west of the centre (about 5 km, 11 km, 17 km, 22 km) and uses the FIRST
point that has data. The distance used is written into the 'method' and 'notes' columns, so it is never hidden.
Run from the pk folder (needs internet):   python ml\fetch_soil_retry.py
Takes about 2-5 minutes (13 seconds between requests; SoilGrids allows ~5 requests per minute).
If a district still has no data after all tries it stays empty - nothing is copied from a neighbour or invented.
"""
import re, time
import pandas as pd, requests
from pathlib import Path

CACHE = Path("data/raw/soil"); OUT = Path("data/processed/02_soil_properties.csv")
COLS = ["district","province","ph","organic_matter_pct","nitrogen_total_g_per_kg","available_p_ppm","available_k_ppm",
        "sand_pct","silt_pct","clay_pct","texture_class","depth_cm","method","source","period","notes"]
URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
PROPS = ["phh2o", "nitrogen", "soc", "sand", "silt", "clay"]
DEPTHS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}
STEPS = [0.05, 0.10, 0.15, 0.20]                       # degrees; 0.05 deg is about 5.5 km
fname = lambda d: CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", d) + ".csv")

def texture(sa, si, cl):
    if si + 1.5*cl < 15: return "sand"
    if si + 1.5*cl >= 15 and si + 2*cl < 30 and sa >= 70: return "loamy sand"
    if cl >= 40 and si >= 40: return "silty clay"
    if cl >= 40 and sa <= 45: return "clay"
    if cl >= 35 and sa > 45: return "sandy clay"
    if cl >= 27 and sa <= 20: return "silty clay loam"
    if cl >= 27 and sa <= 45: return "clay loam"
    if cl >= 20 and sa > 45 and si < 28: return "sandy clay loam"
    if si >= 80 and cl < 12: return "silt"
    if si >= 50 and cl < 27: return "silt loam"
    if cl >= 7 and si >= 28 and sa <= 52 and cl < 27: return "loam"
    return "sandy loam"

def query(lat, lon):
    p = [("lon", lon), ("lat", lat), ("value", "mean")] + [("property", x) for x in PROPS] + [("depth", d) for d in DEPTHS]
    for attempt in range(3):
        try:
            r = requests.get(URL, params=p, timeout=120)
            if r.status_code == 200:
                vals = {}
                for lay in r.json()["properties"]["layers"]:
                    df = lay["unit_measure"]["d_factor"]; num = den = 0
                    for dep in lay["depths"]:
                        v = dep["values"].get("mean"); lab = dep["label"].replace(" ", "")
                        if v is None or lab not in DEPTHS: continue
                        num += (v / df) * DEPTHS[lab]; den += DEPTHS[lab]
                    vals[lay["name"]] = round(num / den, 2) if den else None
                return vals
        except Exception as e:
            print("  network error:", e)
        time.sleep(30 * (attempt + 1))
    return None

dm = pd.read_csv("data/processed/00_district_master.csv").set_index("district")
soil = pd.read_csv(OUT)
todo = soil[soil.ph.isna()].district.tolist()
print("Districts without soil values:", todo)
fixed = []
for d in todo:
    lat0, lon0 = dm.loc[d, "latitude"], dm.loc[d, "longitude"]
    if pd.isna(lat0):
        print("  skip", d, "(no coordinates)"); continue
    pts = [(s * dy, s * dx) for s in STEPS for dy, dx in [(1, 0), (-1, 0), (0, 1), (0, -1)]]
    for dlat, dlon in pts:
        vals = query(round(lat0 + dlat, 4), round(lon0 + dlon, 4)); time.sleep(13)
        if vals and vals.get("phh2o") is not None:
            sa, si, cl = vals.get("sand"), vals.get("silt"), vals.get("clay"); soc = vals.get("soc")
            km = round(max(abs(dlat), abs(dlon)) * 111, 1)
            row = soil[soil.district == d].iloc[0].to_dict()
            row.update(ph=vals.get("phh2o"), organic_matter_pct=round(soc * 1.724 / 10, 2) if soc is not None else None,
                       nitrogen_total_g_per_kg=vals.get("nitrogen"), sand_pct=sa, silt_pct=si, clay_pct=cl,
                       texture_class=texture(sa, si, cl) if None not in (sa, si, cl) else None,
                       method=f"ISRIC SoilGrids 2.0 mean prediction at a point about {km} km from the district centre (centre point had no data), thickness-weighted 0-30 cm",
                       notes=f"centre point empty; used offset dlat={dlat:+.2f}, dlon={dlon:+.2f} deg (~{km} km). P and K not available from SoilGrids; organic_matter = SOC x 1.724")
            pd.DataFrame([row], columns=COLS).to_csv(fname(d), index=False)
            print("  fixed", d, f"(point ~{km} km away)"); fixed.append(d); break
    else:
        print("  still no data for", d)

all_ = pd.concat([pd.read_csv(f) for f in sorted(CACHE.glob("*.csv"))], ignore_index=True)[COLS]
all_.to_csv(OUT, index=False)
print(f"\nSaved {OUT}: {all_.ph.notna().sum()} of {len(all_)} districts have soil values (fixed now: {len(fixed)})")
