"""
Phase 5 data hardening tests:
- Refresh token rotation revokes the old jti (replay rejected with 401)
- FK ON DELETE CASCADE removes journal_entries and refresh_tokens
- NOT NULL, TIMESTAMPTZ, JSONB, and (user_id, created_at) index exist in Postgres
- Alembic downgrade to 0001_baseline and upgrade back to head succeeds cleanly
"""
import pathlib
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.db import SessionLocal, engine
from tests.conftest import PASSWORD, assert_error


def test_refresh_token_rotation_revokes_old_jti(client, make_user):
    user, _ = make_user()
    login = client.post("/api/v1/auth/login", json={"username": user["username"], "password": PASSWORD})
    assert login.status_code == 200
    old_refresh = login.json()["refresh_token"]

    # First refresh succeeds and rotates
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Replaying the old refresh token is rejected
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert_error(replay, 401, "invalid_token", "Invalid refresh token")

    # The rotated token still works
    second = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert second.status_code == 200


def test_schema_hardening_constraints_and_types():
    with engine.connect() as conn:
        cols = {
            (row[0], row[1]): (row[2], row[3])
            for row in conn.execute(
                text(
                    """
                    SELECT table_name, column_name, is_nullable, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name IN ('users', 'journal_entries', 'refresh_tokens')
                    """
                )
            )
        }
        assert cols[("users", "email")] == ("NO", "character varying")
        assert cols[("users", "username")] == ("NO", "character varying")
        assert cols[("users", "hashed_password")] == ("NO", "character varying")
        assert cols[("users", "created_at")] == ("NO", "timestamp with time zone")

        assert cols[("journal_entries", "user_id")] == ("NO", "integer")
        assert cols[("journal_entries", "content")] == ("NO", "text")
        assert cols[("journal_entries", "emotion_distribution")] == ("YES", "jsonb")
        assert cols[("journal_entries", "topics_distribution")] == ("YES", "jsonb")
        assert cols[("journal_entries", "created_at")] == ("NO", "timestamp with time zone")
        assert cols[("journal_entries", "updated_at")] == ("NO", "timestamp with time zone")

        assert cols[("refresh_tokens", "jti")] == ("NO", "character varying")
        assert cols[("refresh_tokens", "user_id")] == ("NO", "integer")

        indexes = {
            row[0]
            for row in conn.execute(
                text(
                    "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'journal_entries'"
                )
            )
        }
        assert "ix_journal_entries_user_created" in indexes
        assert "ix_journal_entries_pending_queue" in indexes


def test_fk_cascade_deletes_entries_and_tokens(client, make_user):
    user, headers = make_user()
    r = client.post("/api/v1/journal/entries", json={"title": "t", "content": "hello"}, headers=headers)
    assert r.status_code == 200

    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user["id"]})
        db.commit()
        entries_left = db.execute(
            text("SELECT COUNT(*) FROM journal_entries WHERE user_id = :uid"), {"uid": user["id"]}
        ).scalar()
        tokens_left = db.execute(
            text("SELECT COUNT(*) FROM refresh_tokens WHERE user_id = :uid"), {"uid": user["id"]}
        ).scalar()
        assert entries_left == 0
        assert tokens_left == 0
    finally:
        db.close()


def test_migrations_are_reversible():
    root = pathlib.Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    command.downgrade(cfg, "0001_baseline")
    command.upgrade(cfg, "head")
