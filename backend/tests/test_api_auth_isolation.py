"""API tests for authentication, CSRF, refresh rotation, rate limits, and cross-user isolation."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import app.models  # noqa: F401
import jwt
import pytest
from app.core.config import Settings, get_settings
from app.core.db import Base, create_db_engine, get_db, get_sessionmaker
from app.core.rate_limit import limiter
from app.core.security import create_access_token, decode_access_token
from app.main import create_app
from app.models.course import Course, CourseVideo, Video
from app.models.curriculum import Lesson, Topic
from app.models.enums import CourseSourceType, CourseStatus, JobStage, JobStatus, ScheduleStatus
from app.models.learning import Note, Quiz, QuizQuestion
from app.models.schedule import ProcessingJob, StudySchedule
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker


def _make_settings(db_path: Path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite:///{db_path.as_posix()}",
        jwt_secret="test-secret-key-at-least-32-chars-long!",
        frontend_origin="http://localhost:5173",
        anthropic_api_key="super-secret-anthropic-value",
        youtube_api_key="super-secret-youtube-value",
        rate_limit_auth="5/minute",
        rate_limit_ai="5/minute",
        rate_limit_default="200/minute",
    )


@pytest.fixture()
def env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Settings]]:
    db_path = tmp_path / "auth_isolation.db"
    settings = _make_settings(db_path)
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)

    app = create_app(settings)

    def _override_db() -> Generator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    limiter.reset()

    with TestClient(app) as client:
        yield client, factory, settings

    app.dependency_overrides.clear()
    engine.dispose()


def _signup(client: TestClient, email: str, tz: str = "America/New_York") -> dict[str, object]:
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": email.split("@")[0],
            "timezone": tz,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_config_never_leaks_secrets(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _factory, settings = env
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    cfg = client.get("/api/health/config")
    assert cfg.status_code == 200
    body = cfg.text
    assert settings.anthropic_api_key not in body
    assert settings.youtube_api_key not in body
    assert settings.jwt_secret not in body
    assert cfg.json()["platform_api_keys_enabled"] is False
    assert cfg.json()["integrations"]["anthropic_configured"] is False
    assert cfg.json()["integrations"]["youtube_configured"] is False


def test_signup_invalid_timezone_and_login_flow(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _factory, _settings = env
    bad = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "badtz@example.com",
            "password": "StrongPassword123!",
            "display_name": "Bad",
            "timezone": "Mars/Olympus_Mons",
        },
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "invalid_timezone"

    _signup(client, "alice@example.com")
    dup = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword123!",
            "display_name": "Alice2",
            "timezone": "UTC",
        },
    )
    assert dup.status_code == 409

    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert bad_pw.status_code == 401

    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    me = client.get("/api/v1/profile", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    assert me.json()["preferences"]["timezone"] == "America/New_York"


def test_refresh_rotation_csrf_and_reuse_detection(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _factory, settings = env
    _signup(client, "rot@example.com")
    old_refresh = client.cookies.get(settings.refresh_cookie_name)
    csrf = client.cookies.get(settings.csrf_cookie_name)
    assert old_refresh and csrf

    # Missing CSRF header -> 403
    no_csrf = client.post("/api/v1/auth/refresh")
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "csrf_invalid"

    # Valid rotation -> new refresh cookie differs from old
    r1 = client.post("/api/v1/auth/refresh", headers={settings.csrf_header_name: csrf})
    assert r1.status_code == 200
    new_refresh = client.cookies.get(settings.refresh_cookie_name)
    new_csrf = client.cookies.get(settings.csrf_cookie_name)
    assert new_refresh and new_refresh != old_refresh
    assert new_csrf

    # Presenting revoked old refresh token triggers reuse detection and revokes family
    cookie_hdr = (
        f"{settings.refresh_cookie_name}={old_refresh}; "
        f"{settings.csrf_cookie_name}={new_csrf}"
    )
    reused = client.post(
        "/api/v1/auth/refresh",
        headers={
            settings.csrf_header_name: new_csrf,
            "Cookie": cookie_hdr,
        },
    )
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "refresh_token_reused"
    # Reuse detection must actually clear auth cookies in the HTTP response.
    reused_set_cookies = reused.headers.get_list("set-cookie")
    assert any(settings.csrf_cookie_name in sc for sc in reused_set_cookies)
    assert any(settings.refresh_cookie_name in sc for sc in reused_set_cookies)

    # Re-login and verify logout with CSRF clears cookies cleanly
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "rot@example.com", "password": "StrongPassword123!"},
    )
    assert relogin.status_code == 200
    fresh_csrf = client.cookies.get(settings.csrf_cookie_name)
    assert fresh_csrf
    lo = client.post("/api/v1/auth/logout", headers={settings.csrf_header_name: fresh_csrf})
    assert lo.status_code == 200


def test_access_token_default_48h_expiry_across_auth_flows(
    env: tuple[TestClient, sessionmaker[Session], Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_minutes = 2880
    expected_seconds = expected_minutes * 60  # 172800 (48h)

    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    default_cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert default_cfg.access_token_expire_minutes == expected_minutes

    client, _factory, settings = env
    assert settings.access_token_expire_minutes == expected_minutes

    def _assert_48h_token(token: str, expires_at_iso: str | None = None) -> dict[str, object]:
        now_ts = int(datetime.now(UTC).timestamp())
        payload = decode_access_token(token, settings=settings)
        assert payload["type"] == "access"
        assert int(payload["exp"]) - int(payload["iat"]) == expected_seconds
        if expires_at_iso is not None:
            parsed_exp = datetime.fromisoformat(expires_at_iso.replace("Z", "+00:00"))
            assert abs(int(parsed_exp.timestamp()) - (now_ts + expected_seconds)) <= 10
        return payload

    # Direct helper: create_access_token
    direct_token, direct_exp = create_access_token("user-48h", settings=settings)
    _assert_48h_token(direct_token, direct_exp.isoformat())

    # /auth/signup
    signup_data = _signup(client, "ttl48h@example.com")
    signup_payload = _assert_48h_token(
        str(signup_data["access_token"]),
        str(signup_data["expires_at"]),
    )
    user_id = str(signup_payload["sub"])

    # /auth/refresh
    csrf = client.cookies.get(settings.csrf_cookie_name)
    assert csrf
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: csrf},
    )
    assert refresh_resp.status_code == 200, refresh_resp.text
    refresh_data = refresh_resp.json()
    _assert_48h_token(str(refresh_data["access_token"]), str(refresh_data["expires_at"]))

    # /auth/login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "ttl48h@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200, login_resp.text
    login_data = login_resp.json()
    _assert_48h_token(str(login_data["access_token"]), str(login_data["expires_at"]))

    # Token issued 24h ago (still 24h remaining in 48h window) is accepted on protected endpoint
    now = datetime.now(UTC)
    iat_24h_ago = now - timedelta(hours=24)
    exp_in_24h = iat_24h_ago + timedelta(minutes=expected_minutes)
    midlife_token = jwt.encode(
        {
            "sub": user_id,
            "type": "access",
            "iat": int(iat_24h_ago.timestamp()),
            "exp": int(exp_in_24h.timestamp()),
            "jti": "midlife-24h-token",
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    midlife_resp = client.get("/api/v1/profile", headers=_auth_header(midlife_token))
    assert midlife_resp.status_code == 200, midlife_resp.text
    assert midlife_resp.json()["email"] == "ttl48h@example.com"

    # Expired token (exp in the past) is rejected with 401 token_expired
    expired_token, _ = create_access_token(
        user_id,
        settings=settings,
        expires_delta=timedelta(seconds=-5),
    )
    expired_resp = client.get("/api/v1/profile", headers=_auth_header(expired_token))
    assert expired_resp.status_code == 401, expired_resp.text
    assert expired_resp.json()["error"]["code"] == "token_expired"


def test_auth_rate_limit_enforced(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, _factory, _settings = env
    statuses: list[int] = []
    for _ in range(12):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "wrong"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses


def test_cross_user_isolation_and_delete_cascade(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, _settings = env
    alice = _signup(client, "usera@example.com")
    bob = _signup(client, "userb@example.com")
    alice_id = UUID(str(alice["user"]["id"]))  # type: ignore[index]
    bob_hdr = _auth_header(str(bob["access_token"]))
    alice_hdr = _auth_header(str(alice["access_token"]))

    with factory() as db:
        v = Video(
            user_id=alice_id,
            youtube_video_id="dQw4w9WgXcQ",
            source_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            title="Alice Video",
            duration_seconds=600,
        )
        db.add(v)
        db.flush()
        c = Course(
            user_id=alice_id,
            source_type=CourseSourceType.VIDEO,
            source_url=v.source_url,
            title="Alice Course",
            status=CourseStatus.READY,
            total_duration_seconds=600,
        )
        db.add(c)
        db.flush()
        db.add(CourseVideo(user_id=alice_id, course_id=c.id, video_id=v.id, position=0))
        t = Topic(
            user_id=alice_id,
            course_id=c.id,
            video_id=v.id,
            title="Topic 1",
            order_index=0,
            start_seconds=0.0,
            end_seconds=600.0,
            duration_seconds=600.0,
        )
        db.add(t)
        db.flush()
        ls = Lesson(
            user_id=alice_id,
            course_id=c.id,
            video_id=v.id,
            topic_id=t.id,
            title="Lesson 1",
            order_index=0,
            start_seconds=0.0,
            end_seconds=600.0,
            duration_seconds=600.0,
        )
        db.add(ls)
        db.flush()
        n = Note(
            user_id=alice_id,
            course_id=c.id,
            topic_id=t.id,
            lesson_id=ls.id,
            title="Secret Note",
            content_markdown="private",
        )
        q = Quiz(
            user_id=alice_id,
            course_id=c.id,
            topic_id=t.id,
            lesson_id=ls.id,
            title="Alice Quiz",
        )
        db.add_all([n, q])
        db.flush()
        db.add(
            QuizQuestion(
                user_id=alice_id,
                quiz_id=q.id,
                order_index=0,
                prompt="Q?",
                options=["A", "B"],
                correct_answer="A",
                explanation="Because A.",
            )
        )
        sched = StudySchedule(
            user_id=alice_id,
            course_id=c.id,
            version=1,
            status=ScheduleStatus.ACTIVE,
            target_daily_minutes=45,
        )
        job = ProcessingJob(
            user_id=alice_id,
            course_id=c.id,
            stage=JobStage.QUEUED,
            status=JobStatus.QUEUED,
        )
        db.add_all([sched, job])
        db.commit()
        ids = {
            "course": str(c.id),
            "video": str(v.id),
            "topic": str(t.id),
            "lesson": str(ls.id),
            "note": str(n.id),
            "quiz": str(q.id),
            "job": str(job.id),
        }

    # Bob cannot read, mutate, or delete ANY of Alice's resources.
    assert client.get(f"/api/v1/courses/{ids['course']}", headers=bob_hdr).status_code == 404
    assert client.delete(f"/api/v1/courses/{ids['course']}", headers=bob_hdr).status_code == 404
    assert client.get(f"/api/v1/lessons/{ids['lesson']}", headers=bob_hdr).status_code == 404
    assert (
        client.get(f"/api/v1/courses/{ids['course']}/schedule", headers=bob_hdr).status_code == 404
    )
    assert (
        client.patch(
            f"/api/v1/notes/{ids['note']}", json={"title": "Hacked"}, headers=bob_hdr
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/notes/{ids['note']}", headers=bob_hdr).status_code == 404
    assert client.get(f"/api/v1/quizzes/{ids['quiz']}", headers=bob_hdr).status_code == 404
    assert client.get(f"/api/v1/progress/videos/{ids['video']}", headers=bob_hdr).status_code == 404
    assert client.get(f"/api/v1/jobs/{ids['job']}", headers=bob_hdr).status_code == 404
    assert client.get("/api/v1/courses", headers=bob_hdr).json() == []
    assert client.get("/api/v1/notes", headers=bob_hdr).json() == []
    assert client.get("/api/v1/analytics", headers=bob_hdr).json()["total_courses"] == 0

    # Alice export includes her own data and no password hash.
    export = client.get("/api/v1/profile/export", headers=alice_hdr)
    assert export.status_code == 200
    assert "password_hash" not in export.text
    assert len(export.json()["courses"]) == 1

    # Deleting Alice's account cascades cleanly.
    deleted = client.delete("/api/v1/profile", headers=alice_hdr)
    assert deleted.status_code == 200
    with factory() as db:
        assert (
            db.scalar(select(func.count()).select_from(Course).where(Course.user_id == alice_id))
            == 0
        )
        assert (
            db.scalar(select(func.count()).select_from(Note).where(Note.user_id == alice_id)) == 0
        )
        assert (
            db.scalar(select(func.count()).select_from(Topic).where(Topic.user_id == alice_id)) == 0
        )


def _find_set_cookie(headers: list[str], name: str) -> str:
    prefix = f"{name}="
    for header in headers:
        if header.startswith(prefix):
            return header
    raise AssertionError(f"Set-Cookie header for {name!r} not found in {headers!r}")


@pytest.mark.parametrize("samesite", ["lax", "none"])
def test_production_cookie_attributes_reload_rotation_and_logout(
    tmp_path: Path,
    samesite: str,
) -> None:
    db_path = tmp_path / f"prod_cookies_{samesite}.db"
    settings = Settings(
        environment="production",
        debug=False,
        cookie_secure=True,
        cookie_samesite=samesite,  # type: ignore[arg-type]
        database_url=f"sqlite:///{db_path.as_posix()}",
        jwt_secret="prod-test-secret-key-at-least-32-chars-long!",
        frontend_origin="https://learn-loop-mu.vercel.app",
        rate_limit_auth="20/minute",
        rate_limit_default="200/minute",
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)
    app = create_app(settings)

    def _override_db() -> Generator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    limiter.reset()

    try:
        with TestClient(app, base_url="https://learn-loop-mu.vercel.app") as client:
            signup_resp = client.post(
                "/api/v1/auth/signup",
                json={
                    "email": f"prod-{samesite}@example.com",
                    "password": "StrongPassword123!",
                    "display_name": "Prod User",
                    "timezone": "UTC",
                },
            )
            assert signup_resp.status_code == 201, signup_resp.text

            set_cookies = signup_resp.headers.get_list("set-cookie")
            refresh_hdr = _find_set_cookie(set_cookies, settings.refresh_cookie_name)
            csrf_hdr = _find_set_cookie(set_cookies, settings.csrf_cookie_name)

            # Verify refresh cookie attrs (HttpOnly, Secure, SameSite, Path, host-only)
            refresh_lower = refresh_hdr.lower()
            assert "httponly" in refresh_lower
            assert "secure" in refresh_lower
            assert f"samesite={samesite}" in refresh_lower
            assert "path=/api/v1/auth" in refresh_lower
            assert "max-age=2592000" in refresh_lower
            assert "domain=" not in refresh_lower

            # Verify CSRF cookie attributes (JS-readable, Secure, SameSite, Path=/, host-only)
            csrf_lower = csrf_hdr.lower()
            assert "httponly" not in csrf_lower
            assert "secure" in csrf_lower
            assert f"samesite={samesite}" in csrf_lower
            assert "path=/" in csrf_lower
            assert "max-age=2592000" in csrf_lower
            assert "domain=" not in csrf_lower

            # Simulate browser reload: client has cookies only (no Authorization bearer header)
            old_refresh = client.cookies.get(settings.refresh_cookie_name)
            csrf_val = client.cookies.get(settings.csrf_cookie_name)
            assert old_refresh and csrf_val

            # Missing/mismatched CSRF must fail with 403
            assert client.post("/api/v1/auth/refresh").status_code == 403
            assert (
                client.post(
                    "/api/v1/auth/refresh",
                    headers={settings.csrf_header_name: "wrong-csrf"},
                ).status_code
                == 403
            )

            # Valid CSRF + HttpOnly refresh cookie rotates tokens cleanly
            refreshed = client.post(
                "/api/v1/auth/refresh",
                headers={settings.csrf_header_name: csrf_val},
            )
            assert refreshed.status_code == 200, refreshed.text
            new_access = refreshed.json()["access_token"]
            new_refresh = client.cookies.get(settings.refresh_cookie_name)
            new_csrf = client.cookies.get(settings.csrf_cookie_name)
            assert new_refresh and new_refresh != old_refresh
            assert new_csrf

            # Refreshed access token authenticates protected endpoint
            me = client.get("/api/v1/profile", headers=_auth_header(new_access))
            assert me.status_code == 200, me.text

            # Logout clears both cookies with matching Secure, SameSite, Path, and HttpOnly attrs
            lo = client.post(
                "/api/v1/auth/logout",
                headers={settings.csrf_header_name: new_csrf},
            )
            assert lo.status_code == 200, lo.text
            lo_cookies = lo.headers.get_list("set-cookie")
            del_refresh = _find_set_cookie(lo_cookies, settings.refresh_cookie_name).lower()
            del_csrf = _find_set_cookie(lo_cookies, settings.csrf_cookie_name).lower()

            for hdr, expected_path, expect_httponly in (
                (del_refresh, "path=/api/v1/auth", True),
                (del_csrf, "path=/", False),
            ):
                assert "max-age=0" in hdr
                assert "secure" in hdr
                assert f"samesite={samesite}" in hdr
                assert expected_path in hdr
                assert "domain=" not in hdr
                assert ("httponly" in hdr) is expect_httponly

            # Logout revoked the token family, so replaying the cookie fails
            replay = client.post(
                "/api/v1/auth/refresh",
                headers={
                    settings.csrf_header_name: new_csrf,
                    "Cookie": (
                        f"{settings.refresh_cookie_name}={new_refresh}; "
                        f"{settings.csrf_cookie_name}={new_csrf}"
                    ),
                },
            )
            assert replay.status_code == 401
            assert replay.json()["error"]["code"] == "refresh_token_reused"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
