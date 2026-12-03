"""Dashboard endpoint for the latest financial metrics."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from database.metrics import get_metrics as load_metrics

logger = logging.getLogger(__name__)

router = APIRouter()


class MetricRecord(BaseModel):
    """One latest financial-metrics row per company/year."""

    id: int
    company: str | None = None
    year: str | None = None
    revenue: str | None = None
    net_income: str | None = None
    operating_income: str | None = None
    cash_flow: str | None = None
    total_assets: str | None = None
    total_liabilities: str | None = None
    risk_factors: str | None = None
    growth_drivers: str | None = None
    created_at: datetime | None = None


def load_metric_rows() -> list[dict[str, Any]]:
    """Fetch metric rows via the ground-truth reader.

    Kept as a FastAPI dependency so tests can override it without a database.
    """
    try:
        return load_metrics()
    except Exception as exc:
        logger.exception("Failed to load financial metrics")
        raise HTTPException(
            status_code=500,
            detail="Failed to load financial metrics",
        ) from exc


@router.get("/metrics", response_model=list[MetricRecord])
def read_metrics(
    rows: list[dict[str, Any]] = Depends(load_metric_rows),
) -> list[MetricRecord]:
    """Return the latest metrics row for each company/year."""
    return [MetricRecord.model_validate(row) for row in rows]
