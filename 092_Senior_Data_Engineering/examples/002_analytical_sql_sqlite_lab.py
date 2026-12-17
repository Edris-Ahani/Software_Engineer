"""002 - Analytical SQL Lab (Window Functions, CTEs, Deduplication, SCD Type 2).

Purpose:
    Execute production analytical SQL patterns using Python's built-in SQLite3
    engine: ROW_NUMBER deduplication, 3-day moving averages, user sessionization
    with LAG, SCD Type 2 validity intervals, and EXPLAIN QUERY PLAN inspection.

Working directory:
    092_Senior_Data_Engineering/

Input:
    In-memory analytical dataset seeded by this script.

Expected output:
    Prints deduplicated event rows, moving revenue averages, derived user
    sessions, active SCD Type 2 customer records, and query execution plan.

Limitations:
    SQLite is used for zero-dependency portability. PostgreSQL, SQL Server, and
    ClickHouse offer additional dialect features (e.g., QUALIFY, RANGE intervals,
    parallel hash aggregation, and columnar engines).
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Tuple


def create_seeded_connection() -> sqlite3.Connection:
    """Create an in-memory SQLite database populated with sample analytical tables."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE raw_orders (
            order_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            amount_usd REAL NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE daily_revenue (
            revenue_date TEXT PRIMARY KEY,
            total_usd REAL NOT NULL
        );

        CREATE TABLE click_events (
            user_id TEXT NOT NULL,
            event_ts INTEGER NOT NULL,
            page TEXT NOT NULL
        );

        CREATE TABLE dim_customer_scd2 (
            surrogate_key INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            plan_tier TEXT NOT NULL,
            valid_from TEXT NOT NULL,
            valid_to TEXT,
            is_current INTEGER NOT NULL
        );

        CREATE INDEX idx_click_user_ts ON click_events(user_id, event_ts);
        """
    )

    cursor.executemany(
        "INSERT INTO raw_orders VALUES (?, ?, ?, ?)",
        [
            ("ord-1", "cust-a", 100.0, "2026-12-01T10:00:00Z"),
            ("ord-1", "cust-a", 120.0, "2026-12-01T10:05:00Z"),
            ("ord-2", "cust-b", 250.0, "2026-12-01T11:00:00Z"),
            ("ord-3", "cust-a", 75.0, "2026-12-02T09:00:00Z"),
            ("ord-3", "cust-a", 75.0, "2026-12-02T09:01:00Z"),
        ],
    )

    cursor.executemany(
        "INSERT INTO daily_revenue VALUES (?, ?)",
        [
            ("2026-12-01", 370.0),
            ("2026-12-02", 420.0),
            ("2026-12-03", 510.0),
            ("2026-12-04", 480.0),
            ("2026-12-05", 600.0),
        ],
    )

    # Timestamps in epoch seconds; a gap > 1800s (30 minutes) starts a new session.
    cursor.executemany(
        "INSERT INTO click_events VALUES (?, ?, ?)",
        [
            ("u1", 1000, "/home"),
            ("u1", 1300, "/pricing"),
            ("u1", 1600, "/checkout"),
            ("u1", 5000, "/home"),
            ("u1", 5400, "/docs"),
            ("u2", 2000, "/home"),
            ("u2", 2100, "/search"),
        ],
    )

    cursor.executemany(
        """
        INSERT INTO dim_customer_scd2 (customer_id, plan_tier, valid_from, valid_to, is_current)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            ("cust-a", "starter", "2026-01-01", "2026-06-30", 0),
            ("cust-a", "pro", "2026-07-01", None, 1),
            ("cust-b", "enterprise", "2026-03-15", None, 1),
        ],
    )

    conn.commit()
    return conn


