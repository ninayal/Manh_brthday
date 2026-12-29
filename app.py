"""Birthday invitation for Clara Nguyen."""
import hashlib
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

ROOT = Path(__file__).resolve().parent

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
    # Vercel only lets us write to /tmp, and wipes it whenever it likes.
    on_vercel = bool(os.environ.get("VERCEL"))
    instance = Path("/tmp/instance") if on_vercel else ROOT / "instance"
    instance.mkdir(parents=True, exist_ok=True)

    # public/ is what Vercel's CDN serves; locally Flask serves the same folder.
    app = Flask(__name__, instance_path=str(instance),
                static_folder="public/static", static_url_path="/static")
    database_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    app.config.update(
        SECRET_KEY=(os.environ.get("SECRET_KEY") or _derived_secret(database_url)
                    or _local_secret(app)),
        DATABASE=str(instance / "rsvp.db"),
        DATABASE_URL=database_url,
        # On Vercel without a real database, answers would silently disappear.
        CAN_SAVE=bool(database_url) or not on_vercel,
        ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD"),
        MAX_CONTENT_LENGTH=16 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})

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

        if not app.config["CAN_SAVE"]:
            return _page(app, form=request.form,
                         error="Chưa gửi được vì web chưa nối database. "
                               "Bạn nhắn trực tiếp cho Clara nhé."), 503

        _query(app, "INSERT INTO rsvp (name, attending, color, message, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
               (name, int(attending == "yes"), color, message,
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
    @app.get("/guests/<path:key>")
    def guests(key=None):
        password = app.config["ADMIN_PASSWORD"]
        if not password:
            abort(404)
        if key is not None:
            # Private link: the full address opens the list without a login box.
            if not secrets.compare_digest(key.encode(), password.encode()):
                abort(404)
        else:
            auth = request.authorization
            if not auth or not secrets.compare_digest((auth.password or "").encode(),
                                                      password.encode()):
                return Response("Cần mật khẩu.", 401,
                                {"WWW-Authenticate": 'Basic realm="Guest list"'})
        if not app.config["CAN_SAVE"]:
            return Response("Chưa nối database nên chưa có danh sách khách.", 503,
                            mimetype="text/plain")
        rows = _query(app, "SELECT * FROM rsvp ORDER BY id DESC")
        colors = {key: label for key, label, _ in DRESS_COLORS}
        page = render_template("guests.html", rows=rows, colors=colors)
        return Response(page, headers={"Cache-Control": "no-store",
                                       "Referrer-Policy": "no-referrer"})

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


def _derived_secret(database_url):
    """Same key on every Vercel instance, without one more variable to set."""
    if database_url:
        return hashlib.sha256(f"session:{database_url}".encode()).hexdigest()
    return None


TABLE = """
    CREATE TABLE IF NOT EXISTS rsvp (
        id {id},
        name TEXT NOT NULL,
        attending INTEGER NOT NULL,
        color TEXT,
        message TEXT,
        created_at TEXT NOT NULL
    )"""


def _query(app, sql, values=()):
    """Run one statement on Postgres if DATABASE_URL is set, otherwise SQLite."""
    url = app.config["DATABASE_URL"]
    if url:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(url, row_factory=dict_row, connect_timeout=10,
                             prepare_threshold=None) as db:
            db.execute(TABLE.format(id="SERIAL PRIMARY KEY"))
            cursor = db.execute(sql.replace("?", "%s"), values)
            return cursor.fetchall() if cursor.description else []

    with closing(sqlite3.connect(app.config["DATABASE"])) as db, db:
        db.row_factory = sqlite3.Row
        db.execute(TABLE.format(id="INTEGER PRIMARY KEY"))
        return db.execute(sql, values).fetchall()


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


# Vercel looks for this name.
app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
