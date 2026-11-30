"""The migration chain must apply to a database that already holds data.

Regression guard: adding a NOT NULL column without a server default fails on a
populated table ("column ... contains null values"), which is exactly how the
extracurricular migration broke an upgraded install.
"""
import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": url}
    return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND,
                          env=env, capture_output=True, text=True, timeout=180)


def _seed_profile(db_path: Path) -> None:
    con = sqlite3.connect(db_path)
    user_id, profile_id = str(uuid.uuid4()), str(uuid.uuid4())
    con.execute(
        "insert into users (id,email,hashed_password,full_name,is_active,is_superuser,created_at,updated_at)"
        " values (?,?,?,?,1,0,datetime('now'),datetime('now'))",
        (user_id, "existing@example.com", "x", "Existing User"))
    con.execute(
        "insert into career_profiles (id,user_id,version,is_current,full_name,email,social_links,"
        "technical_skills,soft_skills,achievements,target_roles,created_at,updated_at)"
        " values (?,?,1,1,'Existing User','existing@example.com','{}','[]','[]','[]','[]',"
        "datetime('now'),datetime('now'))",
        (profile_id, user_id))
    con.commit()
    con.close()


def test_upgrade_succeeds_with_existing_rows(tmp_path):
    db = tmp_path / "migration.db"
    url = f"sqlite+aiosqlite:///{db}"

    first = _alembic(url, "upgrade", "545e0b1cb813")
    assert first.returncode == 0, first.stderr

    _seed_profile(db)

    second = _alembic(url, "upgrade", "head")
    assert second.returncode == 0, second.stderr

    con = sqlite3.connect(db)
    extracurricular, workshops = con.execute(
        "select extracurricular, workshops_presentations from career_profiles").fetchone()
    version = con.execute("select version_num from alembic_version").fetchone()[0]
    con.close()

    assert extracurricular == "[]"          # backfilled, not null
    assert workshops == "[]"
    assert version == "3a91d2e7f640"
