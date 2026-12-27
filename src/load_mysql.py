import os
from dotenv import load_dotenv



from pathlib import Path
import csv  #to read csv files
import getpass  #to get the SQL password 
import mysql.connector  #connect Python with mySQL
from mysql.connector import Error #catch the errors from mySql

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "prepared_data"

load_dotenv(override=True)
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "training_demo")
DB_NAME = "training_synthetic_demo"
BATCH_SIZE = 5000

FILES = {
    "employees": DATA_DIR / "employees.csv",
    "organizations": DATA_DIR / "organizations.csv",
    "courses": DATA_DIR / "courses.csv",
    "training_records": DATA_DIR / "training_records.csv",
}


def check_files():
    missing = [str(path) for path in FILES.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Prepared CSV file(s) not found:\n- " + "\n- ".join(missing)
            + "\n\nRun 02_prepare_data.py first."
        )


def count_csv_rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f: #for the Turkish characters
        return max(sum(1 for _ in f) - 1, 0)


def batched_rows(path, expected_columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:  
        reader = csv.DictReader(f)

        if reader.fieldnames != expected_columns:
            raise ValueError(
                f"Unexpected columns in {path.name}.\n"
                f"Expected: {expected_columns}\n"
                f"Found:    {reader.fieldnames}"
            )

        batch = []
        for row in reader:
            batch.append(tuple(row[col] for col in expected_columns))
            if len(batch) >= BATCH_SIZE:
                yield batch
                batch = []

        if batch:
            yield batch


def load_table(cursor, table_name, path, columns, insert_sql):
    total = count_csv_rows(path)
    inserted = 0

    print(f"\nLoading {table_name} ({total:,} rows)...")

    for batch in batched_rows(path, columns):
        cursor.executemany(insert_sql, batch)
        inserted += len(batch)

        if total >= 10000:
            print(f"  {inserted:,}/{total:,}", end="\r")

    print(f"  {inserted:,}/{total:,} loaded.")


def main():
    check_files()

    print("Demo Training Monitoring - MySQL Loader")
    print("--------------------------------------")
    print(f"Database: {DB_NAME}")
    print(f"Host: {DB_HOST}:{DB_PORT}")
    print(f"User: {DB_USER}")

    password = os.getenv("DB_PASSWORD") or getpass.getpass("MySQL demo password: ")

    connection = None

    try:
        print("\n1/5 - Connecting to MySQL...")
        connection = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=password,
            database=DB_NAME,
            charset="utf8mb4",
            use_unicode=True,
        )

        if not connection.is_connected():
            raise RuntimeError("Could not connect to MySQL.")

        cursor = connection.cursor()

        print("2/5 - Checking required tables...")
        required_tables = {
            "employees",
            "organizations",
            "courses",
            "training_records",
        }

        cursor.execute("SHOW TABLES")
        found_tables = {row[0] for row in cursor.fetchall()}

        missing_tables = required_tables - found_tables
        if missing_tables:
            raise RuntimeError(
                "Required table(s) missing: "
                + ", ".join(sorted(missing_tables))
                + "\nRun 01_create_schema.sql in MySQL Workbench first."
            )

        print("3/5 - Checking that demo tables are empty...")
        for table in sorted(required_tables):
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            if cursor.fetchone()[0]:
                raise RuntimeError("Demo tables already contain data. No rows were replaced.")

        print("4/5 - Loading prepared data...")

        load_table(
            cursor,
            "employees",
            FILES["employees"],
            ["employee_id", "employee_code"],
            """
            INSERT INTO employees (employee_id, employee_code)
            VALUES (%s, %s)
            """,
        )
        connection.commit()

        load_table(
            cursor,
            "organizations",
            FILES["organizations"],
            ["organization_id", "organization_name"],
            """
            INSERT INTO organizations (organization_id, organization_name)
            VALUES (%s, %s)
            """,
        )
        connection.commit()

        load_table(
            cursor,
            "courses",
            FILES["courses"],
            ["course_id", "course_code", "course_name"],
            """
            INSERT INTO courses (course_id, course_code, course_name)
            VALUES (%s, %s, %s)
            """,
        )
        connection.commit()

        load_table(
            cursor,
            "training_records",
            FILES["training_records"],
            [
                "record_id",
                "employee_id",
                "course_id",
                "organization_id",
                "start_datetime",
                "end_datetime",
                "status",
                "source_row_number",
            ],
            """
            INSERT INTO training_records (
                record_id,
                employee_id,
                course_id,
                organization_id,
                start_datetime,
                end_datetime,
                status,
                source_row_number
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
        )
        connection.commit()

        print("\n5/5 - Verifying database row counts...")

        expected_counts = {
            table: count_csv_rows(path)
            for table, path in FILES.items()
        }

        all_ok = True
        for table in [
            "employees",
            "organizations",
            "courses",
            "training_records",
        ]:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            actual = cursor.fetchone()[0]
            expected = expected_counts[table]
            result = "OK" if actual == expected else "MISMATCH"
            print(
                f"  {table:<18} "
                f"expected={expected:>7,}  actual={actual:>7,}  {result}"
            )
            if actual != expected:
                all_ok = False

        cursor.execute("""
            SELECT status, COUNT(*)
            FROM training_records
            GROUP BY status
            ORDER BY COUNT(*) DESC
        """)
        status_rows = cursor.fetchall()

        print("\nStatus distribution in MySQL:")
        for status, count in status_rows:
            print(f"  - {status}: {count:,}")

        if not all_ok:
            raise RuntimeError(
                "At least one table count does not match the prepared CSV."
            )

        print("\nSUCCESS: All prepared synthetic records were loaded and verified.")

    except Error as e:
        if connection and connection.is_connected():
            connection.rollback()
        print("\nMySQL ERROR:")
        print(e)
        raise

    finally:
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()