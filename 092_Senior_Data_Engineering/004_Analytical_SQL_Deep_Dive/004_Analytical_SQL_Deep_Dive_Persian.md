<div dir="rtl">

# فصل ۰۰۴: کاوش عمیق SQL تحلیلی

[نسخه انگلیسی](004_Analytical_SQL_Deep_Dive_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

در پایان این فصل، قادر خواهید بود:

- کوئری‌های تحلیلی پیشرفته را با **توابع پنجره‌ای (Window Functions)** شامل `ROW_NUMBER`، `RANK`، `DENSE_RANK`، `LAG`، `LEAD` و `FIRST_VALUE` بنویسید و تفاوت دقیق قاب‌های `ROWS BETWEEN` و `RANGE BETWEEN` را کنترل کنید.
- تبدیل‌های خوانا و قابل نگهداری را با **CTEها** ساختاردهی کرده و ساختارهای درختی یا تقویم پیوسته را با **CTEهای بازگشتی (Recursive CTE)** پیاده‌سازی کنید.
- الگوهای عملیاتی انبار داده شامل **حذف تکرار قطعی (Deduplication)**، **نشست‌بندی (Sessionization)**، **ابعاد به آرامی تغییرپذیر (SCD Type 1 & Type 2)** و **به‌روزرسانی افزایشی (`MERGE` / `ON CONFLICT`)** را اجرا کنید.
- گلوگاه‌های کوئری را با **`EXPLAIN ANALYZE`**، ایندکس‌گذاری ترکیبی و **هرس پارتیشن (Partition Pruning)** عیب‌یابی نمایید.
- تفاوت‌های سینتکسی و اجرایی میان **PostgreSQL**، **SQL Server** و **ClickHouse** را مدیریت کنید.

**پیش‌نیازها:** تسلط بر SQL رابطه‌ای (`JOIN`، `GROUP BY`، `HAVING`، زیرکوئری‌ها) و مطالعه [فصل ۰۰۳](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_Persian.md).

مثال قابل اجرای مرتبط در این مخزن: [../examples/002_analytical_sql_sqlite_lab.py](../examples/002_analytical_sql_sqlite_lab.py)

---

## ۲. ترتیب منطقی اجرای SQL و ساختار داخلی توابع پنجره‌ای

هرچند نگارش SQL با `SELECT` آغاز می‌شود، موتورهای پایگاه‌داده بندها را در یک خط لوله منطقی مشخص اجرا می‌کنند. توابع پنجره‌ای *پس از* `WHERE`، `GROUP BY` و `HAVING` اجرا می‌شوند؛ به همین دلیل نمی‌توان خروجی تابع پنجره‌ای را مستقیماً در `WHERE` فیلتر کرد (مگر آنکه گویش SQL از بند `QUALIFY` پشتیبانی کند).

```text
1. FROM / JOIN  --->  2. WHERE  --->  3. GROUP BY  --->  4. HAVING
                                                             |
                                                             v
7. LIMIT/OFFSET <--- 6. ORDER BY <--- 5. SELECT + WINDOW FUNCTIONS (PARTITION BY / ORDER BY / FRAME)
```

### ۲.۱ تفاوت معنایی `ROWS BETWEEN` و `RANGE BETWEEN`

- **`ROWS BETWEEN`**: قاب مبتنی بر تعداد فیزیکی ردیف نسبت به ردیف جاری (مثلاً `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` همیشه حداکثر ۷ ردیف فیزیکی را شامل می‌شود).
- **`RANGE BETWEEN`**: قاب منطقی مبتنی بر مقدار کلید `ORDER BY` (مثلاً `RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW` تمام ردیف‌هایی را که زمانشان در بازه ۷ روزه قرار دارد، از جمله مقادیر هم‌رتبه، در بر می‌گیرد).
- **دام مهم پیش‌فرض:** زمانی که `ORDER BY` بدون قاب صریح نوشته شود، استاندارد SQL به طور پیش‌فرض `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` را اعمال می‌کند. در نتیجه ردیف‌های دارای مقدار مساوی با هم جمع می‌شوند و تابع `LAST_VALUE()` تنها تا گروه هم‌مقدار جاری را برمی‌گرداند، مگر آنکه `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` را صریحاً ذکر کنید.

---

## ۳. الگوهای SQL تحلیلی در محیط عملیاتی

### ۳.۱ حذف تکرار قطعی و نشست‌بندی (Gaps-and-Islands)

```sql
-- 1. Deterministic Deduplication: Keep the latest event per order_id
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        status,
        amount_cents,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY updated_at DESC, ingested_at DESC
        ) AS rn
    FROM raw_orders
)
SELECT order_id, customer_id, status, amount_cents, updated_at
FROM ranked_orders
WHERE rn = 1;

-- 2. Clickstream Sessionization: Start a new session after 30 minutes of inactivity
WITH lagged_events AS (
    SELECT
        user_id,
        event_ts,
        LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts) AS prev_ts
    FROM clickstream_events
),
session_flags AS (
    SELECT
        user_id,
        event_ts,
        CASE
            WHEN prev_ts IS NULL
              OR EXTRACT(EPOCH FROM (event_ts - prev_ts)) > 1800 THEN 1
            ELSE 0
        END AS is_new_session
    FROM lagged_events
)
SELECT
    user_id,
    event_ts,
    SUM(is_new_session) OVER (
        PARTITION BY user_id
        ORDER BY event_ts
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS user_session_seq
FROM session_flags;
```

### ۳.۲ CTE بازگشتی (تولید ستون فقرات تقویمی / پیمایش سلسله‌مراتب)

```sql
-- Generate an unbroken daily calendar spine in PostgreSQL
WITH RECURSIVE date_spine AS (
    SELECT DATE '2026-01-01' AS dt
    UNION ALL
    SELECT (dt + INTERVAL '1 day')::DATE
    FROM date_spine
    WHERE dt < DATE '2026-01-31'
)
SELECT
    s.dt,
    COALESCE(SUM(o.amount_cents), 0) AS daily_revenue_cents
FROM date_spine s
LEFT JOIN fact_orders o
    ON o.order_date = s.dt
GROUP BY s.dt
ORDER BY s.dt;
```

### ۳.۳ ابعاد به آرامی تغییرپذیر (SCD Type 1 & Type 2) و Upsert افزایشی

- **SCD Type 1 (بازنویسی):** مقدار ویژگی را در جای خود جایگزین می‌کند بدون نگهداری تاریخچه؛ مناسب برای اصلاح اشتباهات تایپی یا ابرداده‌های بدون نیاز به ممیزی.
- **SCD Type 2 (حفظ تاریخچه):** نسخه قبلی را می‌بندد (`valid_to = current_ts, is_current = FALSE`) و رکورد فعال جدیدی درج می‌کند (`valid_from = current_ts, valid_to = '9999-12-31', is_current = TRUE`).

```sql
-- PostgreSQL Incremental Upsert (SCD Type 1 via ON CONFLICT)
INSERT INTO dim_customer (customer_id, tier, country, updated_at)
SELECT customer_id, tier, country, updated_at
FROM stg_customer_delta
ON CONFLICT (customer_id)
DO UPDATE SET
    tier       = EXCLUDED.tier,
    country    = EXCLUDED.country,
    updated_at = EXCLUDED.updated_at
WHERE EXCLUDED.updated_at > dim_customer.updated_at;

-- ANSI SQL MERGE (PostgreSQL 15+, SQL Server, Snowflake, BigQuery)
-- Step 1 of SCD Type 2: Expire changed active rows
MERGE INTO dim_customer_scd2 AS target
USING stg_customer_delta AS src
   ON target.customer_id = src.customer_id
  AND target.is_current = TRUE
WHEN MATCHED AND (target.tier IS DISTINCT FROM src.tier OR target.country IS DISTINCT FROM src.country) THEN
    UPDATE SET
        valid_to   = src.effective_ts,
        is_current = FALSE;

-- Step 2 of SCD Type 2: Insert newly arrived or changed current versions
INSERT INTO dim_customer_scd2 (customer_id, tier, country, valid_from, valid_to, is_current)
SELECT src.customer_id, src.tier, src.country, src.effective_ts, TIMESTAMP '9999-12-31 00:00:00', TRUE
FROM stg_customer_delta AS src
LEFT JOIN dim_customer_scd2 AS cur
    ON cur.customer_id = src.customer_id
   AND cur.is_current = TRUE
WHERE cur.customer_id IS NULL;
```

---

## ۴. پلن‌های اجرایی (`EXPLAIN ANALYZE`)، ایندکس‌گذاری و هرس پارتیشن

پیش از استقرار کوئری‌های زمان‌بندی‌شده، همیشه پلن اجرایی را روی حجم داده واقعی بررسی کنید.

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT customer_id, SUM(amount_cents)
FROM fact_orders
WHERE order_date >= DATE '2026-01-01'
  AND order_date <  DATE '2026-02-01'
  AND status = 'COMPLETED'
GROUP BY customer_id;
```

**مهندس ارشد داده در `EXPLAIN ANALYZE` به دنبال چیست؟**
- **هرس پارتیشن (Partition Pruning):** مطمئن شوید تنها پارتیشن `fact_orders_2026_01` اسکن می‌شود؛ پیچاندن ستون پارتیشن در تابعی مثل `DATE_TRUNC('month', order_date) = ...` هرس پارتیشن را غیرفعال می‌کند (شرط غیر SARGable).
- **اختلاف ردیف‌های تخمینی و واقعی:** واگرایی شدید نشانه کهنه‌بودن آمار `ANALYZE` است که موجب انتخاب Nested Loop به جای Hash Join توسط برنامه‌ریز می‌شود.
- **سرریز به دیسک (Disk Spills):** مشاهده `Sort Method: external merge Disk` یا `Batches: >1` در Hash Aggregate نشانه کمبود `work_mem` یا نبود پیش‌تجمیع است.
- **ترتیب ستون‌ها در ایندکس ترکیبی:** ابتدا ستون‌های شرط تساوی (`status`) و سپس ستون‌های شرط بازه‌ای (`order_date`) قرار گیرند، یا با `INCLUDE (amount_cents)` به `Index Only Scan` برسید.

---

## ۵. تفاوت‌های گویش SQL: PostgreSQL در برابر SQL Server و ClickHouse

| ویژگی / الگو | PostgreSQL (15+) | SQL Server (T-SQL) | ClickHouse (OLAP) |
| :--- | :--- | :--- | :--- |
| **Upsert / تغییر ردیف** | `INSERT ... ON CONFLICT` و `MERGE` | `MERGE` (به همراه `WITH (HOLDLOCK)` برای ایمنی همزمانی) | الگوی Append-only با `ReplacingMergeTree` + `FINAL` یا `argMax()` (پرهیز از `UPDATE` ردیفی) |
| **فیلتر خروجی پنجره‌ای** | قرار دادن درون CTE یا زیرکوئری | قرار دادن درون CTE یا زیرکوئری | پشتیبانی مستقیم از بند `QUALIFY` (نسخه 24.x+) |
| **مقایسه امن با NULL** | `IS DISTINCT FROM` | `IS DISTINCT FROM` (SQL Server 2022+) | `!=` روی `Nullable` یا `coalesce()` / `isNotDistinctFrom` |
| **پلن اجرایی** | `EXPLAIN (ANALYZE, BUFFERS)` | `SET STATISTICS IO, TIME ON` + پلن واقعی | `EXPLAIN PIPELINE` / `EXPLAIN indexes = 1` + `system.query_log` |
| **محاسبات تاریخ** | `ts + INTERVAL '7 days'` | `DATEADD(day, 7, ts)` | `ts + INTERVAL 7 DAY` یا `addDays(ts, 7)` |

---

## ۶. اشتباهات و دام‌های رایج

۱. **شروط غیر SARGable و شکست هرس پارتیشن:** نوشتن `WHERE YEAR(order_date) = 2026` کل جدول را در تمام پارتیشن‌ها اسکن می‌کند؛ به جای آن از بازه مستقیم `WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'` استفاده کنید.
۲. **مرتب‌سازی غیرقطعی در `ROW_NUMBER()`:** مرتب‌سازی صرفاً بر اساس `updated_at DESC` هنگام هم‌زمانی دو رکورد، در اجراهای تکراری خروجی غیرقابل پیش‌بینی می‌دهد. همیشه یک کلید یکتا (مثل `event_id DESC`) به عنوان Tie-Breaker اضافه کنید.
۳. **نادیده‌گرفتن رفتار `NULL` در `NOT IN`:** عبارت `WHERE id NOT IN (SELECT id FROM other)` اگر زیرکوئری حتی یک مقدار `NULL` داشته باشد، **صفر ردیف** برمی‌گرداند. همواره `NOT EXISTS` یا `LEFT JOIN ... WHERE other.id IS NULL` را ترجیح دهید.
۴. **فرض حذف تکرار همزمان در `ReplacingMergeTree` کلک‌هاوس:** حذف تکرار در ClickHouse به صورت ناهمگام در ادغام‌های پس‌زمینه رخ می‌دهد؛ برای یکتایی قطعی در زمان کوئری از `argMax()` یا `FINAL` استفاده کنید.

---

## ۷. تمرین عملی: آزمایشگاه SQL تحلیلی

آزمایشگاه SQLite مخزن را اجرا کرده و خروجی هر کوئری را تحلیل کنید:

```bash
python examples/002_analytical_sql_sqlite_lab.py
```

در شل‌های خودکار ویندوز:

```powershell
cmd /c python examples/002_analytical_sql_sqlite_lab.py
```

**تکلیف شما:**
۱. فایل [../examples/002_analytical_sql_sqlite_lab.py](../examples/002_analytical_sql_sqlite_lab.py) را بررسی کنید که شامل درآمد غلتان ۷ روزه، رتبه‌بندی مشتریان (`RANK` در برابر `DENSE_RANK`)، نشست‌بندی و کوئری‌های SCD Type 2 است.
۲. یک کوئری **نرخ نگهداشت کوهورت (Cohort Retention)** (مقایسه مشتریان فعال ماه ۰ با ماه ۱) با استفاده از CTE و `FIRST_VALUE` اضافه کنید.
۳. دستور `EXPLAIN QUERY PLAN` را روی کوئری Deduplication قبل و بعد از افزودن ایندکس ترکیبی `(order_id, updated_at DESC)` اجرا کرده و تغییر پلن را مستند نمایید.

**معیارهای پذیرش:**
- اسکریپت آزمایشگاه با کد خروجی 0 اجرا شود و نتایج راستی‌آزمایی‌شده توابع پنجره‌ای، Deduplication و SCD Type 2 را چاپ کند.
- خروجی `EXPLAIN QUERY PLAN` اثبات کند که استفاده از ایندکس باعث حذف `USE TEMP B-TREE FOR ORDER BY` یا کاهش ردیف‌های اسکن‌شده شده است.

---

## ۸. مستندات رسمی و منابع

- [PostgreSQL Window Functions Documentation](https://www.postgresql.org/docs/current/tutorial-window.html)
- [PostgreSQL `EXPLAIN` and Query Planning](https://www.postgresql.org/docs/current/using-explain.html)
- [SQL Server `MERGE` Reference](https://learn.microsoft.com/en-us/sql/t-sql/statements/merge-transact-sql)
- [ClickHouse Window Functions & `EXPLAIN`](https://clickhouse.com/docs/en/sql-reference/window-functions)

---

**مسیر مطالعه:** [قبلی: فصل ۰۰۳ — پایتون برای مهندسی داده](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_Persian.md) | [بعدی: فصل ۰۰۵ — خطوط لوله ETL، ELT و دریافت داده](../005_ETL_ELT_and_Data_Ingestion_Pipelines/005_ETL_ELT_and_Data_Ingestion_Pipelines_Persian.md)

</div>
