"""Integration tests for FastAPI endpoints against the populated database and artifacts."""
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert len(body["models_loaded"]) == 3


def test_players_and_detail_and_predictions():
    res = client.get("/api/v1/players?limit=5")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 100
    assert len(data["items"]) == 5

    pid = data["items"][0]["id"]
    detail = client.get(f"/api/v1/players/{pid}")
    assert detail.status_code == 200
    assert detail.json()["id"] == pid

    val = client.get(f"/api/v1/predict/value?player_id={pid}")
    assert val.status_code == 200
    assert val.json()["predicted_value_eur"] > 0

    sim = client.get(f"/api/v1/scout/similar?player_id={pid}&top_n=5")
    assert sim.status_code == 200
    assert "cluster_label" in sim.json()


def test_match_prediction_and_clusters_and_overview():
    pred = client.get("/api/v1/predict/match?home=Arsenal&away=Chelsea")
    assert pred.status_code == 200
    probs = pred.json()["prediction"]
    assert abs((probs["home_win"] + probs["draw"] + probs["away_win"]) - 1.0) < 0.01

    clusters = client.get("/api/v1/scout/clusters")
    assert clusters.status_code == 200
    assert len(clusters.json()["clusters"]) >= 5
    assert len(clusters.json()["points"]) > 100

    overview = client.get("/api/v1/overview")
    assert overview.status_code == 200
    assert overview.json()["players_tracked"] > 500
