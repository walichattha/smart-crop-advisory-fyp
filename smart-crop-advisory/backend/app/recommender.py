"""
Crop recommender core (prototype). Loads the table and the models made by train_per_crop.py in the pk folder.
Default location: <FYP folder>/pk  (i.e. D:\\FYP\\pk when this project is in D:\\FYP\\smart-crop-advisory).
Override with the environment variable PK_DIR.
"""
import os, difflib
from pathlib import Path
import joblib, pandas as pd

PK = Path(os.environ.get("PK_DIR", Path(__file__).resolve().parents[3] / "pk"))
CROPS = ["wheat", "rice", "maize", "sugarcane", "cotton"]
NOTES = [
    "Prototype baseline, not an agronomic recommendation.",
    "'suitable' is a proxy label: the crop is grown on at least 1,000 ha in the district AND its yield is at or above that crop's median that year. It reflects what farmers grow, not what the land could support.",
    "Soil values are SoilGrids model predictions (no phosphorus or potassium); season weather is Open-Meteo (ERA5). Only two crop years (2022-23, 2023-24) were available.",
]
_cache = {}


def _load():
    if not _cache:
        tf = PK / "data/processed/07_ml_training_table.csv"
        if not tf.exists():
            raise FileNotFoundError(f"Training table not found: {tf}")
        _cache["table"] = pd.read_csv(tf)
        models = {}
        for crop in CROPS:
            for kind in ("suitability", "yield"):
                f = PK / "models" / f"{crop}_{kind}.joblib"
                if f.exists():
                    models[(crop, kind)] = joblib.load(f)
        if not models:
            raise FileNotFoundError(f"No models in {PK / 'models'}. Run: python ml\\train_per_crop.py")
        _cache["models"] = models
    return _cache["table"], _cache["models"]


def districts():
    return sorted(_load()[0].district.unique().tolist())


def canonical_district(name):
    names = districts()
    low = {n.lower(): n for n in names}
    if name.strip().lower() in low:
        return low[name.strip().lower()]
    raise KeyError(difflib.get_close_matches(name, names, n=5, cutoff=0.5))


def _predict(crop, values):
    _, models = _load()
    suit, yld = models.get((crop, "suitability")), models.get((crop, "yield"))
    if suit is None:
        raise ValueError(f"No model for crop '{crop}'")
    X = pd.DataFrame([values], columns=suit["features"])
    proba = suit["model"].predict_proba(X)[0]
    probs = {c: round(float(p), 3) for c, p in zip(suit["classes"], proba)}
    out = {"suitability_class": max(probs, key=probs.get), "probabilities": probs}
    if yld is not None:
        Xy = pd.DataFrame([values], columns=yld["features"])
        out["predicted_yield"] = round(float(yld["model"].predict(Xy)[0]), 2)
        out["yield_unit"] = yld["unit"]
    return out


def recommend_for_district(district, crop=None):
    table, models = _load()
    d = canonical_district(district)
    crops = [crop.lower()] if crop else CROPS
    results, unavailable = [], []
    for c in crops:
        if c not in CROPS:
            raise ValueError(f"Unknown crop '{c}'. Choose from {CROPS}")
        sub = table[(table.district == d) & (table.crop == c)].sort_values("year")
        suit = models.get((c, "suitability"))
        if sub.empty or suit is None:
            unavailable.append({"crop": c, "reason": "no row or no model for this district and crop"}); continue
        row = sub.iloc[-1]
        missing = [f for f in suit["features"] if pd.isna(row[f])]
        if missing:
            unavailable.append({"crop": c, "reason": "missing inputs: " + ", ".join(missing) +
                                " (for example the crop calendar has no growing season for this crop in this province)"}); continue
        res = _predict(c, {f: float(row[f]) for f in suit["features"]})
        res.update(crop=c, basis_year=row["year"], in_sample=True,
                   published={"area_000ha": float(row["area_000ha"]), "yield": None if pd.isna(row["yield"]) else round(float(row["yield"]), 2)})
        results.append(res)
    results.sort(key=lambda r: r["probabilities"].get("suitable", 0), reverse=True)
    return {"district": d, "ranked_by": "probability of 'suitable'", "results": results, "unavailable": unavailable,
            "notes": NOTES + ["in_sample=true: this district is part of the training data, so probabilities look more confident than they would for a new place. Use POST /predict with your own soil and weather values for a fair prediction."]}


def predict_custom(crop, values):
    _, models = _load()
    suit = models.get((crop.lower(), "suitability"))
    if suit is None:
        raise ValueError(f"Unknown crop '{crop}'. Choose from {CROPS}")
    missing = [f for f in suit["features"] if f not in values]
    if missing:
        raise ValueError("Missing values: " + ", ".join(missing))
    res = _predict(crop.lower(), {f: float(values[f]) for f in suit["features"]})
    res.update(crop=crop.lower(), in_sample=False, notes=NOTES)
    return res
