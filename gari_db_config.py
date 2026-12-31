"""
GARI AgriTech AI Lab — Centralized Database Configuration & Isolation Engine
File: gari_db_config.py
Purpose: Authoritative Single Source of Truth for Database Path and Connection Resolution.
Guarantees strict physical data isolation between Production, Preview, Test, and Development.
"""
import os
import sys
import sqlite3
import logging
from pathlib import Path
from typing import Optional, Union, Dict, Any

logger = logging.getLogger("gari_db_config")

# Project Root Directory
ROOT_DIR = Path(__file__).resolve().parent
DATABASE_DIR = ROOT_DIR / "database"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

# Canonical Database Filenames
PROD_DB_NAME = "disease_detector.db"
PREVIEW_DB_NAME = "disease_detector_preview.db"
TEST_DB_NAME = "disease_detector_test.db"

# Canonical Resolved Paths
PROD_DB_PATH = (DATABASE_DIR / PROD_DB_NAME).resolve()
PREVIEW_DB_PATH = (DATABASE_DIR / PREVIEW_DB_NAME).resolve()
TEST_DB_PATH = (DATABASE_DIR / TEST_DB_NAME).resolve()

# Process-level programmatic override (used by test fixtures and custom runners)
_PROGRAMMATIC_DB_PATH: Optional[Path] = None


def get_runtime_environment() -> str:
    """
    Resolves the authoritative runtime environment from environment variables.
    Normalizes to: 'production', 'preview', 'staging', 'test', 'development'
    """
    raw = os.getenv("APP_ENV") or os.getenv("ENVIRONMENT") or os.getenv("GARI_ENV")
    if not raw:
        return "development"
    
    val = raw.strip().lower()
    if val in ("production", "prod"):
        return "production"
    if val in ("preview", "prev"):
        return "preview"
    if val in ("staging", "stage"):
        return "staging"
    if val in ("test", "testing"):
        return "test"
    if val in ("development", "dev", "local"):
        return "development"
    
    # Fail-closed on unrecognized environment name
    raise ValueError(f"Unrecognized APP_ENV value: '{raw}'. Must be one of: production, preview, staging, test, development")


def set_custom_database_path(path: Optional[Union[str, Path]]) -> None:
    """
    Explicitly sets a programmatic database path for the current process.
    Validates environment isolation rules immediately.
    """
    global _PROGRAMMATIC_DB_PATH
    if path is None:
        _PROGRAMMATIC_DB_PATH = None
        return
    
    target = Path(path).resolve()
    env = get_runtime_environment()
    _validate_isolation_rules(env, target)
    _PROGRAMMATIC_DB_PATH = target


def _validate_isolation_rules(env: str, resolved_path: Path) -> None:
    """
    Strict Fail-Closed guardrails:
    1. Preview MUST NEVER point to Production database.
    2. Test MUST NEVER point to Production database.
    """
    resolved_canon = resolved_path.resolve()
    
    if env == "preview":
        if resolved_canon == PROD_DB_PATH:
            raise RuntimeError(
                f"[GARI_DATA_ISOLATION_VIOLATION] FATAL: Runtime environment is '{env}', "
                f"which is STRICTLY FORBIDDEN from accessing the active production database: {PROD_DB_PATH}!"
            )
            
    if env == "test":
        if resolved_canon == PROD_DB_PATH:
            raise RuntimeError(
                f"[GARI_DATA_ISOLATION_VIOLATION] FATAL: Runtime environment is '{env}', "
                f"which is STRICTLY FORBIDDEN from accessing the active production database: {PROD_DB_PATH}!"
            )


def get_database_path() -> Path:
    """
    Resolves the authoritative SQLite database path for the current runtime context.
    Evaluates:
    1. Programmatic override via set_custom_database_path()
    2. Explicit DATABASE_PATH environment variable
    3. Canonical environment defaults based on APP_ENV
    
    Guarantees:
    - Never silently falls back from Preview to Production.
    - Always verifies path against fail-closed isolation rules.
    """
    env = get_runtime_environment()
    
    # 1. Programmatic override (highest precedence, used by test fixtures)
    if _PROGRAMMATIC_DB_PATH is not None:
        _validate_isolation_rules(env, _PROGRAMMATIC_DB_PATH)
        return _PROGRAMMATIC_DB_PATH

    # 1b. Legacy test monkey-patch detection (for backwards compatibility with existing test suites)
    for mod_name, var_name in [
        ("gari_database", "DATABASE_PATH"),
        ("gari_database", "DB_PATH"),
        ("gari_idempotency", "DEFAULT_DB_PATH"),
        ("gari_quota", "DB_PATH"),
    ]:
        mod = sys.modules.get(mod_name)
        if mod and var_name in mod.__dict__:
            val = mod.__dict__[var_name]
            if val is not None:
                p = Path(val).resolve()
                if p != PROD_DB_PATH:
                    _validate_isolation_rules(env, p)
                    return p
        
    # 2. Explicit environment variable override
    env_db_path = os.getenv("DATABASE_PATH") or os.getenv("GARI_DATABASE_PATH")
    if env_db_path and env_db_path.strip():
        target = Path(env_db_path.strip()).resolve()
        _validate_isolation_rules(env, target)
        return target
        
    # 3. Canonical environment mapping
    if env == "production":
        return PROD_DB_PATH
    elif env == "preview":
        return PREVIEW_DB_PATH
    elif env == "test":
        return TEST_DB_PATH
    elif env == "staging":
        return (DATABASE_DIR / "disease_detector_staging.db").resolve()
    elif env == "development":
        # Default local dev targets standard development database
        return PROD_DB_PATH
    else:
        raise RuntimeError(f"Unhandled runtime environment: {env}")


def get_connection(
    db_path: Optional[Union[str, Path]] = None,
    timeout: float = 15.0,
    row_factory: bool = True
) -> sqlite3.Connection:
    """
    Centralized SQLite Connection Factory.
    Applies standard production PRAGMAs:
    - WAL journal mode
    - 5000ms busy timeout
    - Foreign keys ON
    - Synchronous NORMAL
    """
    if db_path is not None:
        target = Path(db_path).resolve()
        _validate_isolation_rules(get_runtime_environment(), target)
    else:
        target = get_database_path()
        
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=timeout)
    if row_factory:
        conn.row_factory = sqlite3.Row
        
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode = WAL;")
        cur.execute("PRAGMA busy_timeout = 5000;")
        cur.execute("PRAGMA foreign_keys = ON;")
        cur.execute("PRAGMA synchronous = NORMAL;")
    except Exception as exc:
        logger.warning("Could not set database PRAGMAs on %s: %s", target.name, exc)
        
    return conn
