from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from search_backend_core import EntertainmentSearchEngine, SearchOptions

router = APIRouter(prefix="/search", tags=["movies"])
BASE_DIR = Path(__file__).resolve().parent
MOVIES_DATASET = BASE_DIR / "movies" / "search_movies.csv"


@lru_cache(maxsize=1)
def get_movies_engine() -> EntertainmentSearchEngine:
    try:
        return EntertainmentSearchEngine(
            domain="movie",
            dataset_path=MOVIES_DATASET,
            extra_columns=["runtime"],
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/movies")
def search_movies(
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
    released_only: bool = True,
    posters_only: bool = False,
    min_year: int | None = Query(None, ge=1800, le=2100),
    max_year: int | None = Query(None, ge=1800, le=2100),
    min_rating: float | None = Query(None, ge=0, le=10),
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

    engine = get_movies_engine()
    results = engine.search(options)
    return {
        "domain": "movies",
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
