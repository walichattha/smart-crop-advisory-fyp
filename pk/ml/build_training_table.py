"""
Build data/processed/07_ml_training_table.csv  (one row = district x crop x crop-year).

Needs (run from the pk/ folder):
  data/processed/00_district_master.csv     (coordinates)
  data/processed/01_crop_statistics_pakistan.csv
  data/processed/02_soil_properties.csv     (from ml/fetch_soil.py)
  data/processed/03_weather_history.csv     (from ml/fetch_weather.py; must cover the crop seasons, i.e. 2022-01-01 to 2024-06-30 at least)
  data/processed/05_crop_calendar.csv
  data/processed/03b_ndvi_monthly.csv      (optional, from ml/ndvi_gee.js; adds ndvi_mean_season / ndvi_peak_season)

Weather is aggregated over each crop's SEASON WINDOW = first month of the 'Sowing' stage to the last month of the 'Harvesting' stage
in the provincial PMD calendar (maize uses the kharif row; wheat in Balochistan uses the irrigated row). Windows that wrap past December run into the next year.

SUITABILITY LABEL (a PROXY - the statistics contain no agronomic suitability):
  not_suitable : crop published as zero, or area < MIN_AREA (default 1 thousand ha = 1,000 ha)
  suitable     : area >= MIN_AREA and yield >= median yield of that crop (across districts, same year)
  marginal     : area >= MIN_AREA and yield below that median
  (blank)      : yield flagged implausible in the validation report -> excluded from labelling
It reflects what farmers actually grow and how well it did, not purely what the land could support. State this in the report.
Features must NOT include area or yield for the classifier (the label is built from them), so train_baseline.py drops them.
"""
import sys
import numpy as np, pandas as pd
from pathlib import Path
P = Path("data/processed")
MIN_AREA = 1.0
MIN_PIX = 50   # NDVI month ignored if fewer than 50 cropland pixels (about 3 sq km) in the 15 km circle
dm = pd.read_csv(P/"00_district_master.csv")
cs = pd.read_csv(P/"01_crop_statistics_pakistan.csv")
soil = pd.read_csv(P/"02_soil_properties.csv")
wx = pd.read_csv(P/"03_weather_history.csv")
soil = soil[soil.district != "district"].copy(); wx = wx[wx.district != "district"].copy()   # safety: drop any stray header row
for c in ["temperature_mean_c","temperature_max_c","temperature_min_c","rainfall_mm","relative_humidity_mean_pct","et0_mm"]: wx[c] = pd.to_numeric(wx[c], errors="coerce")
for c in ["ph","organic_matter_pct","nitrogen_total_g_per_kg","available_p_ppm","available_k_ppm","sand_pct","silt_pct","clay_pct"]: soil[c] = pd.to_numeric(soil[c], errors="coerce")
wx["date"] = pd.to_datetime(wx["date"])
cal = pd.read_csv(P/"05_crop_calendar.csv")
NDVI = P/"03b_ndvi_monthly.csv"          # optional, from ml/ndvi_gee.js (Google Earth Engine)
nd = pd.read_csv(NDVI) if NDVI.exists() else None
if nd is not None: nd["date"] = pd.to_datetime(nd.month + "-01")
if len(wx) == 0 or len(soil) == 0: sys.exit("weather or soil file is empty - run fetch_weather.py / fetch_soil.py first")

PROV = {"Khyber Pakhtunkhwa": "KP"}
PREF = {"wheat": ["Wheat", "Wheat (irrigated)"], "rice": ["Rice"], "cotton": ["Cotton"], "sugarcane": ["Sugarcane"],
        "maize": ["Maize (kharif)", "Maize (plains)"]}
def window(prov, crop):
    pv = PROV.get(prov, prov)
    for name in PREF[crop]:
        c = cal[(cal.province == pv) & (cal.crop == name)]
        if len(c): break
    else: return None
    s = c[c.stage.str.startswith("Sowing")]; h = c[c.stage == "Harvesting"]
    if s.empty or h.empty: return None
    # pick the sowing run that starts the crop year and the harvest run that ends it
    sm = int(s.start_month.iloc[0]); em = int(h.end_month.iloc[-1])
    if crop == "wheat": sm = int(s.start_month.min()) if (s.start_month.min() >= 9) else sm
    return sm, em

