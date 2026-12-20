"""Tests for YouTube URL parser, chapter extraction, and Data API v3 client."""

from __future__ import annotations

import json

import httpx
import pytest
from app.services.youtube import (
    AgeRestrictedError,
    DeletedVideoError,
    InvalidYouTubeURLError,
    LiveVideoError,
    MissingApiKeyError,
    PrivateVideoError,
    RegionBlockedError,
    YouTubeClient,
    YouTubeQuotaExceededError,
    parse_chapters,
    parse_iso8601_duration,
    parse_timestamp_param,
    parse_youtube_url,
)

VALID_VID = "dQw4w9WgXcQ"
VALID_PID = "PL1234567890abcdef"


@pytest.mark.parametrize(
    ("url", "expected_kind", "expected_vid", "expected_pid", "expected_start"),
    [
        (
            f"https://www.youtube.com/watch?v={VALID_VID}",
            "video",
            VALID_VID,
            None,
            None,
        ),
        (
            f"https://m.youtube.com/watch?v={VALID_VID}&list={VALID_PID}&t=1m30s",
            "video",
            VALID_VID,
            VALID_PID,
            90,
        ),
        (
            f"https://youtu.be/{VALID_VID}?t=45",
            "video",
            VALID_VID,
            None,
            45,
        ),
        (
            f"https://www.youtube.com/shorts/{VALID_VID}",
            "video",
            VALID_VID,
            None,
            None,
        ),
        (
            f"https://www.youtube.com/embed/{VALID_VID}?start=120",
            "video",
            VALID_VID,
            None,
            120,
        ),
        (
            f"https://www.youtube.com/live/{VALID_VID}",
            "video",
            VALID_VID,
            None,
            None,
        ),
        (
            f"https://www.youtube.com/playlist?list={VALID_PID}",
            "playlist",
            None,
            VALID_PID,
            None,
        ),
        (
            f"youtu.be/{VALID_VID}",
            "video",
            VALID_VID,
            None,
            None,
        ),
    ],
)
def test_parse_youtube_url_variants(
    url: str,
    expected_kind: str,
    expected_vid: str | None,
    expected_pid: str | None,
    expected_start: int | None,
) -> None:
    parsed = parse_youtube_url(url)
    assert parsed.kind == expected_kind
    assert parsed.video_id == expected_vid
    assert parsed.playlist_id == expected_pid
    assert parsed.start_seconds == expected_start
    if expected_kind == "video":
        assert parsed.canonical_url == f"https://www.youtube.com/watch?v={VALID_VID}"
    else:
        assert parsed.canonical_url == f"https://www.youtube.com/playlist?list={VALID_PID}"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "https://vimeo.com/123456",
        "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "javascript:alert(1)",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/",
        "https://www.youtube.com/playlist",
    ],
)
def test_parse_youtube_url_rejects_invalid(bad_url: str) -> None:
    with pytest.raises(InvalidYouTubeURLError):
        parse_youtube_url(bad_url)


def test_parse_timestamp_param_and_iso_duration() -> None:
    assert parse_timestamp_param("1h2m3s") == 3723
    assert parse_timestamp_param("90s") == 90
    assert parse_timestamp_param("75") == 75
    assert parse_timestamp_param("invalid") is None
    assert parse_iso8601_duration("PT1H2M3S") == 3723
    assert parse_iso8601_duration("P1DT2H") == 93600
    assert parse_iso8601_duration("PT45S") == 45


def test_parse_chapters_from_description() -> None:
    desc = """
    Welcome to the course!
    0:00 Introduction
    05:30 Core Mental Models
    - 18:45 - Hands-on Demo
    1:02:00 Summary & Wrap-up
    """
    chapters = parse_chapters(desc, duration_seconds=4200)
    assert len(chapters) == 4
    assert chapters[0].start_seconds == 0
    assert chapters[0].end_seconds == 330
    assert chapters[1].title == "Core Mental Models"
    assert chapters[2].start_seconds == 1125
    assert chapters[3].start_seconds == 3720
    assert chapters[3].end_seconds == 4200


def test_parse_chapters_requires_zero_start_when_strict() -> None:
    desc = "01:00 Not starting at zero\n05:00 Next"
    assert parse_chapters(desc) == []
    assert len(parse_chapters(desc, require_zero_start=False)) == 2


def test_parse_chapters_ignores_invalid_clock_timestamps() -> None:
    desc = "0:00 Intro\n0:99 Bogus\n1:65:00 Also Bogus\n05:00 Real Section"
    chapters = parse_chapters(desc, duration_seconds=600)
    assert [(c.start_seconds, c.title) for c in chapters] == [
        (0, "Intro"),
        (300, "Real Section"),
    ]


@pytest.mark.asyncio
async def test_client_network_error_maps_to_youtube_api_error() -> None:
    from app.services.youtube import YouTubeAPIError

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(YouTubeAPIError):
        await _mock_client(handler).get_video(VALID_VID)


@pytest.mark.asyncio
async def test_client_deleted_upload_status_maps_to_deleted_error() -> None:
    payload = {
        "items": [
            {
                "status": {"uploadStatus": "deleted", "privacyStatus": "public"},
                "snippet": {},
                "contentDetails": {},
            }
        ]
    }
    client = _mock_client(lambda req: httpx.Response(200, json=payload))
    with pytest.raises(DeletedVideoError):
        await client.get_video(VALID_VID)


