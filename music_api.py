
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import urlopen
import json

from fastapi import APIRouter, HTTPException, Query

from search_backend_core import EntertainmentSearchEngine, SearchOptions

router = APIRouter(prefix="/search", tags=["music"])
BASE_DIR = Path(__file__).resolve().parent
MUSIC_DATASET = BASE_DIR / "music" / "music_cleaned_visual.csv"


@lru_cache(maxsize=512)
def fetch_itunes_artwork(title: str, creator: str) -> str | None:
    q = " ".join(part for part in [title, creator] if part).strip()
    if not q:
        return None
    url = f"https://itunes.apple.com/search?term={quote_plus(q)}&entity=song&limit=1"
    try:
        with urlopen(url, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        items = payload.get("results") or []
        if not items:
            return None
        artwork = items[0].get("artworkUrl100") or items[0].get("artworkUrl60")
        if not artwork:
            return None
        return artwork.replace("100x100bb", "600x600bb").replace("60x60bb", "600x600bb")
    except Exception:
        return None


def enrich_music_results(results: list[dict]) -> list[dict]:
    for row in results:
        poster = str(row.get("poster_path") or "").strip()
        if poster and poster.startswith("/music-images/"):
            # use local image path if files are provided later
            continue
        # fallback to live artwork lookup
        fetched = fetch_itunes_artwork(
            str(row.get("title", "")),
            str(row.get("creator", "")),
        )
        if fetched:
            row["poster_path"] = fetched
    return results


@lru_cache(maxsize=1)
def get_music_engine() -> EntertainmentSearchEngine:
    try:
        return EntertainmentSearchEngine(
            domain="music",
            dataset_path=MUSIC_DATASET,
            title_col="track_name",
            original_title_col="creator",
            overview_col="search_text",
            genres_col="album_name",
            keywords_col="creator",
            date_col="album_release_date",
            year_col="release_year",
            poster_col="poster_path",
            rating_col="track_popularity",
            votes_col="track_duration_ms",
            popularity_col="track_popularity",
            status_col="creator",
            extra_columns=[
                "creator",
                "album_name",
                "track_duration_ms",
                "images_path",
            ],
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/music")
def search_music(
    query: str = Query(..., min_length=1, description="Free-text query"),
    top_n: int | None = Query(None, ge=1, le=100),
    top_k: int | None = Query(None, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),
    sort_by: str = Query("relevance", pattern="^(relevance|rating|popularity|newest|title)$"),
    exact_match: bool = False,
    titles_only: bool = False,
    include_overview: bool = True,
    include_keywords: bool = True,
    include_genres: bool = True,
    released_only: bool = False,
    posters_only: bool = False,
    min_year: int | None = Query(None, ge=1800, le=2100),
    max_year: int | None = Query(None, ge=1800, le=2100),
    min_rating: float | None = Query(None, ge=0),
    min_votes: int | None = Query(None, ge=0),
    min_popularity: float | None = Query(None, ge=0),
    min_score: float | None = Query(None, ge=0, le=1),
):
    resolved_limit = limit or top_n or top_k or 10
    options = SearchOptions(
        query=query,
        limit=resolved_limit,
        sort_by=sort_by,
        exact_match=exact_match,
        titles_only=titles_only,
        include_overview=include_overview,
        include_keywords=include_keywords,
        include_genres=include_genres,
        released_only=released_only,
        posters_only=posters_only,
        min_year=min_year,
        max_year=max_year,
        min_rating=min_rating,
        min_votes=min_votes,
        min_popularity=min_popularity,
        min_score=min_score,
    )

    engine = get_music_engine()
    results = enrich_music_results(engine.search(options))
    return {
        "domain": "music",
        "query": query,
        "count": len(results),
        "results": results,
        "applied_filters": {
            "sort_by": sort_by,
            "exact_match": exact_match,
            "titles_only": titles_only,
            "include_overview": include_overview,
            "include_keywords": include_keywords,
            "include_genres": include_genres,
            "released_only": released_only,
            "posters_only": posters_only,
            "min_year": min_year,
            "max_year": max_year,
            "min_rating": min_rating,
            "min_votes": min_votes,
            "min_popularity": min_popularity,
            "min_score": min_score,
            "limit": resolved_limit,
        },
    }
