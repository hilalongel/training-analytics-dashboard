import os
from dotenv import load_dotenv
import getpass
import mysql.connector

load_dotenv(override=True)
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "training_demo")
DB_NAME = "training_synthetic_demo"

EXPECTED_COUNTS = {
    "employees": 600,
    "organizations": 12,
    "courses": 24,
    "training_records": 14400,
}

EXPECTED_STATUSES = {
    "Tamamlandı",
    "Devam ediyor",
    "Başlamadı",
}


def show_result(name, passed, detail=""):
    label = "PASS" if passed else "FAIL"
    print(f"[{label}] {name}")
    if detail:
        print(f"       {detail}")
    return passed


def main():
    password = os.getenv("DB_PASSWORD") or getpass.getpass("MySQL demo password: ")

    print("\nConnecting to MySQL...")
    conn = mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=password,
        database=DB_NAME,
        charset="utf8mb4",
        use_unicode=True,
        connection_timeout=10,
    )
    cur = conn.cursor()

    results = []

    print("\nDemo Training Monitoring - Validation Tests v2")
    print("=" * 52)

    # 1. Row counts
    for table, expected in EXPECTED_COUNTS.items():
        print(f"\nChecking {table} row count...")
        cur.execute(f"SELECT COUNT(*) FROM {table}") 
        actual = cur.fetchone()[0]
        results.append(
            show_result(
                f"{table} row count",
                actual == expected,
                f"Expected={expected:,}, Database={actual:,}",
            )
        )

    # 2. Status domain
    print("\nChecking status values...")
    cur.execute("SELECT DISTINCT status FROM training_records")
    statuses = {row[0] for row in cur.fetchall()}
    results.append(
        show_result(
            "Observed status values",
            statuses == EXPECTED_STATUSES,
            f"Found={sorted(statuses)}",
        )
    )

    # 3. Status counts / total reconciliation
    print("\nChecking status totals...")
    cur.execute("""
        SELECT status, COUNT(*)
        FROM training_records
        GROUP BY status
    """)
    status_counts = dict(cur.fetchall())
    status_total = sum(status_counts.values())

    results.append(
        show_result(
            "Status counts reconcile to total records",
            status_total == EXPECTED_COUNTS["training_records"],
            f"Status total={status_total:,}",
        )
    )

    # 4. Completion rate
    print("\nChecking completion rate...")
    completed = status_counts.get("Tamamlandı", 0)
    python_rate = round(
        100.0 * completed / EXPECTED_COUNTS["training_records"], 2
    )

    cur.execute("""
        SELECT ROUND(
            100.0 *
            SUM(CASE WHEN status = 'Tamamlandı' THEN 1 ELSE 0 END)
            / COUNT(*),
            2
        )
        FROM training_records
    """)
    sql_rate = float(cur.fetchone()[0])

    results.append(
        show_result(
            "Completion-rate calculation",
            python_rate == sql_rate,
            f"Expected/Python={python_rate:.2f}%, SQL={sql_rate:.2f}%",
        )
    )

    # 5. Relational integrity
    print("\nChecking relational integrity...")
    cur.execute("""
        SELECT COUNT(*)
        FROM training_records tr
        LEFT JOIN employees e
            ON tr.employee_id = e.employee_id
        LEFT JOIN courses c
            ON tr.course_id = c.course_id
        LEFT JOIN organizations o
            ON tr.organization_id = o.organization_id
        WHERE e.employee_id IS NULL
           OR c.course_id IS NULL
           OR o.organization_id IS NULL
    """)
    broken_links = cur.fetchone()[0]

    results.append(
        show_result(
            "Relational links",
            broken_links == 0,
            f"Broken links={broken_links:,}",
        )
    )

    # 6. Source-row uniqueness
    print("\nChecking source-row uniqueness...")
    cur.execute("""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT source_row_number) AS unique_source_rows
        FROM training_records
    """)
    total_rows, unique_source_rows = cur.fetchone()

    results.append(
        show_result(
            "Source row uniqueness",
            total_rows == unique_source_rows,
            f"Rows={total_rows:,}, Unique source rows={unique_source_rows:,}",
        )
    )
        # 7. Missing required fields
    print("\nChecking missing required fields...")
    cur.execute("""
        SELECT COUNT(*)
        FROM training_records
        WHERE employee_id IS NULL
        OR course_id IS NULL
        OR organization_id IS NULL
        OR start_datetime IS NULL
        OR end_datetime IS NULL
        OR status IS NULL
        OR source_row_number IS NULL
    """)
    missing_required = cur.fetchone()[0]

    results.append(
        show_result(
            "Missing required fields",
            missing_required == 0,
            f"Rows with missing required fields={missing_required:,}",
        )
    )


    # 8. End-before-start timestamps
    print("\nChecking date consistency...")
    cur.execute("""
        SELECT COUNT(*)
        FROM training_records
        WHERE end_datetime < start_datetime
    """)
    invalid_date_order = cur.fetchone()[0]

    results.append(
        show_result(
            "End-before-start timestamps",
            invalid_date_order == 0,
            f"Invalid date-order records={invalid_date_order:,}",
        )
    )
    print("\n" + "=" * 52)
    print(f"Validation tests passed: {sum(results)}/{len(results)}")
    print("RESULT:", "PASSED" if all(results) else "FAILED")

    print("\nNote: heavier audit queries are tested separately in the app.")
    print("This keeps the core validation script fast and predictable.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
