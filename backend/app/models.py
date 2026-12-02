from datetime import datetime, timezone
from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="viewer")  # viewer | official | admin
    password_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class SubBasin(Base):
    __tablename__ = "subbasins"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    name_hi: Mapped[str | None] = mapped_column(String(255))
    props: Mapped[dict] = mapped_column(JSON)       # full feature properties (API contract)
    geometry: Mapped[dict] = mapped_column(JSON)    # GeoJSON geometry (EPSG:4326)


class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[int] = mapped_column(primary_key=True)
    subbasin_id: Mapped[int] = mapped_column(ForeignKey("subbasins.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(30), default="other")
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(Text)


class FeatureSnapshot(Base):
    """Inputs used for one issue time and sub-basin (kept for audit and charts)."""
    __tablename__ = "feature_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    subbasin_id: Mapped[int] = mapped_column(ForeignKey("subbasins.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (Index("ix_feat_sb_time", "subbasin_id", "issued_at"),)


class Forecast(Base):
    __tablename__ = "forecasts"
    id: Mapped[int] = mapped_column(primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    subbasin_id: Mapped[int] = mapped_column(ForeignKey("subbasins.id"), index=True)
    horizon: Mapped[int] = mapped_column(Integer)
    valid_date: Mapped[str] = mapped_column(String(10))
    probability: Mapped[float] = mapped_column(Float)
    ci_low: Mapped[float | None] = mapped_column(Float)
    ci_high: Mapped[float | None] = mapped_column(Float)
    level: Mapped[int] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(20))
    completeness: Mapped[float] = mapped_column(Float, default=1.0)
    drivers: Mapped[dict] = mapped_column(JSON)
    model_version: Mapped[str] = mapped_column(String(64), default="")
    __table_args__ = (Index("ix_fc_sb_h_time", "subbasin_id", "horizon", "issued_at"),)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(20))
    completeness: Mapped[float] = mapped_column(Float, default=0.0)
    duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    sources: Mapped[dict] = mapped_column(JSON, default=dict)   # {key: {status, detail}}
    message: Mapped[str | None] = mapped_column(Text)


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    subbasin_id: Mapped[int] = mapped_column(ForeignKey("subbasins.id"), index=True)
    level: Mapped[int] = mapped_column(Integer)
    probability: Mapped[float] = mapped_column(Float)
    ci_low: Mapped[float | None] = mapped_column(Float)
    ci_high: Mapped[float | None] = mapped_column(Float)
    horizon: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    message_en: Mapped[str] = mapped_column(Text)
    message_hi: Mapped[str] = mapped_column(Text)
    channels: Mapped[list] = mapped_column(JSON, default=list)
    model_version: Mapped[str] = mapped_column(String(64), default="")
    mode: Mapped[str] = mapped_column(String(20), default="rule")
    completeness: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_by: Mapped[str | None] = mapped_column(String(255))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reject_reason: Mapped[str | None] = mapped_column(Text)
    dispatch_results: Mapped[list] = mapped_column(JSON, default=list)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class FloodEvent(Base):
    """Observed flood event reports (FR-19 / UC-06)."""
    __tablename__ = "flood_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    subbasin_id: Mapped[int] = mapped_column(ForeignKey("subbasins.id"), index=True)
    reported_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    event_date: Mapped[str] = mapped_column(String(10))
    severity: Mapped[str] = mapped_column(String(20), default="warning")
    source: Mapped[str] = mapped_column(String(100), default="field_report")
    note: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ThresholdConfig(Base):
    """Configurable alert thresholds per sub-basin or global default (FR-22 / UC-07)."""
    __tablename__ = "threshold_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    subbasin_id: Mapped[int | None] = mapped_column(ForeignKey("subbasins.id"), unique=True)
    watch: Mapped[float] = mapped_column(Float)
    warning: Mapped[float] = mapped_column(Float)
    updated_by: Mapped[str] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
