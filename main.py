from __future__ import annotations

from pathlib import Path
from typing import Any
from dataclasses import asdict

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from games_api import get_games_engine, router as games_router
from movies_api import get_movies_engine, router as movies_router
from music_api import get_music_engine, router as music_router
from search_backend_core import SearchOptions
from tvshows_api import get_tv_engine, router as tvshows_router

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Entertainment Search API",
    version="3.2.0",
    description="Hybrid multi-domain search API and frontend for movies, TV shows, games and music.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
if (BASE_DIR / "music_images").exists():
    app.mount("/music-images", StaticFiles(directory=BASE_DIR / "music_images"), name="music-images")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.include_router(movies_router)
app.include_router(tvshows_router)
app.include_router(games_router)
app.include_router(music_router)


DOMAIN_CONFIG: dict[str, dict[str, Any]] = {
    "movies": {"label": "Movies", "engine": get_movies_engine},
    "tvshows": {"label": "TV Shows", "engine": get_tv_engine},
    "games": {"label": "Games", "engine": get_games_engine},
    "music": {"label": "Music", "engine": get_music_engine},
}


def _build_options(
    query: str,
    limit: int,
    sort_by: str,
    exact_match: bool,
    titles_only: bool,
    include_overview: bool,
    include_keywords: bool,
    include_genres: bool,
    released_only: bool,
    min_year: int | None,
    max_year: int | None,
    min_rating: float | None,
    min_votes: int | None,
    min_popularity: float | None,
    min_score: float | None,
) -> SearchOptions:
    return SearchOptions(
        query=query,
        limit=limit,
        sort_by=sort_by,
        exact_match=exact_match,
        titles_only=titles_only,
        include_overview=include_overview,
        include_keywords=include_keywords,
        include_genres=include_genres,
        released_only=released_only,
        posters_only=False,
        min_year=min_year,
        max_year=max_year,
        min_rating=min_rating,
        min_votes=min_votes,
        min_popularity=min_popularity,
        min_score=min_score,
    )


@app.get("/", response_class=HTMLResponse)
def homepage(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "app_name": "Entertainment Search Engine",
            "domains": [
                {"key": key, "label": config["label"]}
                for key, config in DOMAIN_CONFIG.items()
            ],
        },
    )


@app.get("/api")
def api_root():
    return {
        "name": "Entertainment Search API",
        "status": "running",
        "available_endpoints": [
            "/search/movies",
            "/search/tvshows",
            "/search/games",
            "/search/music",
            "/search/all",
            "/api/stats",
            "/api/suggest",
            "/health",
            "/docs",
        ],
        "notes": "Movies, TV shows, games, and music are all connected through a shared search interface. Games now use direct cover-image URLs and music supports local image paths or live artwork fallback.",
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "domains": {key: "enabled" for key in DOMAIN_CONFIG},
    }