def _mock_client(handler) -> YouTubeClient:
    transport = httpx.MockTransport(handler)
    http = httpx.AsyncClient(transport=transport)
    return YouTubeClient(api_key="test-key", http_client=http)


@pytest.mark.asyncio
async def test_client_missing_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    client = YouTubeClient(api_key="")
    with pytest.raises(MissingApiKeyError):
        await client.get_video(VALID_VID)


@pytest.mark.asyncio
async def test_client_video_success_with_chapters() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": VALID_VID,
                        "snippet": {
                            "title": "Linear Algebra Lecture",
                            "description": "0:00 Intro\n10:00 Vectors\n25:00 Matrices",
                            "channelTitle": "Math Lab",
                            "publishedAt": "2024-03-15T10:30:00Z",
                            "liveBroadcastContent": "none",
                            "thumbnails": {"high": {"url": "https://img/high.jpg"}},
                        },
                        "contentDetails": {"duration": "PT40M"},
                        "status": {"privacyStatus": "public"},
                    }
                ]
            },
        )

    meta = await _mock_client(handler).get_video(VALID_VID)
    assert meta.video_id == VALID_VID
    assert meta.channel_title == "Math Lab"
    assert meta.published_at == "2024-03-15T10:30:00Z"
    assert meta.duration_seconds == 2400
    assert len(meta.chapters) == 3
    assert meta.thumbnail_url == "https://img/high.jpg"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("payload", "region", "exc_type"),
    [
        ({"items": []}, None, DeletedVideoError),
        (
            {
                "items": [
                    {
                        "status": {"privacyStatus": "private"},
                        "snippet": {},
                        "contentDetails": {},
                    }
                ]
            },
            None,
            PrivateVideoError,
        ),
        (
            {
                "items": [
                    {
                        "status": {"privacyStatus": "public"},
                        "snippet": {"liveBroadcastContent": "live"},
                        "contentDetails": {},
                    }
                ]
            },
            None,
            LiveVideoError,
        ),
        (
            {
                "items": [
                    {
                        "status": {"privacyStatus": "public"},
                        "snippet": {"liveBroadcastContent": "none"},
                        "contentDetails": {"contentRating": {"ytRating": "ytAgeRestricted"}},
                    }
                ]
            },
            None,
            AgeRestrictedError,
        ),
        (
            {
                "items": [
                    {
                        "status": {"privacyStatus": "public"},
                        "snippet": {"liveBroadcastContent": "none"},
                        "contentDetails": {"regionRestriction": {"blocked": ["IN", "GB"]}},
                    }
                ]
            },
            "in",
            RegionBlockedError,
        ),
    ],
)
async def test_client_typed_error_mapping(
    payload: dict,
    region: str | None,
    exc_type: type[Exception],
) -> None:
    client = _mock_client(lambda req: httpx.Response(200, json=payload))
    with pytest.raises(exc_type):
        await client.get_video(VALID_VID, region_code=region)


@pytest.mark.asyncio
async def test_client_quota_exceeded_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            content=json.dumps(
                {
                    "error": {
                        "message": "Quota exceeded",
                        "errors": [{"reason": "quotaExceeded"}],
                    }
                }
            ),
            headers={"content-type": "application/json"},
        )

    with pytest.raises(YouTubeQuotaExceededError):
        await _mock_client(handler).get_video(VALID_VID)


@pytest.mark.asyncio
async def test_client_playlist_pagination() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if request.url.path.endswith("/playlists"):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "snippet": {
                                "title": "CS101",
                                "description": "Intro course",
                                "channelTitle": "Uni",
                                "publishedAt": "2024-01-01T00:00:00Z",
                            },
                            "status": {"privacyStatus": "public"},
                        }
                    ]
                },
            )
        if "pageToken" not in request.url.params:
            return httpx.Response(
                200,
                json={
                    "nextPageToken": "p2",
                    "items": [
                        {
                            "snippet": {"title": "Lesson 1", "position": 0},
                            "contentDetails": {"videoId": "vid00000001"},
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "snippet": {"title": "Lesson 2", "position": 1},
                        "contentDetails": {"videoId": "vid00000002"},
                    }
                ]
            },
        )

    playlist = await _mock_client(handler).get_playlist(VALID_PID, max_items=10)
    assert playlist.title == "CS101"
    assert playlist.published_at == "2024-01-01T00:00:00Z"
    assert [i.video_id for i in playlist.items] == ["vid00000001", "vid00000002"]
    assert calls == 3


@pytest.mark.asyncio
async def test_client_playlist_not_found_and_private() -> None:
    from app.services.youtube import PlaylistNotFoundError

    empty_client = _mock_client(lambda req: httpx.Response(200, json={"items": []}))
    with pytest.raises(PlaylistNotFoundError):
        await empty_client.get_playlist(VALID_PID)

    private_client = _mock_client(
        lambda req: httpx.Response(
            200,
            json={
                "items": [
                    {
                        "snippet": {"title": "Secret"},
                        "status": {"privacyStatus": "private"},
                    }
                ]
            },
        )
    )
    with pytest.raises(PrivateVideoError):
        await private_client.get_playlist(VALID_PID)


@pytest.mark.asyncio
async def test_client_timeout_maps_to_youtube_timeout_error() -> None:
    from app.services.youtube.client import YouTubeTimeoutError

    def _timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    with pytest.raises(YouTubeTimeoutError) as exc_info:
        await _mock_client(_timeout_handler).get_video(VALID_VID)
    assert exc_info.value.code == "youtube_timeout"
    assert exc_info.value.http_status == 504
