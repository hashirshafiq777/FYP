"""The dashboard summary: the caller's own numbers, from their own records.

Every query filters by `owner_id`, like the rest of the application. The
independent queries run concurrently, so the page costs one round trip of
latency rather than nine.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId

from app.api.deps import CurrentUser
from app.db.mongo import (
    get_agreements_collection,
    get_conversations_collection,
    get_documents_collection,
    get_messages_collection,
)
from app.schemas.dashboard import (
    DashboardStats,
    DashboardSummary,
    RecentAgreement,
    RecentConversation,
    RecentDocument,
    RiskBreakdown,
    RiskCategoryCount,
    Stat,
)

RECENT = 5
TOP_CATEGORIES = 5
SNIPPET_CHARS = 140
_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _snippet(text: str) -> str:
    # Answers are Markdown; the feed shows plain words.
    plain = " ".join(text.replace("**", "").replace("#", "").split())
    return plain if len(plain) <= SNIPPET_CHARS else plain[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "…"


async def _to_list(cursor: Any) -> list[dict[str, Any]]:
    return [record async for record in cursor]


async def summary(current_user: CurrentUser) -> DashboardSummary:
    owner = {"owner_id": ObjectId(current_user.id)}
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    this_week = {**owner, "created_at": {"$gte": week_ago}}

    documents = get_documents_collection()
    conversations = get_conversations_collection()
    messages = get_messages_collection()
    agreements = get_agreements_collection()
    questions = {**owner, "role": "user"}

    (
        document_count,
        documents_week,
        question_count,
        questions_week,
        agreement_count,
        agreements_week,
        risk_records,
        recent_documents,
        recent_conversations,
        recent_agreements,
    ) = await asyncio.gather(
        documents.count_documents(owner),
        documents.count_documents(this_week),
        messages.count_documents(questions),
        messages.count_documents({**questions, "created_at": {"$gte": week_ago}}),
        agreements.count_documents(owner),
        agreements.count_documents(this_week),
        # Only the flags are needed for the risk figures, never the page text.
        _to_list(documents.find({**owner, "risk.status": "done"}, {"risk.flags": 1, "created_at": 1})),
        _to_list(
            documents.find(owner, {"pages": 0, "fields": 0, "risk.flags": 0}).sort("created_at", -1).limit(RECENT)
        ),
        _to_list(conversations.find(owner).sort("updated_at", -1).limit(RECENT)),
        _to_list(agreements.find(owner, {"values": 0, "sources": 0}).sort("updated_at", -1).limit(RECENT)),
    )

    # --- risk: totals by severity, and the categories flagged most often
    breakdown: Counter[str] = Counter()
    by_category: Counter[str] = Counter()
    worst: dict[str, str] = {}
    high_this_week = 0
    for record in risk_records:
        for flag in (record.get("risk") or {}).get("flags") or []:
            severity = flag.get("severity")
            if severity not in _SEVERITY_RANK:
                continue
            breakdown[severity] += 1
            category = str(flag.get("category") or "other")
            by_category[category] += 1
            if category not in worst or _SEVERITY_RANK[severity] < _SEVERITY_RANK[worst[category]]:
                worst[category] = severity
            if severity == "high" and record.get("created_at") and record["created_at"] >= week_ago:
                high_this_week += 1

    # --- the latest answer of each recent conversation, for its snippet
    snippets: dict[Any, str] = {}
    if recent_conversations:
        latest = await asyncio.gather(
            *(
                messages.find_one(
                    {**owner, "conversation_id": conversation["_id"], "role": "assistant"},
                    {"content": 1},
                    sort=[("created_at", -1)],
                )
                for conversation in recent_conversations
            )
        )
        snippets = {
            conversation["_id"]: _snippet(message["content"]) if message else ""
            for conversation, message in zip(recent_conversations, latest)
        }

    return DashboardSummary(
        stats=DashboardStats(
            documents=Stat(value=document_count, this_week=documents_week),
            questions=Stat(value=question_count, this_week=questions_week),
            agreements=Stat(value=agreement_count, this_week=agreements_week),
            high_risk_clauses=Stat(value=breakdown["high"], this_week=high_this_week),
        ),
        risk=RiskBreakdown(high=breakdown["high"], medium=breakdown["medium"], low=breakdown["low"]),
        categories=[
            RiskCategoryCount(category=category, count=count, level=worst[category])  # type: ignore[arg-type]
            for category, count in by_category.most_common(TOP_CATEGORIES)
        ],
        documents=[
            RecentDocument(
                id=str(record["_id"]),
                title=record.get("title") or "",
                language=record.get("language", "en"),
                doc_type=record.get("doc_type", "other"),
                status=record.get("status", "queued"),
                risk_level=(record.get("risk") or {}).get("level", "none"),
                created_at=record["created_at"],
            )
            for record in recent_documents
        ],
        conversations=[
            RecentConversation(
                id=str(record["_id"]),
                title=record.get("title") or "",
                snippet=snippets.get(record["_id"], ""),
                language=record.get("language", "en"),
                updated_at=record.get("updated_at", record["created_at"]),
            )
            for record in recent_conversations
        ],
        agreements=[
            RecentAgreement(
                id=str(record["_id"]),
                template_id=record.get("template_id", ""),
                title=record.get("title") or "",
                status=record.get("status", "draft"),
                updated_at=record.get("updated_at", record["created_at"]),
            )
            for record in recent_agreements
        ],
    )