@app.get("/search/all")
def search_all(
    query: str = Query(..., min_length=1, description="Free-text query"),
    domain: str = Query("all", pattern="^(all|movies|tvshows|games|music)$"),
    limit: int = Query(24, ge=1, le=100),
    sort_by: str = Query("relevance", pattern="^(relevance|rating|popularity|newest|title)$"),
    exact_match: bool = False,
    titles_only: bool = False,
    include_overview: bool = True,
    include_keywords: bool = True,
    include_genres: bool = True,
    released_only: bool = True,
    min_year: int | None = Query(None, ge=1800, le=2100),
    max_year: int | None = Query(None, ge=1800, le=2100),
    min_rating: float | None = Query(None, ge=0),
    min_votes: int | None = Query(None, ge=0),
    min_popularity: float | None = Query(None, ge=0),
    min_score: float | None = Query(None, ge=0, le=1),
):
    selected_domains = list(DOMAIN_CONFIG.keys()) if domain == "all" else [domain]

    effective_released = released_only
    if domain in {"games", "music"}:
        effective_released = False

    options = _build_options(
        query=query,
        limit=limit,
        sort_by=sort_by,
        exact_match=exact_match,
        titles_only=titles_only,
        include_overview=include_overview,
        include_keywords=include_keywords,
        include_genres=include_genres,
        released_only=effective_released,
        min_year=min_year,
        max_year=max_year,
        min_rating=min_rating,
        min_votes=min_votes,
        min_popularity=min_popularity,
        min_score=min_score,
    )

    merged_results: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    per_domain_limit = max(8, min(limit, 30))
    for domain_key in selected_domains:
        engine = DOMAIN_CONFIG[domain_key]["engine"]()
        domain_options = SearchOptions(**{**asdict(options), "limit": per_domain_limit})
        # Games and music should not be filtered by release heuristics from movie/tv domains.
        if domain_key in {"games", "music"}:
            domain_options.released_only = False
        results = engine.search(domain_options)
        counts[domain_key] = len(results)
        merged_results.extend(results)

    if sort_by == "rating":
        merged_results.sort(key=lambda r: ((r.get("vote_average") or 0), (r.get("score") or 0), (r.get("vote_count") or 0)), reverse=True)
    elif sort_by == "popularity":
        merged_results.sort(key=lambda r: ((r.get("popularity") or 0), (r.get("score") or 0), (r.get("vote_count") or 0)), reverse=True)
    elif sort_by == "newest":
        merged_results.sort(key=lambda r: ((r.get("release_year") or 0), (r.get("score") or 0)), reverse=True)
    elif sort_by == "title":
        merged_results.sort(key=lambda r: ((r.get("title") or "").lower(), -(r.get("score") or 0)))
    else:
        merged_results.sort(key=lambda r: ((r.get("score") or 0), (r.get("popularity") or 0), (r.get("vote_count") or 0), (r.get("vote_average") or 0)), reverse=True)

    merged_results = merged_results[:limit]

    return {
        "domain": domain,
        "query": query,
        "count": len(merged_results),
        "results": merged_results,
        "counts_by_domain": counts,
        "applied_filters": {
            "sort_by": sort_by,
            "exact_match": exact_match,
            "titles_only": titles_only,
            "include_overview": include_overview,
            "include_keywords": include_keywords,
            "include_genres": include_genres,
            "released_only": released_only,
            "min_year": min_year,
            "max_year": max_year,
            "min_rating": min_rating,
            "min_votes": min_votes,
            "min_popularity": min_popularity,
            "min_score": min_score,
            "limit": limit,
        },
    }


@app.get("/api/stats")
def stats():
    movie_engine = get_movies_engine()
    tv_engine = get_tv_engine()
    games_engine = get_games_engine()
    music_engine = get_music_engine()

    return {
        "total_records": int(len(movie_engine.df) + len(tv_engine.df) + len(games_engine.df) + len(music_engine.df)),
        "domains": {
            "movies": int(len(movie_engine.df)),
            "tvshows": int(len(tv_engine.df)),
            "games": int(len(games_engine.df)),
            "music": int(len(music_engine.df)),
        },
        "labels": {key: value["label"] for key, value in DOMAIN_CONFIG.items()},
    }


@app.get("/api/suggest")
def suggest(
    q: str = Query("", description="Partial query"),
    domain: str = Query("all", pattern="^(all|movies|tvshows|games|music)$"),
    limit: int = Query(8, ge=1, le=20),
):
    query = (q or "").strip().lower()
    if not query:
        return {"query": q, "suggestions": []}

    selected_domains = list(DOMAIN_CONFIG.keys()) if domain == "all" else [domain]
    suggestions: list[str] = []
    seen: set[str] = set()

    for domain_key in selected_domains:
        engine = DOMAIN_CONFIG[domain_key]["engine"]()
        title_col = engine.title_col
        original_col = engine.original_title_col
        candidates = []
        if title_col in engine.df.columns:
            candidates.extend(engine.df[title_col].dropna().astype(str).tolist())
        if original_col in engine.df.columns and original_col != title_col:
            candidates.extend(engine.df[original_col].dropna().astype(str).tolist())

        for value in candidates:
            clean_value = value.strip()
            if not clean_value:
                continue
            lowered = clean_value.lower()
            if query in lowered and lowered not in seen:
                suggestions.append(clean_value)
                seen.add(lowered)
            if len(suggestions) >= limit:
                return {"query": q, "suggestions": suggestions[:limit]}

    return {"query": q, "suggestions": suggestions[:limit]}
