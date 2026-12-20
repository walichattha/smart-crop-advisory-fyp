from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from . import recommender as rec

app = FastAPI(title="Smart Crop Advisory API (prototype)")
# Prototype only: lets the Flutter app call the API from Chrome or a phone on the same Wi-Fi.
# Restrict allow_origins before any real deployment.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/districts")
def districts():
    try:
        d = rec.districts()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    return {"count": len(d), "districts": d}


@app.get("/recommend")
def recommend(district: str = Query(..., description="e.g. Faisalabad"), crop: str | None = Query(None, description="optional: wheat, rice, maize, sugarcane or cotton")):
    try:
        return rec.recommend_for_district(district, crop)
    except KeyError as e:
        raise HTTPException(404, {"error": f"District '{district}' not found", "did_you_mean": e.args[0]})
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


class Inputs(BaseModel):
    crop: str
    ph: float
    organic_matter_pct: float
    nitrogen_total_g_per_kg: float
    sand_pct: float
    silt_pct: float
    clay_pct: float
    temp_mean_season_c: float
    temp_max_mean_season_c: float
    rain_total_season_mm: float
    et0_total_season_mm: float
    rh_mean_season_pct: float


@app.post("/predict")
def predict(inp: Inputs):
    try:
        values = inp.model_dump()
        return rec.predict_custom(inp.crop, values)
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))
