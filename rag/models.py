"""Domain models for RAG extraction."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["FinancialMetrics"]


class FinancialMetrics(BaseModel):
    """Financial KPIs extracted from an annual report.

    Field aliases match the labels requested in the extraction prompt.
    ``populate_by_name`` lets responses use either the alias (``Revenue``) or
    the field name (``revenue``).
    """

    model_config = ConfigDict(populate_by_name=True)

    revenue: str | int | None = Field(None, alias="Revenue")
    net_income: str | int | None = Field(None, alias="Net Income")
    operating_income: str | int | None = Field(None, alias="Operating Income")
    cash_flow: str | int | None = Field(
        None, alias="Cash Flow from Operating Activities"
    )
    total_assets: str | int | None = Field(None, alias="Total Assets")
    total_liabilities: str | int | None = Field(
        None, alias="Total Liabilities"
    )
    risk_factors: str | list | None = Field(None, alias="Top Risk Factors")
    growth_drivers: str | list | None = Field(
        None, alias="Top Growth Drivers"
    )