def run_analytical_queries(conn: sqlite3.Connection) -> Dict[str, List[Dict[str, Any]]]:
    """Run core analytical SQL patterns and return structured results."""
    cursor = conn.cursor()

    # 1. Latest-record deduplication using ROW_NUMBER()
    dedup_rows = [
        dict(row)
        for row in cursor.execute(
            """
            WITH ranked_orders AS (
                SELECT
                    order_id,
                    customer_id,
                    amount_usd,
                    updated_at,
                    ROW_NUMBER() OVER (
                        PARTITION BY order_id
                        ORDER BY updated_at DESC
                    ) AS row_num
                FROM raw_orders
            )
            SELECT order_id, customer_id, amount_usd, updated_at
            FROM ranked_orders
            WHERE row_num = 1
            ORDER BY order_id;
            """
        )
    ]

    # 2. 3-day moving average and cumulative running total
    moving_avg_rows = [
        dict(row)
        for row in cursor.execute(
            """
            SELECT
                revenue_date,
                total_usd,
                ROUND(
                    AVG(total_usd) OVER (
                        ORDER BY revenue_date
                        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                    ),
                    2
                ) AS moving_avg_3d,
                SUM(total_usd) OVER (
                    ORDER BY revenue_date
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS cumulative_usd
            FROM daily_revenue
            ORDER BY revenue_date;
            """
        )
    ]

    # 3. Sessionization with LAG + cumulative session boundary flag
    session_rows = [
        dict(row)
        for row in cursor.execute(
            """
            WITH lagged AS (
                SELECT
                    user_id,
                    event_ts,
                    page,
                    LAG(event_ts) OVER (
                        PARTITION BY user_id
                        ORDER BY event_ts
                    ) AS prev_ts
                FROM click_events
            ),
            flagged AS (
                SELECT
                    user_id,
                    event_ts,
                    page,
                    CASE
                        WHEN prev_ts IS NULL OR (event_ts - prev_ts) > 1800 THEN 1
                        ELSE 0
                    END AS is_new_session
                FROM lagged
            ),
            sessionized AS (
                SELECT
                    user_id,
                    event_ts,
                    page,
                    SUM(is_new_session) OVER (
                        PARTITION BY user_id
                        ORDER BY event_ts
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                    ) AS session_num
                FROM flagged
            )
            SELECT
                user_id,
                session_num,
                COUNT(*) AS events_in_session,
                MIN(event_ts) AS start_ts,
                MAX(event_ts) AS end_ts
            FROM sessionized
            GROUP BY user_id, session_num
            ORDER BY user_id, session_num;
            """
        )
    ]

    # 4. Point-in-time join against SCD Type 2 dimension
    scd2_rows = [
        dict(row)
        for row in cursor.execute(
            """
            SELECT
                customer_id,
                plan_tier,
                valid_from,
                COALESCE(valid_to, '9999-12-31') AS effective_valid_to
            FROM dim_customer_scd2
            WHERE '2026-05-01' BETWEEN valid_from AND COALESCE(valid_to, '9999-12-31')
            ORDER BY customer_id;
            """
        )
    ]

    # 5. Execution plan inspection
    plan_rows: List[Dict[str, Any]] = [
        {"detail": row["detail"]}
        for row in cursor.execute(
            """
            EXPLAIN QUERY PLAN
            SELECT user_id, event_ts, page
            FROM click_events
            WHERE user_id = 'u1' AND event_ts >= 1500;
            """
        )
    ]

    return {
        "dedup": dedup_rows,
        "moving_avg": moving_avg_rows,
        "sessions": session_rows,
        "scd2_as_of_2026_05_01": scd2_rows,
        "query_plan": plan_rows,
    }


def main() -> None:
    """Run all analytical SQL demonstrations and display output."""
    conn = create_seeded_connection()
    results = run_analytical_queries(conn)
    conn.close()

    print("=== 002: Analytical SQL Lab Results ===")
    print("\n1) Deduplicated Orders (ROW_NUMBER):")
    for row in results["dedup"]:
        print(f"  {row}")

    print("\n2) 3-Day Moving Average & Running Total:")
    for row in results["moving_avg"]:
        print(f"  {row}")

    print("\n3) User Sessionization (30-min inactivity timeout via LAG):")
    for row in results["sessions"]:
        print(f"  {row}")

    print("\n4) SCD Type 2 Point-in-Time Lookup (as of 2026-05-01):")
    for row in results["scd2_as_of_2026_05_01"]:
        print(f"  {row}")

    print("\n5) EXPLAIN QUERY PLAN (verifying composite index usage):")
    for row in results["query_plan"]:
        print(f"  {row['detail']}")


if __name__ == "__main__":
    main()
