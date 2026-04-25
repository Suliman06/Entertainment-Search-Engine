
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from search_backend_core import EntertainmentSearchEngine, SearchOptions

router = APIRouter(prefix="/search", tags=["games"])
BASE_DIR = Path(__file__).resolve().parent
GAMES_DATASET = BASE_DIR / "games" / "games_cleaned_visual.csv"


@lru_cache(maxsize=1)
def get_games_engine() -> EntertainmentSearchEngine:
    try:
        return EntertainmentSearchEngine(
            domain="game",
            dataset_path=GAMES_DATASET,
            title_col="name",
            original_title_col="platforms",
            overview_col="description",
            genres_col="genres",
            keywords_col="platforms",
            date_col="released",
            year_col="release_year",
            poster_col="cover_image",
            rating_col="rating",
            votes_col="rating",
            popularity_col="rating",
            status_col="platforms",
            extra_columns=[
                "game_id",
                "platforms",
                "game_link",
            ],
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def enrich_game_results(results: list[dict]) -> list[dict]:
    for row in results:
        if row.get("game_link"):
            row["store_url"] = row["game_link"]
        if row.get("game_id") is not None:
            row["appid"] = row.get("game_id")
    return results


@router.get("/games")
def search_games(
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

    engine = get_games_engine()
    results = enrich_game_results(engine.search(options))
    return {
        "domain": "games",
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
