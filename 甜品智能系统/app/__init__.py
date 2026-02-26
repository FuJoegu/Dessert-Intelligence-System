import os
from datetime import timezone
from zoneinfo import ZoneInfo

from flask import Flask
from sqlalchemy import text

from .config import Config
from .extensions import db
from .routes import register_routes


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(os.path.join(os.path.dirname(__file__), os.pardir, "data"), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    from . import models  # noqa: F401
    register_routes(app)

    @app.template_filter("currency")
    def format_currency(value):
        try:
            return f"¥{float(value):.2f}"
        except (TypeError, ValueError):
            return value

    @app.template_filter("datetime_local")
    def format_datetime_local(value, fmt="%Y-%m-%d %H:%M"):
        if not value:
            return ""
        tz_name = app.config.get("TIMEZONE", "Asia/Shanghai")
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("Asia/Shanghai")

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(tz).strftime(fmt)

    with app.app_context():
        db.create_all()
        _ensure_schema()

    return app


def _ensure_schema():
    """Lightweight SQLite schema patching for dev (no migrations)."""
    try:
        result = db.session.execute(text("PRAGMA table_info(desserts)"))
        columns = {row[1] for row in result.fetchall()}
        if "category" not in columns:
            db.session.execute(
                text(
                    "ALTER TABLE desserts ADD COLUMN category VARCHAR(20) "
                    "NOT NULL DEFAULT '蛋糕'"
                )
            )
            db.session.commit()
    except Exception:
        db.session.rollback()
