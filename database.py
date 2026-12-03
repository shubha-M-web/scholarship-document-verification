
"""
Database manager supporting MySQL with automatic seamless SQLite fallback.

Features:
- MySQL connection with SQLite fallback.
- Parameterized SQL execution.
- Row-as-dictionary mappings.
- Automatic transaction commit and rollback.
- Safe schema initialization.
- Existing database records are preserved during application startup.
- Destructive DROP TABLE statements are never executed during initialization.
"""

import os
import re
import sqlite3
import logging
from contextlib import contextmanager

from config import Config, BASE_DIR

logger = logging.getLogger(__name__)

# Track active backend: 'mysql' or 'sqlite'
ACTIVE_BACKEND = "sqlite"


# ---------------------------------------------------------
# MYSQL CONNECTION
# ---------------------------------------------------------

def get_mysql_connection(create_db_if_missing=True):
    import mysql.connector

    try:
        conn = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB,
            charset="utf8mb4",
            autocommit=False
        )

        return conn

    except mysql.connector.Error as err:

        if err.errno == 1049 and create_db_if_missing:

            root_conn = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                port=Config.MYSQL_PORT,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                charset="utf8mb4"
            )

            cursor = root_conn.cursor()

            try:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{Config.MYSQL_DB}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                )

                root_conn.commit()

            finally:
                cursor.close()
                root_conn.close()

            return mysql.connector.connect(
                host=Config.MYSQL_HOST,
                port=Config.MYSQL_PORT,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                database=Config.MYSQL_DB,
                charset="utf8mb4",
                autocommit=False
            )

        raise


# ---------------------------------------------------------
# SQLITE CONNECTION
# ---------------------------------------------------------

