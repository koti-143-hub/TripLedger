"""MySQL database connection management using mysql-connector-python."""

from contextlib import contextmanager
import os
from typing import Any, Optional
import mysql.connector
from mysql.connector import Error as MySQLError, pooling
from flask import current_app


_pool: Optional[pooling.MySQLConnectionPool] = None
_db_config: dict[str, Any] = {}


def _build_db_kwargs(source_cfg) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "host": source_cfg["MYSQL_HOST"],
        "port": source_cfg["MYSQL_PORT"],
        "user": source_cfg["MYSQL_USER"],
        "password": source_cfg["MYSQL_PASSWORD"],
        "database": source_cfg["MYSQL_DATABASE"],
        "charset": "utf8mb4",
        "use_unicode": True,
        "use_pure": True,
    }
    ssl_ca = source_cfg.get("MYSQL_SSL_CA", "")
    if ssl_ca:
        kwargs["ssl_ca"] = ssl_ca
        kwargs["ssl_verify_cert"] = True
    return kwargs


def init_pool(app) -> None:
    """Register MySQL connection settings from Flask app config (lazy pool creation)."""
    global _pool, _db_config
    _pool = None
    _db_config = _build_db_kwargs(app.config)


def _ensure_pool() -> Optional[pooling.MySQLConnectionPool]:
    global _pool
    if _pool is not None:
        return _pool
    cfg = _db_config or _build_db_kwargs(current_app.config)
    pool_size = 2 if os.environ.get("VERCEL") else 5
    _pool = pooling.MySQLConnectionPool(
        pool_name="budgettrip_pool",
        pool_size=pool_size,
        pool_reset_session=True,
        **cfg,
    )
    return _pool


def get_connection():
    """Obtain a MySQL connection from the pool and verify it is alive."""
    pool = _ensure_pool()
    if pool is not None:
        conn = pool.get_connection()
        conn.ping(reconnect=True, attempts=1, delay=0)
        return conn
    return mysql.connector.connect(**_build_db_kwargs(current_app.config))


@contextmanager
def get_cursor(dictionary: bool = True, commit: bool = False):
    """Context manager yielding a MySQL cursor and handling cleanup safely."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def fetch_all(query: str, params: tuple = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries."""
    with get_cursor(dictionary=True) as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()


def fetch_one(query: str, params: tuple = ()) -> Optional[dict[str, Any]]:
    """Execute a SELECT query and return a single row or None."""
    with get_cursor(dictionary=True) as cursor:
        cursor.execute(query, params)
        return cursor.fetchone()


def execute_write(query: str, params: tuple = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE query and return lastrowid (or rowcount)."""
    with get_cursor(dictionary=False, commit=True) as cursor:
        cursor.execute(query, params)
        return cursor.lastrowid if cursor.lastrowid else cursor.rowcount


def check_db_health() -> tuple[bool, Optional[str]]:
    """Verify database connectivity without exposing credentials."""
    try:
        row = fetch_one("SELECT 1 AS ok")
        return bool(row and row.get("ok") == 1), None
    except MySQLError as exc:
        return False, str(exc)
