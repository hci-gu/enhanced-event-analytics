"""Rank completed analyses by title keywords and source-text similarity."""

import logging
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from auth import UserSession, require_user
from embeddings import embed_query
from history import HistoryItem, read_records


router = APIRouter(prefix="/analyses", tags=["Search"])
logger = logging.getLogger("uvicorn.error.search")
DEFAULT_RESULT_LIMIT = 5
MAX_RESULT_LIMIT = 25
TITLE_PAGE_SIZE = 200
MIN_COSINE_SIMILARITY = 0.65
STOP_WORDS = frozenset("att av de den det ett en för hur i med när och om på som till vad var vid är".split())


class SearchQuery(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=256)
    limit: int = Field(default=DEFAULT_RESULT_LIMIT, ge=1, le=MAX_RESULT_LIMIT, strict=True)


class SearchResults(BaseModel):
    items: list[HistoryItem]


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())


def title_score(query_words: list[str], query_terms: set[str], title: str) -> float:
    title_words = words(title)
    if title_words == query_words:
        return 1.0
    phrase = f" {' '.join(query_words)} "
    if phrase in f" {' '.join(title_words)} ":
        return 0.95
    if not query_terms:
        return 0.0
    coverage = len(query_terms.intersection(title_words)) / len(query_terms)
    return 0.85 * coverage if coverage >= 0.5 else 0.0


def completed_analyses(request: Request, user: UserSession) -> list[HistoryItem]:
    analyses = []
    after = ""
    condition = f'created_by = "{user.id}" && status = "Complete"'
    while True:
        records = read_records(request, user, {
            "filter": condition + after, "sort": "id", "perPage": TITLE_PAGE_SIZE, "skipTotal": "true",
            "fields": "id,analysis_id,title,status,created,finished_at",
        })
        try:
            page = [HistoryItem.model_validate(record) for record in records]
        except ValidationError:
            raise HTTPException(503, "En sparad analys är ogiltig.") from None
        analyses.extend(page)
        if len(page) < TITLE_PAGE_SIZE:
            return analyses
        after = f' && id > "{page[-1].id}"'


@router.post("/search", response_model=SearchResults)
def search_analyses(payload: SearchQuery, request: Request, response: Response,
                    user: UserSession = Depends(require_user)):
    response.headers["Cache-Control"] = "no-store"
    query_words = words(payload.query)
    if not query_words:
        return SearchResults(items=[])
    analyses = completed_analyses(request, user)
    if not analyses:
        return SearchResults(items=[])

    state = request.app.state
    try:
        vector = state.embedding_executor.submit(embed_query, payload.query, state.embedding_runtime).result()
        hits = state.vector_storage.search_owned(
            vector, user.id, None, max_distance=1.0 - MIN_COSINE_SIMILARITY,
        )
    except Exception as exc:
        logger.warning("Semantic search failed (error_type=%s)", type(exc).__name__)
        raise HTTPException(503, "Sökningen är inte tillgänglig. Försök igen.") from None

    similarities = {hit["analysis_id"]: 1.0 - hit["distance"] for hit in hits}
    query_terms = set(query_words) - STOP_WORDS
    ranked = []
    for analysis in analyses:
        lexical = title_score(query_words, query_terms, analysis.title)
        semantic = similarities.get(str(analysis.analysis_id), 0.0)
        score = max(lexical, semantic) + 0.15 * min(lexical, semantic)
        if score > 0:
            ranked.append((score, analysis))
    ranked.sort(key=lambda hit: (hit[0], hit[1].created, hit[1].id), reverse=True)
    return SearchResults(items=[analysis for _, analysis in ranked[:payload.limit]])
