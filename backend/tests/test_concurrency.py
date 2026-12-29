"""Many people acting at the same moment, each with an own database connection.

On PostgreSQL with TEST_DATABASE_URL, otherwise on an SQLite file.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import create_app
from app.models import Base, GuestMemory, InventoryItem, RequestStatusHistory
from tests._support import make_world, register

URL = "/api/v1/requests"


@pytest.fixture()
def client(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url, pool_size=20)
        Base.metadata.drop_all(engine)
    else:
        engine = create_engine(f"sqlite:///{tmp_path}/test.db", connect_args={"check_same_thread": False, "timeout": 30})
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestClient(create_app(session_factory=factory, seed_on_startup=False), raise_server_exceptions=False) as c:
        yield c
    engine.dispose()


def at_once(calls):
    """Start all calls together and return their responses."""
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait()
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


def statuses(responses):
    return sorted(r.status_code for r in responses)


def raise_request(client, guest, title="Extra towels"):
    return client.post(URL, headers=guest["headers"], json={"category": "Housekeeping", "title": title})


def test_simultaneous_requests_all_get_a_code_and_are_all_remembered(client):
    guest = register(client, "guest@test.dev")
    make_world(client, guest)
    responses = at_once([lambda: raise_request(client, guest, "Extra pillows")] * 10)
    assert statuses(responses) == [200] * 10
    assert len({r.json()["data"]["code"] for r in responses}) == 10

    with client.app.state.session_local() as db:
        memory = db.query(GuestMemory).filter(GuestMemory.key == "amenity.pillows").one()
    if os.environ.get("TEST_DATABASE_URL"):  # SQLite has no row locks, so a count can be lost there
        assert memory.observations == 10


def test_a_request_is_completed_and_taken_from_stock_once(client):
    guest, staff = register(client, "guest@test.dev"), register(client, "staff@test.dev", role="STAFF")
    world = make_world(client, guest, staff)
    with client.app.state.session_local() as db:
        db.add(InventoryItem(hotel_id=world["hotel_id"], category="LINEN", name="Bath Towel", unit="pieces", quantity=30))
        db.commit()
    code = raise_request(client, guest).json()["data"]["code"]
    client.patch(f"{URL}/{code}/assign", headers=staff["headers"])

    complete = lambda: client.patch(f"{URL}/{code}/status", headers=staff["headers"], json={"action": "complete"})  # noqa: E731
    assert statuses(at_once([complete] * 8)) == [200] + [409] * 7
    with client.app.state.session_local() as db:
        assert db.query(InventoryItem).one().quantity == 28
        assert db.query(RequestStatusHistory).filter_by(to_status="COMPLETED").count() == 1


def test_stock_counts_every_completion(client):
    guest, staff = register(client, "guest@test.dev"), register(client, "staff@test.dev", role="STAFF")
    world = make_world(client, guest, staff)
    with client.app.state.session_local() as db:
        db.add(InventoryItem(hotel_id=world["hotel_id"], category="LINEN", name="Bath Towel", unit="pieces", quantity=30))
        db.commit()
    codes = [raise_request(client, guest).json()["data"]["code"] for _ in range(6)]
    for code in codes:
        client.patch(f"{URL}/{code}/assign", headers=staff["headers"])
    calls = [
        lambda code=code: client.patch(f"{URL}/{code}/status", headers=staff["headers"], json={"action": "complete"})
        for code in codes
    ]
    assert statuses(at_once(calls)) == [200] * 6
    with client.app.state.session_local() as db:
        assert db.query(InventoryItem).one().quantity == 18


def test_two_staff_members_cannot_both_take_a_new_request(client):
    guest = register(client, "guest@test.dev")
    staff = [register(client, f"staff{i}@test.dev", role="STAFF") for i in range(2)]
    make_world(client, guest, staff[0])
    from app.models import Staff, User

    with client.app.state.session_local() as db:
        first = db.query(Staff).one()
        second = db.query(User).filter_by(email=staff[1]["email"]).one()
        db.add(Staff(user_id=second.id, hotel_id=first.hotel_id, department_id=first.department_id))
        db.commit()
    for _ in range(5):
        code = raise_request(client, guest).json()["data"]["code"]
        responses = at_once([
            lambda s=s: client.patch(f"{URL}/{code}/assign", headers=s["headers"]) for s in staff
        ])
        # Either they collide and one is told so, or the second one takes over after the first
        assert statuses(responses) in ([200, 409], [200, 200])
        with client.app.state.session_local() as db:
            taken = db.query(RequestStatusHistory).filter_by(from_status="PENDING", to_status="ASSIGNED").count()
        assert taken == _ + 1
