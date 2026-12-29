"""Birthday invitation for Clara Nguyen."""
import math
import os
import random
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import (Flask, Response, abort, redirect, render_template, request,
                   session, url_for)

VIETNAM = timezone(timedelta(hours=7))
PARTY_START = datetime(2027, 1, 10, 17, 0, tzinfo=VIETNAM)
PARTY_END = PARTY_START + timedelta(hours=2)

VENUE = "Ăn Cơm Uống Nước Thảo Điền"
ADDRESS = "14C-15 Đường Thảo Điền, Phường An Khánh, TP.HCM"
MAPS_URL = ("https://www.google.com/maps/search/?api=1&query="
            "%C4%82n+C%C6%A1m+U%E1%BB%91ng+N%C6%B0%E1%BB%9Bc+"
            "14C+Th%E1%BA%A3o+%C4%90i%E1%BB%81n")

DRESS_COLORS = [
    ("trang", "Trắng", "#ffffff"),
    ("be", "Be", "#e6d3b7"),
    ("tim", "Tím", "#bda4dc"),
    ("hong", "Hồng", "#f5aec5"),
    ("do", "Đỏ", "#c8354f"),
    ("cam", "Cam", "#f29b5c"),
]


def _burst(count=48):
    """Where each piece of the opening explosion flies to (same every visit)."""
    rng = random.Random(1001)
    kinds = ["bow", "petal", "dot", "lily", "petal", "dot", "petal", "bow"]
    pieces = []
    for i in range(count):
        angle = math.radians(i * 137.5)
        reach = rng.uniform(22, 68)
        pieces.append({
            "kind": kinds[i % len(kinds)],
            "x": round(math.cos(angle) * reach, 1),
            "y": round(math.sin(angle) * reach * 1.25, 1),
            "turn": rng.randint(-540, 540),
            "size": round(rng.uniform(.6, 1.35), 2),
            "wait": round(rng.uniform(0, .35), 2),
        })
    return pieces


BURST = _burst()


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or _local_secret(app),
        DATABASE=str(Path(app.instance_path) / "rsvp.db"),
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD"),
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})

    with closing(_connect(app)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS rsvp (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                attending INTEGER NOT NULL,
                color TEXT,
                message TEXT,
                created_at TEXT NOT NULL
            )""")

    @app.get("/")
    def index():
        return _page(app)

    @app.post("/rsvp")
    def rsvp():
        token = session.get("csrf", "")
        sent = request.form.get("csrf", "")
        if not token or not secrets.compare_digest(token.encode(), sent.encode()):
            return _page(app, form=request.form,
                         error="Trang mở hơi lâu rồi. Bạn bấm Send lại lần nữa nhé."), 400
        if _days_left() < 0:
            abort(410)

        name = " ".join(request.form.get("name", "").split())
        attending = request.form.get("attending")
        color = request.form.get("color") or None
        message = request.form.get("message", "").strip()

        error = None
        if not name:
            error = "Bạn chưa điền tên."
        elif len(name) > 60:
            error = "Tên tối đa 60 ký tự."
        elif attending not in ("yes", "no"):
            error = "Bạn chọn đi được hay không nhé."
        elif color and color not in {key for key, _, _ in DRESS_COLORS}:
            error = "Màu này không có trong dresscode."
        elif len(message) > 300:
            error = "Lời nhắn tối đa 300 ký tự."
        if error:
            return _page(app, form=request.form, error=error), 400

        with closing(_connect(app)) as db, db:
            db.execute(
                "INSERT INTO rsvp (name, attending, color, message, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, attending == "yes", color, message,
                 datetime.now(VIETNAM).isoformat(timespec="seconds")))
        session["reply"] = {"name": name, "attending": attending == "yes"}
        return redirect(url_for("index", _anchor="rsvp"), code=303)

    @app.get("/calendar.ics")
    def calendar():
        def utc(moment):
            return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        def text(value):
            return value.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Clara Birthday//VI",
            "BEGIN:VEVENT",
            "UID:clara-birthday-20270110@invitation",
            f"DTSTAMP:{utc(datetime.now(VIETNAM))}",
            f"DTSTART:{utc(PARTY_START)}",
            f"DTEND:{utc(PARTY_END)}",
            f"SUMMARY:{text('Sinh nhật Clara Nguyen')}",
            f"LOCATION:{text(VENUE + ', ' + ADDRESS)}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        return Response("\r\n".join(lines) + "\r\n", mimetype="text/calendar",
                        headers={"Content-Disposition": "attachment; filename=clara-birthday.ics"})

    @app.get("/guests")
    def guests():
        password = app.config["ADMIN_PASSWORD"]
        if not password:
            abort(404)
        auth = request.authorization
        if not auth or not secrets.compare_digest((auth.password or "").encode(),
                                                  password.encode()):
            return Response("Cần mật khẩu.", 401,
                            {"WWW-Authenticate": 'Basic realm="Guest list"'})
        with closing(_connect(app)) as db:
            rows = db.execute("SELECT * FROM rsvp ORDER BY id DESC").fetchall()
        colors = {key: label for key, label, _ in DRESS_COLORS}
        return render_template("guests.html", rows=rows, colors=colors)

    return app


def _local_secret(app):
    """Keep one random key on disk so sessions survive restarts."""
    path = Path(app.instance_path) / "secret_key"
    try:
        with path.open("x") as handle:
            handle.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text()


def _connect(app):
    db = sqlite3.connect(app.config["DATABASE"])
    db.row_factory = sqlite3.Row
    return db


def _days_left():
    return (PARTY_START.date() - datetime.now(VIETNAM).date()).days


def _page(app, form=None, error=None):
    session.setdefault("csrf", secrets.token_urlsafe(24))
    reply = session.pop("reply", None)
    return render_template(
        "index.html",
        colors=DRESS_COLORS,
        burst=BURST,
        venue=VENUE,
        address=ADDRESS,
        maps_url=MAPS_URL,
        days_left=_days_left(),
        csrf=session["csrf"],
        form=form or {},
        error=error,
        reply=reply,
        # Skip the envelope when the guest is coming back from the form.
        show_envelope=not (reply or error),
    )


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
