"""
Purpose:
    Capstone Project: Clean Architecture Expense & Budget Tracker built with
    100% Python standard library. Integrates type hints, frozen dataclasses,
    Protocol-based dependency injection, custom domain exceptions, SQLite
    persistence with transactions, Decimal monetary precision, analytics,
    JSON report export, and end-to-end automated verification.

Architecture layers:
    1. Domain Layer      : Immutable models (`Expense`, `MonthlyBudget`,
                           `CategorySummary`), domain exceptions, and
                           `ExpenseRepository` Protocol.
    2. Infrastructure    : `SqliteExpenseRepository` implementing persistence
                           over SQLite (`:memory:` or file path).
    3. Application Layer : `ExpenseService` encapsulating business rules,
                           budget threshold alerts, monthly analytics, and
                           JSON serialization.
    4. Verification Run  : Self-contained end-to-end demo inside `main()`
                           using a temporary directory that cleans itself up.

How to run:
    Windows: cmd /c py -3.12 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py
    Linux/macOS: python3 018_Capstone_Project_Exercises_and_Solutions/examples/001_capstone_expense_tracker.py
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol


# =============================================================================
# 1. Domain Layer: Exceptions, Models, and Repository Protocol
# =============================================================================


class ExpenseTrackerError(Exception):
    """Base exception for all Expense Tracker domain errors."""


class ValidationError(ExpenseTrackerError):
    """Raised when domain invariants are violated."""


class BudgetExceededWarning(ExpenseTrackerError):
    """Domain error type reserved for strict budget enforcement policies."""


@dataclass(frozen=True)
class Expense:
    """Immutable expense record using integer cents to avoid float rounding bugs."""

    expense_id: int | None
    expense_date: date
    category: str
    description: str
    amount_cents: int

    @property
    def amount_decimal(self) -> Decimal:
        return (Decimal(self.amount_cents) / Decimal(100)).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class BudgetStatus:
    """Budget utilization snapshot for a specific month and category."""

    month: str
    category: str
    limit_cents: int
    spent_cents: int

    @property
    def remaining_cents(self) -> int:
        return self.limit_cents - self.spent_cents

    @property
    def utilization_percent(self) -> float:
        if self.limit_cents <= 0:
            return 100.0
        return round((self.spent_cents / self.limit_cents) * 100.0, 1)

    @property
    def is_over_budget(self) -> bool:
        return self.spent_cents > self.limit_cents


@dataclass(frozen=True)
class MonthlyReport:
    """Aggregated analytics report for a YYYY-MM period."""

    month: str
    total_spent_cents: int
    expense_count: int
    by_category_cents: dict[str, int]
    budget_statuses: list[BudgetStatus]
    alerts: list[str]


class ExpenseRepository(Protocol):
    """Persistence port enabling clean separation between logic and SQLite."""

    def add_expense(self, expense: Expense) -> Expense:
        ...

    def list_expenses_by_month(self, month: str) -> list[Expense]:
        ...

    def set_budget(self, month: str, category: str, limit_cents: int) -> None:
        ...

    def get_budgets_by_month(self, month: str) -> dict[str, int]:
        ...


# =============================================================================
# 2. Infrastructure Layer: SQLite Repository Implementation
# =============================================================================


class SqliteExpenseRepository:
    """SQLite-backed implementation of ExpenseRepository."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._initialize_schema()

    def _initialize_schema(self) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expense_date TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0)
                );

                CREATE TABLE IF NOT EXISTS budgets (
                    month TEXT NOT NULL,
                    category TEXT NOT NULL,
                    limit_cents INTEGER NOT NULL CHECK (limit_cents > 0),
                    PRIMARY KEY (month, category)
                );

                CREATE INDEX IF NOT EXISTS idx_expenses_date
                ON expenses (expense_date);
                """
            )

    def add_expense(self, expense: Expense) -> Expense:
        with self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO expenses (expense_date, category, description, amount_cents)
                VALUES (?, ?, ?, ?)
                """,
                (
                    expense.expense_date.isoformat(),
                    expense.category,
                    expense.description,
                    expense.amount_cents,
                ),
            )
        assert cursor.lastrowid is not None
        return Expense(
            expense_id=int(cursor.lastrowid),
            expense_date=expense.expense_date,
            category=expense.category,
            description=expense.description,
            amount_cents=expense.amount_cents,
        )

    def list_expenses_by_month(self, month: str) -> list[Expense]:
        rows = self._conn.execute(
            """
            SELECT id, expense_date, category, description, amount_cents
            FROM expenses
            WHERE substr(expense_date, 1, 7) = ?
            ORDER BY expense_date ASC, id ASC
            """,
            (month,),
        ).fetchall()
        return [
            Expense(
                expense_id=int(row["id"]),
                expense_date=date.fromisoformat(row["expense_date"]),
                category=str(row["category"]),
                description=str(row["description"]),
                amount_cents=int(row["amount_cents"]),
            )
            for row in rows
        ]

    def set_budget(self, month: str, category: str, limit_cents: int) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO budgets (month, category, limit_cents)
                VALUES (?, ?, ?)
                ON CONFLICT(month, category) DO UPDATE SET limit_cents = excluded.limit_cents
                """,
                (month, category, limit_cents),
            )

    def get_budgets_by_month(self, month: str) -> dict[str, int]:
        rows = self._conn.execute(
            "SELECT category, limit_cents FROM budgets WHERE month = ? ORDER BY category ASC",
            (month,),
        ).fetchall()
        return {str(row["category"]): int(row["limit_cents"]) for row in rows}

    def close(self) -> None:
        self._conn.close()


# =============================================================================
# 3. Application Layer: Business Rules, Analytics, and Reporting
# =============================================================================


def parse_money_to_cents(amount_text: str) -> int:
    """Safely convert a decimal string like '42.50' into integer cents (4250)."""
    try:
        dec = Decimal(amount_text.strip())
    except InvalidOperation as exc:
        raise ValidationError(f"Invalid monetary amount: {amount_text!r}") from exc
    if dec <= 0:
        raise ValidationError("Monetary amount must be strictly positive")
    cents = int((dec * 100).quantize(Decimal("1")))
    return cents


def format_cents(cents: int) -> str:
    """Format integer cents into a dollar string (supports negative remaining balances)."""
    sign = "-" if cents < 0 else ""
    abs_cents = abs(cents)
    return f"{sign}${abs_cents // 100:,}.{abs_cents % 100:02d}"


class ExpenseService:
    """Orchestrates expense recording, monthly budget alerts, and JSON reporting."""

    def __init__(self, repository: ExpenseRepository) -> None:
        self._repo = repository

    def record_expense(
        self,
        expense_date: date,
        category: str,
        description: str,
        amount_text: str,
    ) -> Expense:
        clean_category = category.strip().lower()
        clean_desc = description.strip()
        if not clean_category:
            raise ValidationError("Category cannot be empty")
        if not clean_desc:
            raise ValidationError("Description cannot be empty")
        amount_cents = parse_money_to_cents(amount_text)

        return self._repo.add_expense(
            Expense(
                expense_id=None,
                expense_date=expense_date,
                category=clean_category,
                description=clean_desc,
                amount_cents=amount_cents,
            )
        )

    def configure_budget(self, month: str, category: str, limit_text: str) -> None:
        clean_category = category.strip().lower()
        if len(month) != 7 or month[4] != "-":
            raise ValidationError("Month must follow YYYY-MM format")
        limit_cents = parse_money_to_cents(limit_text)
        self._repo.set_budget(month, clean_category, limit_cents)

    def generate_monthly_report(self, month: str) -> MonthlyReport:
        expenses = self._repo.list_expenses_by_month(month)
        budgets = self._repo.get_budgets_by_month(month)

        by_category: dict[str, int] = {}
        total_cents = 0
        for exp in expenses:
            total_cents += exp.amount_cents
            by_category[exp.category] = by_category.get(exp.category, 0) + exp.amount_cents

        statuses: list[BudgetStatus] = []
        alerts: list[str] = []
        for category, limit_cents in budgets.items():
            spent = by_category.get(category, 0)
            status = BudgetStatus(
                month=month,
                category=category,
                limit_cents=limit_cents,
                spent_cents=spent,
            )
            statuses.append(status)
            if status.is_over_budget:
                alerts.append(
                    f"OVER BUDGET [{category}]: spent {format_cents(spent)} "
                    f"vs limit {format_cents(limit_cents)}"
                )
            elif status.utilization_percent >= 80.0:
                alerts.append(
                    f"HIGH USAGE [{category}]: {status.utilization_percent:.1f}% of budget used"
                )

        return MonthlyReport(
            month=month,
            total_spent_cents=total_cents,
            expense_count=len(expenses),
            by_category_cents=dict(sorted(by_category.items())),
            budget_statuses=statuses,
            alerts=alerts,
        )

    def export_report_json(self, report: MonthlyReport, output_path: Path) -> Path:
        payload = {
            "month": report.month,
            "expense_count": report.expense_count,
            "total_spent": format_cents(report.total_spent_cents),
            "by_category": {
                cat: format_cents(cents) for cat, cents in report.by_category_cents.items()
            },
            "budgets": [
                {
                    "category": s.category,
                    "limit": format_cents(s.limit_cents),
                    "spent": format_cents(s.spent_cents),
                    "remaining": format_cents(s.remaining_cents),
                    "utilization_percent": s.utilization_percent,
                    "over_budget": s.is_over_budget,
                }
                for s in report.budget_statuses
            ],
            "alerts": report.alerts,
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return output_path


# =============================================================================
# 4. End-to-End Verification Run
# =============================================================================


def main() -> None:
    """Run a complete end-to-end Capstone verification inside a temporary workspace."""
    with tempfile.TemporaryDirectory(prefix="expense_tracker_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        db_file = tmp_path / "ledger.sqlite3"
        report_file = tmp_path / "report_2026_05.json"

        repo = SqliteExpenseRepository(db_file)
        try:
            service = ExpenseService(repo)

            print("=== 1. Configuring Monthly Budgets (2026-05) ===")
            service.configure_budget("2026-05", "food", "400.00")
            service.configure_budget("2026-05", "cloud", "150.00")
            service.configure_budget("2026-05", "transport", "100.00")

            print("=== 2. Recording Expenses ===")
            entries = [
                (date(2026, 5, 2), "Food", "Weekly groceries", "145.75"),
                (date(2026, 5, 5), "Cloud", "Managed PostgreSQL + VM", "168.50"),
                (date(2026, 5, 10), "Food", "Team lunch", "82.25"),
                (date(2026, 5, 14), "Food", "Farmers market", "110.00"),
                (date(2026, 5, 19), "Transport", "Metro monthly pass", "55.00"),
                # Different month entry should be excluded from 2026-05 report.
                (date(2026, 6, 1), "Food", "June coffee beans", "24.00"),
            ]
            for exp_date, cat, desc, amt in entries:
                saved = service.record_expense(exp_date, cat, desc, amt)
                print(
                    f"  Saved #{saved.expense_id}: {saved.expense_date} | "
                    f"{saved.category:10s} | {format_cents(saved.amount_cents):>8s} | {saved.description}"
                )

            print("\n=== 3. Verifying Validation Guardrails ===")
            try:
                service.record_expense(date(2026, 5, 20), "food", "Bad amount", "-15.00")
                raise AssertionError("Negative expense should have raised ValidationError")
            except ValidationError as exc:
                print(f"  Caught expected ValidationError: {exc}")

            print("\n=== 4. Monthly Analytics Report (2026-05) ===")
            report = service.generate_monthly_report("2026-05")
            print(f"  Expenses counted: {report.expense_count}")
            print(f"  Total spent:      {format_cents(report.total_spent_cents)}")
            for cat, cents in report.by_category_cents.items():
                print(f"    - {cat:10s}: {format_cents(cents)}")
            print("  Alerts:")
            for alert in report.alerts:
                print(f"    * {alert}")

            print("\n=== 5. Exporting JSON Report ===")
            exported = service.export_report_json(report, report_file)
            loaded_json = json.loads(exported.read_text(encoding="utf-8"))
            print(f"  Exported valid JSON ({len(loaded_json['budgets'])} budgets tracked)")

            assert report.expense_count == 5
            assert report.total_spent_cents == 56_150
            assert report.by_category_cents["cloud"] == 16_850
            assert report.by_category_cents["food"] == 33_800
            assert any("OVER BUDGET [cloud]" in a for a in report.alerts)
            assert any("HIGH USAGE [food]" in a for a in report.alerts)
            assert loaded_json["total_spent"] == "$561.50"
            print("\nCapstone end-to-end verification passed cleanly (temp files auto-cleaned).")
        finally:
            repo.close()


if __name__ == "__main__":
    main()
