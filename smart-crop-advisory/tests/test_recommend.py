import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import recommender as rec

pytestmark = pytest.mark.skipif(not (rec.PK / "models").exists(), reason="run ml\\train_per_crop.py in the pk folder first")
client = TestClient(app)


def test_districts():
    r = client.get("/districts"); assert r.status_code == 200 and r.json()["count"] > 100


def test_recommend_district():
    r = client.get("/recommend", params={"district": "faisalabad"}); assert r.status_code == 200
    body = r.json(); assert body["district"] == "Faisalabad" and body["results"]
    for res in body["results"]:
        assert abs(sum(res["probabilities"].values()) - 1) < 0.01


def test_unknown_district():
    assert client.get("/recommend", params={"district": "Atlantis"}).status_code == 404


def test_predict_custom():
    body = {"crop": "wheat", "ph": 7.9, "organic_matter_pct": 1.2, "nitrogen_total_g_per_kg": 0.8, "sand_pct": 38, "silt_pct": 37,
            "clay_pct": 25, "temp_mean_season_c": 17, "temp_max_mean_season_c": 24, "rain_total_season_mm": 120,
            "et0_total_season_mm": 600, "rh_mean_season_pct": 60}
    r = client.post("/predict", json=body); assert r.status_code == 200 and r.json()["in_sample"] is False
