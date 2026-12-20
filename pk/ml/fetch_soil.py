"""
Soil properties per district from ISRIC SoilGrids v2.0 (free, no key) at each district's centre point.
Run from the pk folder.  Needs internet:   pip install pandas requests

  python ml/fetch_soil.py --limit 3      # quick test, 3 districts (~1 minute)
  python ml/fetch_soil.py                # full run, about 30-40 minutes (SoilGrids allows ~5 requests/minute)

Each district is saved in data/raw/soil/ (safe to stop and re-run). At the end everything is combined into
data/processed/02_soil_properties.csv.  If the first 3 districts fail, the script stops (the SoilGrids service may be down).

What it gives: pH, total nitrogen, organic carbon, sand/silt/clay, thickness-weighted over 0-30 cm.
What it does NOT give: available phosphorus (P) and potassium (K) -> those columns stay EMPTY.
organic_matter_pct = organic carbon x 1.724 (a conversion, not a measurement). texture_class = USDA triangle (approximate).
Values are 250 m model predictions at ONE point, not a district average.
"""
import sys, time, re
import pandas as pd, requests
from pathlib import Path

limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
CACHE = Path("data/raw/soil"); CACHE.mkdir(parents=True, exist_ok=True)
OUT = Path("data/processed/02_soil_properties.csv")
COLS = ["district","province","ph","organic_matter_pct","nitrogen_total_g_per_kg","available_p_ppm","available_k_ppm",
        "sand_pct","silt_pct","clay_pct","texture_class","depth_cm","method","source","period","notes"]
m = pd.read_csv("data/processed/00_district_master.csv").dropna(subset=["latitude", "longitude"])
if limit: m = m.head(limit)
fname = lambda d: CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", d) + ".csv")
URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
PROPS = ["phh2o", "nitrogen", "soc", "sand", "silt", "clay"]
DEPTHS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}

def texture(sa, si, cl):
    """USDA texture class (approximate) from sand/silt/clay in %."""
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

fails = 0
for _, r in m.iterrows():
    if fname(r.district).exists():
        continue
    p = [("lon", r.longitude), ("lat", r.latitude), ("value", "mean")] + [("property", x) for x in PROPS] + [("depth", d) for d in DEPTHS]
    resp = None
    for attempt in range(4):
        try:
            resp = requests.get(URL, params=p, timeout=120)
            if resp.status_code == 200:
                break
        except Exception as e:
            print("  network error:", e)
        time.sleep(30 * (attempt + 1))
    if resp is None or resp.status_code != 200:
        fails += 1
        print("FAILED", r.district, getattr(resp, "status_code", "no response"))
        if fails >= 3:
            sys.exit("Stopped: 3 districts failed in a row. The SoilGrids service may be down or limiting you. Wait and re-run.")
        continue
    fails = 0
    vals = {}
    for lay in resp.json()["properties"]["layers"]:
        df = lay["unit_measure"]["d_factor"]; num = den = 0
        for dep in lay["depths"]:
            v = dep["values"].get("mean")
            lab = dep["label"].replace(" ", "")
            if v is None or lab not in DEPTHS: continue
            num += (v / df) * DEPTHS[lab]; den += DEPTHS[lab]
        vals[lay["name"]] = round(num / den, 2) if den else None
    sa, si, cl = vals.get("sand"), vals.get("silt"), vals.get("clay")
    soc = vals.get("soc")                                  # g/kg after d_factor
    row = dict(district=r.district, province=r.province, ph=vals.get("phh2o"),
               organic_matter_pct=round(soc * 1.724 / 10, 2) if soc is not None else None,
               nitrogen_total_g_per_kg=vals.get("nitrogen"), available_p_ppm=None, available_k_ppm=None,
               sand_pct=sa, silt_pct=si, clay_pct=cl, texture_class=texture(sa, si, cl) if None not in (sa, si, cl) else None,
               depth_cm="0-30", method="ISRIC SoilGrids 2.0 mean prediction at district centre point, thickness-weighted 0-30 cm",
               source=URL, period="static model (not year-specific)",
               notes="P and K not available from SoilGrids; organic_matter = SOC x 1.724")
    pd.DataFrame([row], columns=COLS).to_csv(fname(r.district), index=False)
    print("done", r.district); time.sleep(13)

files = [fname(d) for d in m.district if fname(d).exists()]
if files:
    all_ = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)[COLS]
    all_.to_csv(OUT, index=False)
    print(f"\nSaved {OUT}: {len(all_)} of {len(m)} districts")
else:
    print("No soil files were created.")
