"""
One model per crop, tested on districts the model has NOT seen (GroupKFold by district).
Run from the pk folder:   python ml\train_per_crop.py        (needs pandas, scikit-learn, joblib)

Two feature sets are compared so you can see how much is real signal:
  agronomic          = soil + season weather only
  agronomic+location = the same + latitude/longitude (can 'learn' a map of which districts grow what)
  agronomic+ndvi     = soil + weather + season NDVI (only if 03b_ndvi_monthly.csv was used; fewer rows, because
                       districts with too little cropland in the 15 km circle get no NDVI)
Rows without weather or soil are DROPPED (not filled with an average).
Suitability labels are a PROXY (grown on enough area with good enough yield), not an expert agronomic label.
Writes data/processed/per_crop_results.csv and saves the agronomic models to models/.
"""
import numpy as np, pandas as pd, joblib
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import GroupKFold
from sklearn.metrics import accuracy_score, f1_score, r2_score, mean_absolute_error
from sklearn.dummy import DummyClassifier, DummyRegressor

t = pd.read_csv("data/processed/07_ml_training_table.csv")
tb = lambda s: s.astype(str).str.lower().eq("true")
AGRO = ["ph", "organic_matter_pct", "nitrogen_total_g_per_kg", "sand_pct", "silt_pct", "clay_pct",
        "temp_mean_season_c", "temp_max_mean_season_c", "rain_total_season_mm", "et0_total_season_mm", "rh_mean_season_pct"]
AGRO = [c for c in AGRO if t[c].notna().any()]
NDVI = [c for c in ["ndvi_mean_season", "ndvi_peak_season"] if c in t and t[c].notna().any()]
SETS = {"agronomic": AGRO, "agronomic+location": AGRO + ["latitude", "longitude"]}
if NDVI: SETS["agronomic+ndvi"] = AGRO + NDVI     # comparison only; the saved models stay 'agronomic'

LABELS = ["suitable", "marginal", "not_suitable"]
Path("models").mkdir(exist_ok=True)
out = []

def cv(make, dummy, X, y, g, kind):
    res = []
    for tr, te in GroupKFold(min(5, g.nunique())).split(X, y, g):
        m = make().fit(X.iloc[tr], y.iloc[tr]); d = dummy().fit(X.iloc[tr], y.iloc[tr])
        p, q, yt = m.predict(X.iloc[te]), d.predict(X.iloc[te]), y.iloc[te]
        res.append([accuracy_score(yt, p), f1_score(yt, p, average="macro"), accuracy_score(yt, q)] if kind == "c"
                   else [r2_score(yt, p), mean_absolute_error(yt, p), mean_absolute_error(yt, q), r2_score(yt, q)])
    return np.mean(res, axis=0)

for crop in sorted(t.crop.unique()):
    d = t[t.crop == crop]
    for fs_name, feats in SETS.items():
        ok = d[feats].notna().all(axis=1)
        # ---- suitability classifier
        c = d[ok & d.suitability_label.isin(LABELS)]
        if c.district.nunique() >= 10 and c.suitability_label.nunique() >= 2:
            a = cv(lambda: RandomForestClassifier(300, random_state=0, class_weight="balanced", min_samples_leaf=2),
                   lambda: DummyClassifier(strategy="most_frequent"), c[feats], c.suitability_label, c.district, "c")
            out.append(dict(crop=crop, task="suitability", features=fs_name, n_rows=len(c), n_districts=c.district.nunique(),
                            accuracy=a[0], macro_f1=a[1], baseline_accuracy=a[2]))
            if fs_name == "agronomic":
                m = RandomForestClassifier(300, random_state=0, class_weight="balanced", min_samples_leaf=2).fit(c[feats], c.suitability_label)
                joblib.dump({"model": m, "features": feats, "classes": list(m.classes_)}, f"models/{crop}_suitability.joblib")
                top = pd.Series(m.feature_importances_, feats).sort_values(ascending=False).head(4).round(2)
                print(f"[{crop}] top suitability features:", ", ".join(f"{k} {v}" for k, v in top.items()))
        else:
            out.append(dict(crop=crop, task="suitability", features=fs_name, n_rows=len(c), n_districts=c.district.nunique(), note="skipped: too few districts or only one class"))
        # ---- yield regressor
        r = d[ok & ~tb(d.published_zero) & d.area_000ha.ge(1) & ~tb(d.flag_yield_range) & d["yield"].notna()]
        if r.district.nunique() >= 10 and len(r) >= 30:
            a = cv(lambda: RandomForestRegressor(300, random_state=0, min_samples_leaf=2), DummyRegressor, r[feats], r["yield"], r.district, "r")
            out.append(dict(crop=crop, task="yield", features=fs_name, n_rows=len(r), n_districts=r.district.nunique(),
                            r2=a[0], mae=a[1], baseline_mae=a[2], baseline_r2=a[3], mean_yield=r["yield"].mean()))
            if fs_name == "agronomic":
                m = RandomForestRegressor(300, random_state=0, min_samples_leaf=2).fit(r[feats], r["yield"])
                joblib.dump({"model": m, "features": feats, "unit": "kg lint/ha" if crop == "cotton" else "t/ha"}, f"models/{crop}_yield.joblib")
        else:
            out.append(dict(crop=crop, task="yield", features=fs_name, n_rows=len(r), n_districts=r.district.nunique(), note="skipped: too few rows or districts"))

res = pd.DataFrame(out)
res.to_csv("data/processed/per_crop_results.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30)
print("\n", res.round(3).to_string(index=False))
print("\nHow to read: compare 'agronomic' with 'agronomic+location'. If the second is much better, the model is mostly learning WHERE crops are grown, not WHY.")
print("Accuracy should beat baseline_accuracy; yield r2 should be above 0 and mae below baseline_mae.")
