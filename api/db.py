"""Database engine, session management, and SQLAlchemy ORM models."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_DB_PATH = BASE_DIR / "data" / "offtheball.db"
DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

UUID_TYPE = Uuid(as_uuid=False) if DATABASE_URL.startswith("postgresql") else String(36)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Team(Base):
    __tablename__ = "teams"

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    name = Column(String(120), nullable=False, unique=True, index=True)
    short_name = Column(String(16), nullable=True)
    founded_year = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    players = relationship("Player", back_populates="current_team")


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        CheckConstraint("position IN ('GK','DEF','MID','FWD')", name="ck_players_position"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    full_name = Column(String(160), nullable=False, index=True)
    position = Column(String(8), nullable=False)
    current_team_id = Column(UUID_TYPE, ForeignKey("teams.id"), nullable=True, index=True)
    date_of_birth = Column(Date, nullable=True)
    nationality = Column(String(80), nullable=True)
    source_ref = Column(String(160), nullable=True, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    current_team = relationship("Team", back_populates="players")
    season_stats = relationship("PlayerSeasonStat", back_populates="player", cascade="all, delete-orphan")
    transfers = relationship("Transfer", back_populates="player", cascade="all, delete-orphan")


class PlayerSeasonStat(Base):
    __tablename__ = "player_season_stats"
    __table_args__ = (
        UniqueConstraint("player_id", "season", name="uq_pss_player_season"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    player_id = Column(UUID_TYPE, ForeignKey("players.id"), nullable=False, index=True)
    season = Column(String(16), nullable=False, index=True)
    team_id = Column(UUID_TYPE, ForeignKey("teams.id"), nullable=True)
    minutes_played = Column(Integer, nullable=False, default=0)
    goals = Column(Integer, nullable=False, default=0)
    assists = Column(Integer, nullable=False, default=0)
    xg = Column(Float, nullable=True)
    xa = Column(Float, nullable=True)
    shots = Column(Integer, nullable=True)
    passes_completed = Column(Integer, nullable=True)
    pass_accuracy_pct = Column(Float, nullable=True)
    dribbles_completed = Column(Integer, nullable=True)
    tackles = Column(Integer, nullable=True)
    interceptions = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    player = relationship("Player", back_populates="season_stats")
    team = relationship("Team")


class Transfer(Base):
    __tablename__ = "transfers"
    __table_args__ = (
        UniqueConstraint("player_id", "season", name="uq_transfers_player_season"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    player_id = Column(UUID_TYPE, ForeignKey("players.id"), nullable=False, index=True)
    season = Column(String(16), nullable=False)
    market_value_eur = Column(Float, nullable=False)
    valuation_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    player = relationship("Player", back_populates="transfers")


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        CheckConstraint("home_team_id <> away_team_id", name="ck_matches_distinct_teams"),
        CheckConstraint("result IS NULL OR result IN ('H','D','A')", name="ck_matches_result"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    season = Column(String(16), nullable=False, index=True)
    match_date = Column(Date, nullable=False, index=True)
    home_team_id = Column(UUID_TYPE, ForeignKey("teams.id"), nullable=False, index=True)
    away_team_id = Column(UUID_TYPE, ForeignKey("teams.id"), nullable=False, index=True)
    home_goals = Column(Integer, nullable=True)
    away_goals = Column(Integer, nullable=True)
    home_shots = Column(Integer, nullable=True)
    away_shots = Column(Integer, nullable=True)
    home_possession_pct = Column(Float, nullable=True)
    away_possession_pct = Column(Float, nullable=True)
    result = Column(String(2), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    home_team = relationship("Team", foreign_keys=[home_team_id])
    away_team = relationship("Team", foreign_keys=[away_team_id])


class ModelRun(Base):
    __tablename__ = "model_runs"
    __table_args__ = (
        CheckConstraint(
            "model_type IN ('value_regressor','match_classifier','scouting_cluster')",
            name="ck_model_runs_type",
        ),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    model_type = Column(String(32), nullable=False, index=True)
    algorithm = Column(String(64), nullable=False)
    trained_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    metrics = Column(JSON, nullable=False)
    artifact_path = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PlayerCluster(Base):
    __tablename__ = "player_clusters"
    __table_args__ = (
        UniqueConstraint("player_id", "model_run_id", name="uq_player_cluster_run"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    player_id = Column(UUID_TYPE, ForeignKey("players.id"), nullable=False, index=True)
    model_run_id = Column(UUID_TYPE, ForeignKey("model_runs.id"), nullable=False, index=True)
    cluster_id = Column(Integer, nullable=False, index=True)
    cluster_label = Column(String(80), nullable=True)
    pca_x = Column(Float, nullable=True)
    pca_y = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PlayerSimilarity(Base):
    __tablename__ = "player_similarity"
    __table_args__ = (
        CheckConstraint("player_id <> similar_player_id", name="ck_similarity_distinct"),
        UniqueConstraint("player_id", "similar_player_id", "model_run_id", name="uq_similarity_pair_run"),
    )

    id = Column(UUID_TYPE, primary_key=True, default=_uuid)
    player_id = Column(UUID_TYPE, ForeignKey("players.id"), nullable=False, index=True)
    similar_player_id = Column(UUID_TYPE, ForeignKey("players.id"), nullable=False)
    similarity_score = Column(Float, nullable=False)
    model_run_id = Column(UUID_TYPE, ForeignKey("model_runs.id"), nullable=False)
    rank = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
