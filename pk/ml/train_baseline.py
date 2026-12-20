"""
Baseline models on data/processed/07_ml_training_table.csv.  pip install pandas scikit-learn  (xgboost/shap optional)
Splits are GROUPED BY DISTRICT (a district never appears in both train and test), otherwise the same district in two years leaks.
Only 2 crop years exist (2022-23, 2023-24), so weather varies little within a district; expect location/soil/crop to carry most signal.
"""
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import GroupKFold
from sklearn.metrics import accuracy_score, f1_score, r2_score, mean_absolute_error
from sklearn.dummy import DummyClassifier, DummyRegressor
t = pd.read_csv("data/processed/07_ml_training_table.csv")
num = ["latitude","longitude","ph","organic_matter_pct","nitrogen_total_g_per_kg","sand_pct","silt_pct","clay_pct",
       "temp_mean_season_c","temp_max_mean_season_c","rain_total_season_mm","et0_total_season_mm","rh_mean_season_pct","ndvi_mean_season","ndvi_peak_season"]
num = [c for c in num if c in t and t[c].notna().any()]          # drops all-empty columns
X = pd.concat([t[num], pd.get_dummies(t.crop, prefix="crop"), pd.get_dummies(t.province, prefix="prov")], axis=1)
X = X.fillna(X.median(numeric_only=True))
g = t.district
def cv(model_fn, dummy_fn, y, mask, kind):
    res = []
    for tr, te in GroupKFold(5).split(X[mask], y[mask], g[mask]):
        Xtr, Xte, ytr, yte = X[mask].iloc[tr], X[mask].iloc[te], y[mask].iloc[tr], y[mask].iloc[te]
        m = model_fn().fit(Xtr, ytr); d = dummy_fn().fit(Xtr, ytr); p = m.predict(Xte); q = d.predict(Xte)
        res.append((accuracy_score(yte, p), f1_score(yte, p, average="macro"), accuracy_score(yte, q)) if kind == "c"
                   else (r2_score(yte, p), mean_absolute_error(yte, p), r2_score(yte, q)))
    return np.mean(res, axis=0).round(3)
mk = t.suitability_label.notna() & (t.suitability_label != "")
print("Classifier suitability (accuracy, macro-F1, baseline accuracy):", cv(lambda: RandomForestClassifier(300, random_state=0, class_weight="balanced"),
      lambda: DummyClassifier(strategy="most_frequent"), t.suitability_label, mk, "c"))
mr = (~t.published_zero.astype(bool)) & t.area_000ha.ge(1) & ~t.flag_yield_range.astype(bool)
print("Yield regression (R2, MAE, baseline R2):", cv(lambda: RandomForestRegressor(300, random_state=0),
      lambda: DummyRegressor(), t["yield"], mr, "r"))
print("NOTE: yield units differ by crop (cotton = kg lint/ha). Crop columns let the model separate them; better: one model per crop.")
