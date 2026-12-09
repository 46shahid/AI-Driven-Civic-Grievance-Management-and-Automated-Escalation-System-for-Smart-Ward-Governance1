"""Tests for ward mapping and for loading the uploaded image sent to the vision model."""
from pathlib import Path

from helpers import register_and_login
from app.core.database import SessionLocal
from app.models.ward import Ward
from app.models.complaint import Complaint
from app.services.ward_service import find_ward, haversine_m
from app.services.ai_service import load_image_bytes


def test_haversine_known_distance():
    # 0.01 degree of latitude is about 1.11 km
    d = haversine_m(17.0, 78.0, 17.01, 78.0)
    assert 1100 < d < 1125


def test_complaint_is_mapped_to_nearest_ward(client):
    db = SessionLocal()
    try:
        if not db.query(Ward).filter(Ward.ward_number == 901).first():
            db.add(Ward(ward_number=901, name="Test Ward North", center_latitude=17.40, center_longitude=78.48))
            db.add(Ward(ward_number=902, name="Test Ward South", center_latitude=17.30, center_longitude=78.48))
            db.commit()
        assert find_ward(db, 17.39, 78.48).ward_number == 901
    finally:
        db.close()

    token = register_and_login(client, "ward_user@test.com")
    resp = client.post(
        "/api/complaints",
        json={"title": "Garbage near ward office", "description": "Garbage pile for three days",
              "category": "Garbage", "severity": "MEDIUM", "safety_risk": False,
              "location": {"latitude": 17.31, "longitude": 78.48}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    cid = resp.json()["data"]["id"]
    db = SessionLocal()
    try:
        ward = db.query(Complaint).get(cid).ward
        assert ward is not None and ward.ward_number == 902
    finally:
        db.close()


def test_load_image_bytes_reads_local_upload():
    uploads = Path(__file__).resolve().parents[2] / "uploads"
    uploads.mkdir(exist_ok=True)
    f = uploads / "unit_test_image.png"
    f.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    try:
        data, mime = load_image_bytes("/uploads/unit_test_image.png")
        assert mime == "image/png" and data.startswith(b"\x89PNG")
    finally:
        f.unlink()


def test_load_image_bytes_rejects_path_traversal_and_missing():
    assert load_image_bytes("/uploads/../backend/seed.py") is None
    assert load_image_bytes("/uploads/does_not_exist.jpg") is None
    assert load_image_bytes(None) is None


def test_gemini_request_contains_image_pixels(monkeypatch):
    """The live Gemini call must carry the image as inline data, not just its URL."""
    import app.services.ai_service as ai

    uploads = Path(__file__).resolve().parents[2] / "uploads"
    uploads.mkdir(exist_ok=True)
    f = uploads / "unit_test_pothole.jpg"
    f.write_bytes(b"\xff\xd8\xff" + b"1" * 64)
    captured = {}

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": '{"category":"Pothole","severity":"HIGH","safetyRisk":true,"description":"A pothole","confidence":0.8}'}]}}]}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json):
            captured["payload"] = json
            return FakeResp()

    monkeypatch.setattr(ai.httpx, "Client", FakeClient)
    try:
        svc = ai.GeminiAIService()
        svc.api_key = "test-key"
        result = svc.analyze_image("/uploads/unit_test_pothole.jpg", "big hole")
        parts = captured["payload"]["contents"][0]["parts"]
        assert any("inline_data" in p for p in parts)
        assert result["category"] == "Pothole" and result["imageSent"] is True
    finally:
        f.unlink()