def get_sqlite_connection():

    Config.init_directories()

    conn = sqlite3.connect(
        Config.SQLITE_DB_PATH,
        timeout=30.0
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON;")

    return conn


# ---------------------------------------------------------
# DETERMINE DATABASE BACKEND
# ---------------------------------------------------------

def determine_backend():

    global ACTIVE_BACKEND

    if Config.DB_TYPE == "mysql":

        try:
            conn = get_mysql_connection()
            conn.close()

            ACTIVE_BACKEND = "mysql"

            logger.info("Connected successfully to MySQL database.")

            return "mysql"

        except Exception as e:

            logger.warning(
                "MySQL connection failed (%s). Falling back to SQLite.",
                e
            )

            ACTIVE_BACKEND = "sqlite"

            return "sqlite"

    ACTIVE_BACKEND = "sqlite"

    return "sqlite"


# ---------------------------------------------------------
# DATABASE TRANSACTION MANAGER
# ---------------------------------------------------------

@contextmanager
def get_db():
    """
    Yield connection, cursor and active backend.

    Successful operations are committed.
    Failed operations are rolled back.
    """

    conn = None
    cursor = None

    if ACTIVE_BACKEND == "mysql":

        try:
            conn = get_mysql_connection()

            cursor = conn.cursor(dictionary=True)

            yield conn, cursor, "mysql"

            conn.commit()

        except Exception:

            if conn:
                conn.rollback()

            raise

        finally:

            if conn:

                try:
                    if cursor:
                        cursor.close()

                    conn.close()

                except Exception:
                    logger.exception("Error closing MySQL connection.")

    else:

        try:
            conn = get_sqlite_connection()

            cursor = conn.cursor()

            yield conn, cursor, "sqlite"

            conn.commit()

        except Exception:

            if conn:
                conn.rollback()

            raise

        finally:

            if conn:

                try:
                    if cursor:
                        cursor.close()

                    conn.close()

                except Exception:
                    logger.exception("Error closing SQLite connection.")


# ---------------------------------------------------------
# SQL PLACEHOLDER NORMALIZATION
# ---------------------------------------------------------

def _normalize_query(query: str, target_backend: str) -> str:
    """
    Translate placeholders between MySQL and SQLite.

    MySQL: %s
    SQLite: ?
    """

    if target_backend == "sqlite":

        return re.sub(r'(?<!%)(%s)', '?', query)

    return query.replace('?', '%s')


# ---------------------------------------------------------
# QUERY DATABASE
# ---------------------------------------------------------

def query_db(query: str, args=(), one=False, commit=False):
    """
    Execute a parameterized query.

    Returns:
    - One dictionary when one=True.
    - A list of dictionaries otherwise.
    - Last inserted ID when commit=True.
    """

    with get_db() as (conn, cursor, backend):

        norm_query = _normalize_query(query, backend)

        cursor.execute(norm_query, args)

        if commit:
            return cursor.lastrowid

        rows = cursor.fetchall()

        if not rows:
            return None if one else []

        if backend == "sqlite":

            result = [dict(row) for row in rows]

        else:

            result = rows

        return result[0] if one else result


# ---------------------------------------------------------
# EXECUTE INSERT / UPDATE / DELETE
# ---------------------------------------------------------

def execute_db(query: str, args=()):
    """
    Execute INSERT, UPDATE or DELETE.

    Returns the last inserted ID.

    The transaction is committed automatically when
    the get_db() context exits successfully.
    """

    with get_db() as (conn, cursor, backend):

        norm_query = _normalize_query(query, backend)

        cursor.execute(norm_query, args)

        return cursor.lastrowid


# ---------------------------------------------------------
# SAFE SQL SCHEMA HELPERS
# ---------------------------------------------------------

def _remove_sql_comments(script: str) -> str:
    """
    Remove full-line SQL comments.

    Correct regex uses single backslashes inside raw strings.
    """

    return re.sub(
        r"(?m)^\s*--.*$",
        "",
        script
    )


def _is_drop_table_statement(statement: str) -> bool:
    """
    Detect destructive DROP TABLE statements.
    """

    return bool(
        re.match(
            r"(?is)^DROP\s+TABLE\b",
            statement.strip()
        )
    )


def _make_create_table_safe(statement: str) -> str:
    """
    Convert CREATE TABLE into CREATE TABLE IF NOT EXISTS.

    Existing IF NOT EXISTS clauses are preserved.
    """

    return re.sub(
        r"(?i)^CREATE\s+TABLE\s+(?!IF\s+NOT\s+EXISTS\b)",
        "CREATE TABLE IF NOT EXISTS ",
        statement,
        count=1
    )


# ---------------------------------------------------------
# DATABASE INITIALIZATION
# ---------------------------------------------------------

def init_db(force_recreate=False):
    """
    Initialize database tables safely.

    IMPORTANT:
    - Existing tables are preserved.
    - DROP TABLE statements are skipped.
    - Existing user accounts are not deleted.
    - Existing student profiles are not deleted.
    - Existing admin records are not deleted.
    - New tables are created only when they do not exist.

    force_recreate is retained for compatibility, but destructive
    recreation is deliberately not supported.
    """

    global ACTIVE_BACKEND

    if force_recreate:
        logger.warning(
            "force_recreate=True was requested, but destructive "
            "database recreation is disabled. Existing data is preserved."
        )

    determine_backend()

    Config.init_directories()

    # -----------------------------------------------------
    # MYSQL INITIALIZATION
    # -----------------------------------------------------

    if ACTIVE_BACKEND == "mysql":

        schema_path = BASE_DIR / "schema_mysql.sql"

        logger.info(
            "Initializing MySQL database from %s",
            schema_path
        )

        if not schema_path.exists():
            raise FileNotFoundError(
                f"MySQL schema file not found: {schema_path}"
            )

        with open(schema_path, "r", encoding="utf-8") as f:
            script = f.read()

        # Remove SQL comments.
        script = _remove_sql_comments(script)

        statements = script.split(";")

        executed = 0
        skipped = 0

        with get_db() as (conn, cursor, backend):

            for stmt in statements:

                cleaned = stmt.strip()

                if not cleaned:
                    continue

                # Never execute destructive DROP TABLE statements.
                if _is_drop_table_statement(cleaned):

                    skipped += 1

                    logger.warning(
                        "Skipping destructive SQL statement: %s",
                        cleaned[:150]
                    )

                    continue

                # Make CREATE TABLE safe for repeated startup.
                cleaned = _make_create_table_safe(cleaned)

                try:

                    cursor.execute(cleaned)

                    executed += 1

                except Exception:

                    logger.exception(
                        "Database schema statement failed: %s",
                        cleaned[:200]
                    )

                    raise

        logger.info(
            "MySQL schema initialization completed. "
            "Executed: %s, Skipped DROP TABLE: %s",
            executed,
            skipped
        )

    # -----------------------------------------------------
    # SQLITE INITIALIZATION
    # -----------------------------------------------------

    else:

        schema_path = BASE_DIR / "schema_sqlite.sql"

        logger.info(
            "Initializing SQLite database from %s",
            schema_path
        )

        if not schema_path.exists():
            raise FileNotFoundError(
                f"SQLite schema file not found: {schema_path}"
            )

        with open(schema_path, "r", encoding="utf-8") as f:
            script = f.read()

        script = _remove_sql_comments(script)

        statements = script.split(";")

        executed = 0
        skipped = 0

        with get_db() as (conn, cursor, backend):

            for stmt in statements:

                cleaned = stmt.strip()

                if not cleaned:
                    continue

                # Protect existing SQLite tables too.
                if _is_drop_table_statement(cleaned):

                    skipped += 1

                    logger.warning(
                        "Skipping destructive SQLite statement: %s",
                        cleaned[:150]
                    )

                    continue

                cleaned = _make_create_table_safe(cleaned)

                try:

                    cursor.execute(cleaned)

                    executed += 1

                except Exception:

                    logger.exception(
                        "SQLite schema statement failed: %s",
                        cleaned[:200]
                    )

                    raise

        logger.info(
            "SQLite schema initialization completed. "
            "Executed: %s, Skipped DROP TABLE: %s",
            executed,
            skipped
        )
