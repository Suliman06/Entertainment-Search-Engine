from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

TOKEN_RE = re.compile(r"[a-z0-9]+")
WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(value: Any) -> str:
    """Normalize free text for stable matching."""
    if value is None:
        return ""
    text = str(value)
    if text.strip().lower() in {"nan", "none", "null"}:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[_/|]+", " ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(normalize_text(text))


@dataclass(slots=True)
class SearchOptions:
    query: str
    limit: int = 10
    sort_by: str = "relevance"
    exact_match: bool = False
    titles_only: bool = False
    include_overview: bool = True
    include_keywords: bool = True
    include_genres: bool = True
    released_only: bool = True
    posters_only: bool = False
    min_year: int | None = None
    max_year: int | None = None
    min_rating: float | None = None
    min_votes: int | None = None
    min_popularity: float | None = None
    min_score: float | None = None


class EntertainmentSearchEngine:
    """Reusable hybrid lexical search engine for entertainment datasets."""

    def __init__(
        self,
        *,
        domain: str,
        dataset_path: str | Path,
        title_col: str = "title",
        original_title_col: str = "original_title",
        overview_col: str = "overview",
        genres_col: str = "genres",
        keywords_col: str = "keywords",
        date_col: str = "release_date",
        year_col: str = "release_year",
        poster_col: str = "poster_path",
        rating_col: str = "vote_average",
        votes_col: str = "vote_count",
        popularity_col: str = "popularity",
        status_col: str = "status",
        adult_col: str = "adult",
        extra_columns: Iterable[str] | None = None,
    ) -> None:
        self.domain = domain
        self.dataset_path = Path(dataset_path)
        self.title_col = title_col
        self.original_title_col = original_title_col
        self.overview_col = overview_col
        self.genres_col = genres_col
        self.keywords_col = keywords_col
        self.date_col = date_col
        self.year_col = year_col
        self.poster_col = poster_col
        self.rating_col = rating_col
        self.votes_col = votes_col
        self.popularity_col = popularity_col
        self.status_col = status_col
        self.adult_col = adult_col
        self.extra_columns = list(extra_columns or [])
        self.df = self._load_dataset()

    def _load_dataset(self) -> pd.DataFrame:
        if not self.dataset_path.exists():
            raise FileNotFoundError(f"Dataset not found: {self.dataset_path}")

        df = pd.read_csv(self.dataset_path)
        df = df.copy()

        needed_string_cols = {
            self.title_col,
            self.original_title_col,
            self.overview_col,
            self.genres_col,
            self.keywords_col,
            self.date_col,
            self.poster_col,
            self.status_col,
            "id",
        }
        for column in needed_string_cols:
            if column not in df.columns:
                df[column] = ""

        needed_numeric_cols = {self.year_col, self.rating_col, self.votes_col, self.popularity_col}
        for column in needed_numeric_cols:
            if column not in df.columns:
                df[column] = 0

        if self.adult_col not in df.columns:
            df[self.adult_col] = False

        for column in [self.rating_col, self.votes_col, self.popularity_col, self.year_col]:
            df[column] = pd.to_numeric(df[column], errors="coerce")

        if self.date_col in df.columns:
            parsed_dates = pd.to_datetime(df[self.date_col], errors="coerce")
            df[self.date_col] = parsed_dates.dt.strftime("%Y-%m-%d").fillna("")
            if self.year_col not in df.columns or df[self.year_col].isna().all():
                df[self.year_col] = parsed_dates.dt.year
            else:
                df[self.year_col] = df[self.year_col].fillna(parsed_dates.dt.year)

        for column in [self.title_col, self.original_title_col, self.overview_col, self.genres_col, self.keywords_col, self.poster_col, self.status_col]:
            df[column] = df[column].fillna("").astype(str)

        df["_title_norm"] = df[self.title_col].map(normalize_text)
        df["_original_title_norm"] = df[self.original_title_col].map(normalize_text)
        df["_overview_norm"] = df[self.overview_col].map(normalize_text)
        df["_genres_norm"] = df[self.genres_col].map(normalize_text)
        df["_keywords_norm"] = df[self.keywords_col].map(normalize_text)
        df["_poster_present"] = df[self.poster_col].astype(str).str.strip().ne("")
        df["_status_norm"] = df[self.status_col].map(normalize_text)
        df["_adult_bool"] = df[self.adult_col].fillna(False).astype(bool)
        df["_release_year_num"] = pd.to_numeric(df[self.year_col], errors="coerce")
        df["_rating_num"] = pd.to_numeric(df[self.rating_col], errors="coerce")
        df["_votes_num"] = pd.to_numeric(df[self.votes_col], errors="coerce")
        df["_popularity_num"] = pd.to_numeric(df[self.popularity_col], errors="coerce")

        # Text blob used for fast candidate generation.
        df["_search_blob"] = (
            df["_title_norm"]
            + " "
            + df["_original_title_norm"]
            + " "
            + df["_genres_norm"]
            + " "
            + df["_keywords_norm"]
            + " "
            + df["_overview_norm"]
        ).str.strip()

        return df

    def _released_mask(self, df: pd.DataFrame) -> pd.Series:
        if self.domain == "movie":
            if self.status_col in df.columns:
                status_norm = df["_status_norm"]
                return (~df["_adult_bool"]) & status_norm.isin({"released", "post production", "rumored"}).replace({True: True, False: False})
            return (~df["_adult_bool"]) & df[self.date_col].astype(str).str.strip().ne("")

        if self.domain == "tv":
            status_norm = df["_status_norm"]
            # Allow shows that have aired and are ongoing, but exclude planned/unknown rows.
            return (~df["_adult_bool"]) & df[self.date_col].astype(str).str.strip().ne("") & (~status_norm.isin({"planned"}))

        return ~df["_adult_bool"]

    def _apply_filters(self, df: pd.DataFrame, options: SearchOptions) -> pd.DataFrame:
        filtered = df

        if options.released_only:
            filtered = filtered[self._released_mask(filtered)]

        if options.posters_only:
            filtered = filtered[filtered["_poster_present"]]

        if options.min_year is not None:
            filtered = filtered[filtered["_release_year_num"].fillna(-1) >= options.min_year]

        if options.max_year is not None:
            filtered = filtered[filtered["_release_year_num"].fillna(9999) <= options.max_year]

        if options.min_rating is not None:
            filtered = filtered[filtered["_rating_num"].fillna(0) >= options.min_rating]

        if options.min_votes is not None:
            filtered = filtered[filtered["_votes_num"].fillna(0) >= options.min_votes]

        if options.min_popularity is not None:
            filtered = filtered[filtered["_popularity_num"].fillna(0) >= options.min_popularity]

        return filtered

    def _candidate_mask(self, df: pd.DataFrame, options: SearchOptions, tokens: list[str], normalized_query: str) -> pd.Series:
        if not tokens:
            return pd.Series(False, index=df.index)

        escaped_tokens = [re.escape(token) for token in tokens]
        any_token_pattern = r"\\b(?:" + "|".join(escaped_tokens) + r")\\b"

        fields = [df["_title_norm"], df["_original_title_norm"]]
        if not options.titles_only:
            if options.include_genres:
                fields.append(df["_genres_norm"])
            if options.include_keywords:
                fields.append(df["_keywords_norm"])
            if options.include_overview:
                fields.append(df["_overview_norm"])

        mask = pd.Series(False, index=df.index)
        for field in fields:
            mask = mask | field.str.contains(any_token_pattern, regex=True, na=False)

        if normalized_query:
            phrase_pattern = re.escape(normalized_query)
            for field in fields:
                mask = mask | field.str.contains(phrase_pattern, regex=True, na=False)

        return mask

    def _score_candidates(self, candidates: pd.DataFrame, options: SearchOptions, tokens: list[str], normalized_query: str) -> pd.DataFrame:
        result = candidates.copy()
        raw_score = np.zeros(len(result), dtype=float)
        token_hit_matrix = np.zeros((len(result), len(tokens)), dtype=int) if tokens else np.zeros((len(result), 0), dtype=int)

        title_norm = result["_title_norm"]
        original_norm = result["_original_title_norm"]
        overview_norm = result["_overview_norm"]
        genres_norm = result["_genres_norm"]
        keywords_norm = result["_keywords_norm"]

        if normalized_query:
            title_exact = title_norm.eq(normalized_query)
            original_exact = original_norm.eq(normalized_query)
            title_phrase = title_norm.str.contains(re.escape(normalized_query), regex=True, na=False)
            original_phrase = original_norm.str.contains(re.escape(normalized_query), regex=True, na=False)
            title_prefix = title_norm.str.startswith(normalized_query)

            raw_score += title_exact.astype(float) * (16.0 if options.exact_match else 12.0)
            raw_score += original_exact.astype(float) * 8.0
            raw_score += title_phrase.astype(float) * 7.0
            raw_score += original_phrase.astype(float) * 3.5
            raw_score += title_prefix.astype(float) * 3.5

        for idx, token in enumerate(tokens):
            pattern = rf"\\b{re.escape(token)}\\b"
            title_hits = title_norm.str.count(pattern)
            original_hits = original_norm.str.count(pattern)
            genre_hits = genres_norm.str.count(pattern) if options.include_genres and not options.titles_only else 0
            keyword_hits = keywords_norm.str.count(pattern) if options.include_keywords and not options.titles_only else 0
            overview_hits = overview_norm.str.count(pattern) if options.include_overview and not options.titles_only else 0

            token_hit_any = (
                (title_hits > 0)
                | (original_hits > 0)
                | (genre_hits > 0 if not isinstance(genre_hits, int) else False)
                | (keyword_hits > 0 if not isinstance(keyword_hits, int) else False)
                | (overview_hits > 0 if not isinstance(overview_hits, int) else False)
            )
            token_hit_matrix[:, idx] = token_hit_any.astype(int)

            raw_score += title_hits.to_numpy(dtype=float) * 5.0
            raw_score += original_hits.to_numpy(dtype=float) * 2.6
            if not options.titles_only:
                if not isinstance(genre_hits, int):
                    raw_score += genre_hits.to_numpy(dtype=float) * 2.4
                if not isinstance(keyword_hits, int):
                    raw_score += keyword_hits.to_numpy(dtype=float) * 2.2
                if not isinstance(overview_hits, int):
                    raw_score += overview_hits.to_numpy(dtype=float) * 1.15

        if len(tokens) > 0:
            coverage = token_hit_matrix.sum(axis=1) / len(tokens)
            raw_score += coverage * 5.0

        # Metadata boost keeps famous, well-rated titles near the top without overpowering lexical relevance.
        rating_norm = result["_rating_num"].fillna(0).clip(lower=0).to_numpy(dtype=float) / 10.0
        votes_arr = result["_votes_num"].fillna(0).clip(lower=0).to_numpy(dtype=float)
        pop_arr = result["_popularity_num"].fillna(0).clip(lower=0).to_numpy(dtype=float)

        vote_norm = np.log1p(votes_arr)
        if vote_norm.max() > 0:
            vote_norm = vote_norm / vote_norm.max()

        pop_norm = np.log1p(pop_arr)
        if pop_norm.max() > 0:
            pop_norm = pop_norm / pop_norm.max()

        raw_score += (rating_norm * 1.2) + (vote_norm * 0.8) + (pop_norm * 0.8)

        result["_raw_score"] = raw_score
        max_score = float(result["_raw_score"].max()) if len(result) else 0.0
        if max_score > 0:
            result["score"] = result["_raw_score"] / max_score
        else:
            result["score"] = 0.0

        return result

    def _sort_results(self, df: pd.DataFrame, sort_by: str) -> pd.DataFrame:
        mode = (sort_by or "relevance").lower()
        if mode == "rating":
            return df.sort_values(by=["_rating_num", "score", "_votes_num", "_popularity_num"], ascending=[False, False, False, False])
        if mode == "popularity":
            return df.sort_values(by=["_popularity_num", "score", "_votes_num", "_rating_num"], ascending=[False, False, False, False])
        if mode == "newest":
            return df.sort_values(by=["_release_year_num", "score", "_popularity_num"], ascending=[False, False, False])
        if mode == "title":
            return df.sort_values(by=[self.title_col, "score"], ascending=[True, False])
        return df.sort_values(by=["score", "_popularity_num", "_votes_num", "_rating_num"], ascending=[False, False, False, False])

    def search(self, options: SearchOptions) -> list[dict[str, Any]]:
        normalized_query = normalize_text(options.query)
        tokens = tokenize(options.query)
        if not normalized_query or not tokens:
            return []

        filtered = self._apply_filters(self.df, options)
        if filtered.empty:
            return []

        candidate_mask = self._candidate_mask(filtered, options, tokens, normalized_query)
        candidates = filtered[candidate_mask].copy()
        if candidates.empty:
            return []

        scored = self._score_candidates(candidates, options, tokens, normalized_query)

        if options.min_score is not None:
            scored = scored[scored["score"] >= options.min_score]
        if scored.empty:
            return []

        ranked = self._sort_results(scored, options.sort_by)
        limit = max(1, min(int(options.limit), 100))
        ranked = ranked.head(limit)

        return self._serialize_results(ranked)

    def _serialize_results(self, df: pd.DataFrame) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        columns = [
            "id",
            self.title_col,
            self.original_title_col,
            self.overview_col,
            self.genres_col,
            self.keywords_col,
            self.date_col,
            self.year_col,
            self.rating_col,
            self.votes_col,
            self.popularity_col,
            self.poster_col,
            "score",
            self.status_col,
        ] + self.extra_columns

        deduped_columns: list[str] = []
        for col in columns:
            if col not in deduped_columns and col in df.columns:
                deduped_columns.append(col)

        for record in df[deduped_columns].to_dict(orient="records"):
            row: dict[str, Any] = {
                "id": record.get("id"),
                "title": record.get(self.title_col, ""),
                "original_title": record.get(self.original_title_col, ""),
                "overview": record.get(self.overview_col, ""),
                "genres": record.get(self.genres_col, ""),
                "keywords": record.get(self.keywords_col, ""),
                "release_date": record.get(self.date_col, ""),
                "release_year": self._safe_int(record.get(self.year_col)),
                "vote_average": self._safe_float(record.get(self.rating_col)),
                "vote_count": self._safe_int(record.get(self.votes_col)),
                "popularity": self._safe_float(record.get(self.popularity_col)),
                "poster_path": self._none_if_blank(record.get(self.poster_col)),
                "score": round(self._safe_float(record.get("score")) or 0.0, 4),
                "media_type": self.domain,
                "status": record.get(self.status_col, ""),
            }
            for extra in self.extra_columns:
                value = record.get(extra)
                if isinstance(value, float) and math.isnan(value):
                    value = None
                row[extra] = value
            rows.append(row)

        return rows

    @staticmethod
    def _safe_float(value: Any) -> float | None:
        try:
            if value is None or (isinstance(value, float) and math.isnan(value)):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        try:
            if value is None or (isinstance(value, float) and math.isnan(value)):
                return None
            return int(float(value))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _none_if_blank(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() in {"nan", "none", "null"}:
            return None
        return text
