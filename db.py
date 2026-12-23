"""MySQL database connection management using mysql-connector-python."""

from contextlib import contextmanager
import os
import threading
import time
from typing import Any, Optional
import mysql.connector
from mysql.connector import Error as MySQLError, pooling
from flask import current_app, g, has_app_context, has_request_context


_pool_lock = threading.Lock()
_pool: Optional[pooling.MySQLConnectionPool] = None
_db_config: dict[str, Any] = {}
_conn_last_used: dict[int, float] = {}
_PING_IDLE_SECONDS = 20.0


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
        "connect_timeout": 4,
    }
    ssl_ca = source_cfg.get("MYSQL_SSL_CA", "")
    if ssl_ca:
        kwargs["ssl_ca"] = ssl_ca
        kwargs["ssl_verify_cert"] = True
    return kwargs


def init_pool(app) -> None:
    """Register MySQL connection settings from Flask app config (lazy pool creation)."""
    global _pool, _db_config
    with _pool_lock:
        _pool = None
        _conn_last_used.clear()
        _db_config = _build_db_kwargs(app.config)


def _reset_pool() -> None:
    global _pool
    with _pool_lock:
        _pool = None
        _conn_last_used.clear()


def _get_effective_config() -> dict[str, Any]:
    return _db_config or _build_db_kwargs(current_app.config)


def _ensure_pool() -> Optional[pooling.MySQLConnectionPool]:
    global _pool
    if _pool is not None:
        return _pool
    with _pool_lock:
        if _pool is not None:
            return _pool
        cfg = _get_effective_config()
        pool_size = 2 if os.environ.get("VERCEL") else 5
        _pool = pooling.MySQLConnectionPool(
            pool_name="budgettrip_pool",
            pool_size=pool_size,
            pool_reset_session=False,
            **cfg,
        )
        return _pool


def _acquire_connection():
    cfg = _get_effective_config()
    try:
        pool = _ensure_pool()
        if pool is not None:
            conn = pool.get_connection()
            now = time.monotonic()
            last = _conn_last_used.get(id(conn), 0.0)
            if last == 0.0 or (now - last) > _PING_IDLE_SECONDS:
                conn.ping(reconnect=True, attempts=1, delay=0)
            _conn_last_used[id(conn)] = now
            return conn
    except MySQLError:
        # Reset potentially poisoned/exhausted pool and open a direct fallback connection
        _reset_pool()
    return mysql.connector.connect(**cfg)


def get_connection():
    """Obtain a MySQL connection (request-scoped when inside a Flask request)."""
    if has_app_context() and has_request_context():
        conn = getattr(g, "_db_conn", None)
        if conn is not None:
            _conn_last_used[id(conn)] = time.monotonic()
            return conn
        conn = _acquire_connection()
        g._db_conn = conn
        return conn
    return _acquire_connection()


def release_request_connection(exception=None) -> None:
    """Return the request-scoped MySQL connection cleanly at teardown."""
    if not has_request_context():
        return
    conn = getattr(g, "_db_conn", None)
    if conn is not None:
        g._db_conn = None
        _conn_last_used[id(conn)] = time.monotonic()
        try:
            conn.close()
        except Exception:
            pass


@contextmanager
def get_cursor(dictionary: bool = True, commit: bool = False):
    """Context manager yielding a MySQL cursor, reusing request connection safely."""
    in_request = has_app_context() and has_request_context()
    conn = get_connection()
    cursor = None
    try:
        cursor = conn.cursor(dictionary=dictionary)
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        if commit:
            try:
                conn.rollback()
            except Exception:
                pass
        if in_request:
            try:
                conn.close()
            except Exception:
                pass
            g._db_conn = None
        raise
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass
        if not in_request:
            _conn_last_used[id(conn)] = time.monotonic()
            try:
                conn.close()
            except Exception:
                pass


def fetch_all(query: str, params: tuple = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries (with stale-conn retry)."""
    try:
        with get_cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    except MySQLError:
        if has_request_context() and getattr(g, "_db_conn", None) is not None:
            try:
                g._db_conn.close()
            except Exception:
                pass
            g._db_conn = None
        _reset_pool()
        with get_cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()


def fetch_one(query: str, params: tuple = ()) -> Optional[dict[str, Any]]:
    """Execute a SELECT query and return a single row or None (with stale-conn retry)."""
    try:
        with get_cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()
    except MySQLError:
        if has_request_context() and getattr(g, "_db_conn", None) is not None:
            try:
                g._db_conn.close()
            except Exception:
                pass
            g._db_conn = None
        _reset_pool()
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
