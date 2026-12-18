"""Response shape of the dashboard summary: one request, everything the page shows."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Stat(BaseModel):
    value: int
    # How many of them were added in the last 7 days.
    this_week: int


class DashboardStats(BaseModel):
    documents: Stat
    questions: Stat
    agreements: Stat
    high_risk_clauses: Stat


class RiskBreakdown(BaseModel):
    high: int = 0
    medium: int = 0
    low: int = 0


class RiskCategoryCount(BaseModel):
    category: str
    count: int
    # The worst severity seen in this category.
    level: Literal["high", "medium", "low"]


class RecentDocument(BaseModel):
    id: str
    title: str
    language: str
    doc_type: str
    status: str
    risk_level: Literal["none", "low", "medium", "high"]
    created_at: datetime


class RecentConversation(BaseModel):
    id: str
    title: str
    # Start of the latest answer in the thread.
    snippet: str
    language: str
    updated_at: datetime


class RecentAgreement(BaseModel):
    id: str
    template_id: str
    title: str
    status: Literal["draft", "final"]
    updated_at: datetime


class DashboardSummary(BaseModel):
    stats: DashboardStats
    risk: RiskBreakdown
    categories: list[RiskCategoryCount]
    documents: list[RecentDocument]
    conversations: list[RecentConversation]
    agreements: list[RecentAgreement]
