"""Sign-up, secrets, the hotel's own clock and closed requests."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.config import Settings
from app.models import ServiceRequest
from app.services import escalation_service as esc
from app.services import inventory_service
from tests._support import make_world, register

URL = "/api/v1/requests"


@pytest.mark.parametrize("role", ["STAFF", "MANAGER", "ADMIN"])
def test_nobody_can_sign_up_as_staff(client, role):
    body = {"email": "x@test.dev", "password": "TestPass!123", "full_name": "X", "role": role}
    res = client.post("/api/v1/auth/register", json=body)
    assert res.status_code == 403
    assert client.post("/api/v1/auth/login", json=body).status_code == 401


def test_an_administrator_creates_staff_who_can_work(client):
    guest, admin = register(client, "g@test.dev"), register(client, "a@test.dev", role="ADMIN")
    make_world(client, guest)
    body = {"email": "new@test.dev", "password": "TestPass!123", "full_name": "New", "role": "STAFF", "department_id": 1}
    assert client.post("/api/v1/admin/users", headers=guest["headers"], json=body).status_code == 403
    assert client.post("/api/v1/admin/users", headers=admin["headers"], json=body).status_code == 200

    token = client.post("/api/v1/auth/login", json=body).json()["data"]["access_token"]
    code = client.post(URL, headers=guest["headers"], json={"category": "Food", "title": "Dinner"}).json()["data"]["code"]
    res = client.patch(f"{URL}/{code}/assign", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200 and res.json()["data"]["assigned_to"] == "New"


@pytest.mark.parametrize("secret", [Settings.model_fields["jwt_secret"].default, "", "short", "compose-demo-insecure-secret-0123456789abcdef"])
def test_published_or_short_secrets_are_refused_in_production(secret):
    with pytest.raises(RuntimeError):
        Settings(demo_mode=False, jwt_secret=secret).require_strong_secret()


def test_a_random_secret_is_accepted():
    Settings(demo_mode=False, jwt_secret="k7" * 24).require_strong_secret()


def test_night_is_night_in_jaipur():
    assert esc.is_night(datetime(2026, 5, 12, 20, 30, tzinfo=UTC))  # 02:00 in Jaipur
    assert not esc.is_night(datetime(2026, 5, 12, 3, 0, tzinfo=UTC))  # 08:30
    assert esc.is_night(datetime(2026, 5, 12, 20, 30))  # without a zone, as SQLite returns it


def test_times_are_sent_with_their_zone(client):
    guest = register(client, "g@test.dev")
    make_world(client, guest)
    data = client.post(URL, headers=guest["headers"], json={"category": "Food", "title": "Dinner"}).json()["data"]
    created = datetime.fromisoformat(data["created_at"])
    assert created.tzinfo is not None
    assert abs((datetime.now(UTC) - created).total_seconds()) < 60
    assert data["sla_overdue"] is False


def test_a_guest_cannot_cancel_what_is_done(client):
    guest, staff = register(client, "g@test.dev"), register(client, "s@test.dev", role="STAFF")
    make_world(client, guest, staff)
    code = client.post(URL, headers=guest["headers"], json={"category": "Food", "title": "Dinner"}).json()["data"]["code"]
    client.patch(f"{URL}/{code}/assign", headers=staff["headers"])
    client.patch(f"{URL}/{code}/status", headers=staff["headers"], json={"action": "complete"})
    assert client.post(f"{URL}/{code}/cancel", headers=guest["headers"]).status_code == 409
    assert client.get(f"{URL}/{code}", headers=guest["headers"]).json()["data"]["status"] == "COMPLETED"


def test_stock_is_matched_on_whole_words(client):
    from app.models import InventoryItem

    guest = register(client, "g@test.dev")
    world = make_world(client, guest)
    with client.app.state.session_local() as db:
        db.add(InventoryItem(hotel_id=world["hotel_id"], category="FNB", name="Tea", unit="bags", quantity=10))
        db.commit()
        for title, left in (("Steam iron for the team", 10), ("Two teas please", 8)):
            inventory_service.consume_on_complete(db, ServiceRequest(title=title, hotel_id=world["hotel_id"]))
            db.commit()
            assert db.query(InventoryItem).one().quantity == left


def test_an_oversized_body_is_refused(client):
    body = {"email": "g@test.dev", "password": "x" * 1_100_000}
    assert client.post("/api/v1/auth/login", json=body).status_code in (400, 413)
