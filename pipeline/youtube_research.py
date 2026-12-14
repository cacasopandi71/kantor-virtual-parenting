"""Free, read-only YouTube public-video research helpers.

Uses only the public YouTube Data API v3 search/list endpoints.
No OAuth, upload, comment, playlist, or channel-management scopes.
"""
import csv
import io
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


_API_ROOT = "https://www.googleapis.com/youtube/v3"
_MAX_RESULTS = 25


class YouTubeResearchError(RuntimeError):
    """Safe, user-facing error for public research requests."""


def _clean_text(value, limit=120):
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:limit]


def _api_get(resource, params, api_key=None, opener=urlopen, timeout=12):
    key = api_key or os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
    if not key:
        raise YouTubeResearchError("YOUTUBE_DATA_API_KEY belum dikonfigurasi.")
    query = dict(params)
    query["key"] = key
    url = f"{_API_ROOT}/{resource}?{urlencode(query)}"
    request = Request(url, headers={"Accept": "application/json"})
    try:
        with opener(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Do not expose the request URL (which contains the API key) or raw body.
        if exc.code == 403:
            raise YouTubeResearchError("Akses API ditolak atau kuota YouTube API habis.") from None
        if exc.code == 400:
            raise YouTubeResearchError("Parameter riset YouTube tidak valid.") from None
        raise YouTubeResearchError(f"YouTube API mengalami HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError):
        raise YouTubeResearchError("YouTube API tidak dapat dijangkau saat ini.") from None
    except (ValueError, UnicodeDecodeError):
        raise YouTubeResearchError("Respons YouTube API tidak dapat dibaca.") from None
    if not isinstance(payload, dict):
        raise YouTubeResearchError("Format respons YouTube API tidak valid.")
    return payload


def search_public_videos(query, max_results=10, region_code="ID", published_after=None,
                         api_key=None, opener=urlopen):
    """Search public videos and enrich results with public view/like/comment counts."""
    query = _clean_text(query, 100)
    if not query:
        raise ValueError("Kata kunci riset wajib diisi.")
    if not isinstance(max_results, int) or not 1 <= max_results <= _MAX_RESULTS:
        raise ValueError(f"max_results harus antara 1 dan {_MAX_RESULTS}.")
    if not re.fullmatch(r"[A-Z]{2}", region_code):
        raise ValueError("region_code harus berupa kode negara dua huruf kapital.")

    search_params = {
        "part": "snippet",
        "type": "video",
        "q": query,
        "maxResults": max_results,
        "regionCode": region_code,
        "relevanceLanguage": "id",
        "safeSearch": "moderate",
    }
    if published_after:
        # Let the API validate RFC3339; reject arbitrary long strings early.
        if not isinstance(published_after, str) or len(published_after) > 40:
            raise ValueError("published_after harus berupa tanggal RFC3339.")
        search_params["publishedAfter"] = published_after

    search_data = _api_get("search", search_params, api_key=api_key, opener=opener)
    items = search_data.get("items", [])
    video_ids = [
        item.get("id", {}).get("videoId")
        for item in items
        if isinstance(item, dict) and item.get("id", {}).get("videoId")
    ]
    if not video_ids:
        return []

    stats_data = _api_get(
        "videos",
        {"part": "statistics,contentDetails", "id": ",".join(video_ids)},
        api_key=api_key,
        opener=opener,
    )
    stats_by_id = {
        item.get("id"): item
        for item in stats_data.get("items", [])
        if isinstance(item, dict) and item.get("id")
    }

    results = []
    for item in items:
        video_id = item.get("id", {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet", {})
        stats = stats_by_id.get(video_id, {}).get("statistics", {})
        results.append({
            "video_id": video_id,
            "title": _clean_text(snippet.get("title"), 200),
            "channel_title": _clean_text(snippet.get("channelTitle"), 120),
            "published_at": _clean_text(snippet.get("publishedAt"), 40),
            "description": _clean_text(snippet.get("description"), 300),
            "views": int(stats.get("viewCount", 0) or 0),
            "likes": int(stats.get("likeCount", 0) or 0),
            "comments": int(stats.get("commentCount", 0) or 0),
            "url": f"https://www.youtube.com/watch?v={video_id}",
        })
    return results


def google_trends_explore_url(query, geo="ID"):
    """Build a normal Google Trends Explore URL; no scraping or unofficial API."""
    query = _clean_text(query, 100)
    if not query:
        raise ValueError("Kata kunci tren wajib diisi.")
    if not re.fullmatch(r"[A-Z]{2}", geo):
        raise ValueError("geo harus berupa kode negara dua huruf kapital.")
    return "https://trends.google.com/trends/explore?" + urlencode({
        "date": "today 12-m",
        "geo": geo,
        "q": query,
    })


def parse_google_trends_csv(csv_text):
    """Parse a user-exported Google Trends CSV without network access."""
    if not isinstance(csv_text, str) or len(csv_text) > 2_000_000:
        raise ValueError("CSV Trends tidak valid atau terlalu besar.")
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames or len(reader.fieldnames) < 2:
        raise ValueError("CSV Trends harus memiliki kolom waktu dan minat.")
    rows = []
    for row in reader:
        if not row:
            continue
        rows.append({
            "period": _clean_text(row.get(reader.fieldnames[0]), 40),
            "interest": _clean_text(row.get(reader.fieldnames[1]), 30),
        })
    return rows