wx["y"] = wx.date.dt.year; wx["m"] = wx.date.dt.month
def agg(dist, y0, sm, em):
    start = pd.Timestamp(y0, sm, 1)
    end = (pd.Timestamp(y0 + (1 if em < sm else 0), em, 1) + pd.offsets.MonthEnd(0))
    w = wx[(wx.district == dist) & (wx.date >= start) & (wx.date <= end)]
    if len(w) < 0.9 * ((end - start).days + 1): return pd.Series(dtype=float)   # incomplete weather -> leave blank
    return pd.Series(dict(temp_mean_season_c=w.temperature_mean_c.mean(), temp_max_mean_season_c=w.temperature_max_c.mean(),
        rain_total_season_mm=w.rainfall_mm.sum(), et0_total_season_mm=w.et0_mm.sum(), rh_mean_season_pct=w.relative_humidity_mean_pct.mean()))

def ndvi_agg(dist, y0, sm, em):
    start = pd.Timestamp(y0, sm, 1); end = pd.Timestamp(y0 + (1 if em < sm else 0), em, 1)
    n = nd[(nd.cropland_pixels >= MIN_PIX) & (nd.district == dist) & (nd.date >= start) & (nd.date <= end)].dropna(subset=["ndvi_mean"])
    nmonths = (end.year - start.year) * 12 + end.month - start.month + 1
    if len(n) < 0.8 * nmonths: return pd.Series(dtype=float)     # too few good months -> leave blank
    return pd.Series(dict(ndvi_mean_season=n.ndvi_mean.mean(), ndvi_peak_season=n.ndvi_mean.max()))

rows = []
for r in cs.itertuples():
    w = window(r.province, r.crop)
    y0 = int(str(r.year)[:4])
    a = agg(r.district, y0, *w) if w else pd.Series(dtype=float)
    if nd is not None and w: a = pd.concat([a, ndvi_agg(r.district, y0, *w)])
    rows.append(a)
wxf = pd.DataFrame(rows, index=cs.index)
t = pd.concat([cs[["district", "province", "crop", "year", "area_000ha", "production", "yield", "published_zero", "flag_yield_range", "flag_area_prod_inconsistent"]], wxf], axis=1)
t = t.merge(dm[["district", "latitude", "longitude"]], on="district", how="left")
t = t.merge(soil[["district", "ph", "organic_matter_pct", "nitrogen_total_g_per_kg", "available_p_ppm", "available_k_ppm", "sand_pct", "silt_pct", "clay_pct", "texture_class"]], on="district", how="left")

grown = (~t.published_zero.astype(bool)) & (t.area_000ha >= MIN_AREA)
ok = ~(t.flag_yield_range.astype(bool) | t.flag_area_prod_inconsistent.astype(bool))
med = t[grown & ok].groupby(["crop", "year"])["yield"].median().rename("med_yield")
t = t.merge(med, on=["crop", "year"], how="left")
lab = np.where(~grown, "not_suitable", np.where(t["yield"] >= t.med_yield, "suitable", "marginal"))
t["suitability_label"] = np.where(ok | ~grown, lab, "")
t["label_source"] = f"proxy: area>={MIN_AREA} thousand ha and yield>=crop-year median (see build_training_table.py)"
t["zone_id"] = ""
t = t.drop(columns=["med_yield"])
t.to_csv(P/"07_ml_training_table.csv", index=False)
print(len(t), "rows;", t.district.nunique(), "districts")
print(t.suitability_label.replace("", "excluded").value_counts().to_dict())
if nd is not None: print("rows with NDVI:", t.ndvi_mean_season.notna().sum() if "ndvi_mean_season" in t else 0)
print("rows with weather:", t.temp_mean_season_c.notna().sum(), "| rows with soil:", t.ph.notna().sum())
