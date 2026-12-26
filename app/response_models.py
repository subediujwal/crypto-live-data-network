"""Explicit public API response contracts for stable OpenAPI schemas."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HealthMarketData(BaseModel):
    status: str
    message: str
    live_verified: bool


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: str
    market_data: HealthMarketData


class DataQualitySource(BaseModel):
    exchange: str | None = None
    provider: str | None = None
    status: str
    live_verified: bool
    available_data: list[str]
    limitations: list[str]


class DataQualityResponse(BaseModel):
    status: str
    live_verified: bool
    sources_configured: int
    sources: list[DataQualitySource]
    message: str
    checked_at: str


class MarketSignalResponse(BaseModel):
    schema_version: str
    report_type: str
    symbol: str
    exchange: str
    product_type: str
    generated_at: str
    research_status: str
    signal: str
    signal_direction: str | None = None
    signal_eligible: bool
    current_market: dict[str, Any]
    timeframes: list[dict[str, Any]]
    evidence: dict[str, Any]
    scenarios: dict[str, Any]
    data_quality: dict[str, Any]
    is_trading_signal: bool
    execution_enabled: bool
    limitations: list[str]

    model_config = ConfigDict(extra="forbid")


class CoinResearchResponse(BaseModel):
    schema_version: str
    asset_id: str
    source: str
    source_url: str | None = None
    requested_at: str | None = None
    received_at: str | None = None
    data_status: str
    live_verified: bool
    available_sections: list[str]
    unavailable_sections: list[str]
    sections: dict[str, dict[str, Any]]
    limitations: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid")


class CoinComparisonResponse(BaseModel):
    """Explicit typed comparison contract with optional unavailable evidence fields."""
    status: str
    interval: str
    score_horizon: str | None = None
    exchange: str | None = None
    source: str | None = None
    source_url: str | None = None
    sources: dict[str, Any] | None = None
    source_timestamps: dict[str, Any] | None = None
    received_at: dict[str, Any] | None = None
    freshness: dict[str, Any] | None = None
    observations: list[dict[str, Any]] = Field(default_factory=list)
    matched_observation_count: int
    synchronized_observation_count: int
    discarded_noncontiguous_observation_count: int = 0
    data_quality: dict[str, Any] = Field(default_factory=dict)
    relative_returns: dict[str, Any] = Field(default_factory=dict)
    correlation: dict[str, Any] = Field(default_factory=dict)
    correlation_by_horizon: dict[str, Any] = Field(default_factory=dict)
    relative_strength: dict[str, Any] = Field(default_factory=dict)
    market_trend: str | None = None
    market_behaviour: str | None = None
    coin_trend: str | None = None
    bitcoin_trend: str | None = None
    correlation_interpretation: str | None = None
    rsi: dict[str, Any] | None = None
    volatility: dict[str, Any] | None = None
    limitations: list[str] = Field(default_factory=list)
    methodology: str | None = None
    server_time_timestamp: str | None = None
    coin: dict[str, Any] | None = None
    identity_mapping_verified: bool | None = None
    requested_identifier: str | None = None
    bitcoin: dict[str, Any] | None = None
    requested_timeframe: str | None = None
    candle_interval: str | None = None
    timeframe_note: str | None = None
    cache_status: str | None = None
    cache_age_seconds: float | None = None

    model_config = ConfigDict(extra="forbid")
