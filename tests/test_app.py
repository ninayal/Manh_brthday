import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app  # noqa: E402


@pytest.fixture
def client(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "t.db"),
                      "ADMIN_PASSWORD": "test-only"})
    return app.test_client()


def token(client):
    page = client.get("/").get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', page).group(1)


def test_home(client):
    page = client.get("/").get_data(as_text=True)
    assert "Clara Nguyen" in page and "14D Thảo Điền" in page


def test_rsvp_is_saved_and_listed(client):
    reply = client.post("/rsvp", data={"csrf": token(client), "name": "Bạn Thử",
                                       "attending": "yes", "color": "hong"})
    assert reply.status_code == 303
    assert "See you, Bạn Thử" in client.get("/").get_data(as_text=True)
    guests = client.get("/guests", auth=("clara", "test-only"))
    assert "Bạn Thử" in guests.get_data(as_text=True)


@pytest.mark.parametrize("change", [{"name": " "}, {"attending": "maybe"},
                                    {"color": "xanh"}, {"message": "a" * 301},
                                    {"csrf": "wrong"}])
def test_bad_input(client, change):
    data = {"csrf": token(client), "name": "A", "attending": "yes", **change}
    assert client.post("/rsvp", data=data).status_code == 400


def test_guest_list_is_private(client):
    assert client.get("/guests").status_code == 401


def test_private_link_opens_guest_list(client):
    assert client.get("/guests/test-only").status_code == 200
    assert client.get("/guests/wrong").status_code == 404


def test_calendar_uses_vietnam_time(client):
    body = client.get("/calendar.ics").get_data(as_text=True)
    assert "DTSTART:20270110T100000Z" in body
