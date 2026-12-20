"""
Download daily weather for every district in data/processed/00_district_master.csv from Open-Meteo (free, no key).
Run from the pk folder.  Needs internet:   pip install pandas requests

  python ml/fetch_weather.py 2023-01-01 2023-01-31 --limit 3     # quick test, 3 districts only (~1 minute)
  python ml/fetch_weather.py 2022-01-01 2025-03-31               # full run (~15-30 minutes)

Each district is saved to its own file in data/raw/weather/ (safe to stop and re-run: finished districts are skipped).
At the end all files for THIS date range are combined into data/processed/03_weather_history.csv.
"""
import sys, time, re
import pandas as pd, requests
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
start, end = args[0], args[1]
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
if limit is not None: args = [a for a in args if a != str(limit)]

CACHE = Path("data/raw/weather"); CACHE.mkdir(parents=True, exist_ok=True)
OUT = Path("data/processed/03_weather_history.csv")
COLS = ["district", "date", "temperature_mean_c", "temperature_max_c", "temperature_min_c", "rainfall_mm",
        "relative_humidity_mean_pct", "et0_mm", "source"]
URL = "https://archive-api.open-meteo.com/v1/archive"
m = pd.read_csv("data/processed/00_district_master.csv").dropna(subset=["latitude", "longitude"])
if limit: m = m.head(limit)
fname = lambda d: CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", d) + f"_{start}_{end}.csv")

fails = 0
for _, r in m.iterrows():
    if fname(r.district).exists():
        continue
    p = dict(latitude=r.latitude, longitude=r.longitude, start_date=start, end_date=end, timezone="Asia/Karachi",
             daily="temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration",
             hourly="relative_humidity_2m")
    resp = None
    for attempt in range(5):
        try:
            resp = requests.get(URL, params=p, timeout=120)
            if resp.status_code == 200:
                break
        except Exception as e:
            print("  network error:", e)
        time.sleep(20 * (attempt + 1))                       # back off if rate-limited
    if resp is None or resp.status_code != 200:
        fails += 1
        print("FAILED", r.district, getattr(resp, "status_code", "no response"), (resp.text[:120] if resp is not None else ""))
        if fails >= 3:
            sys.exit("Stopped: 3 districts failed in a row. Check your internet / wait an hour (daily limit) and re-run.")
        continue
    fails = 0
    j = resp.json()
    d = pd.DataFrame(j["daily"]).rename(columns={"time": "date", "temperature_2m_mean": "temperature_mean_c",
        "temperature_2m_max": "temperature_max_c", "temperature_2m_min": "temperature_min_c",
        "precipitation_sum": "rainfall_mm", "et0_fao_evapotranspiration": "et0_mm"})
    h = pd.DataFrame(j["hourly"]); h["date"] = h["time"].str[:10]
    rh = h.groupby("date")["relative_humidity_2m"].mean().round(1).rename("relative_humidity_mean_pct")
    d = d.merge(rh, on="date", how="left"); d.insert(0, "district", r.district)
    d["source"] = "Open-Meteo archive (ERA5-based)"
    d[COLS].to_csv(fname(r.district), index=False)           # fixed column order = same as the template header
    print("done", r.district, len(d)); time.sleep(1.5)

files = [fname(d) for d in m.district if fname(d).exists()]
if files:
    all_ = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)[COLS]
    all_.to_csv(OUT, index=False)
    print(f"\nSaved {OUT}: {len(all_):,} rows, {all_.district.nunique()} of {len(m)} districts, {start} to {end}")
else:
    print("No weather files were created.")
