import os
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Optional

import mysql.connector
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError
from pydantic import BaseModel


load_dotenv(override=True)


# ============================================================
# RESPONSE MODELS
# ============================================================

class KPIResponse(BaseModel):
    total_trainings: int
    completed: int
    ongoing: int
    not_started: int
    employees: int
    completion_rate: float


class CourseResponse(BaseModel):
    course_id: int
    course_code: str
    course_name: str


class OrganizationResponse(BaseModel):
    organization_id: int
    organization_name: str


class EmployeeResponse(BaseModel):
    employee_id: int
    employee_code: str


class TrainingResponse(BaseModel):
    record_id: int
    employee_id: int
    employee_code: str
    course_id: int
    course_code: str
    course_name: str
    organization_id: int
    organization_name: str
    start_datetime: datetime
    end_datetime: datetime
    status: str


class EmployeeTrainingResponse(BaseModel):
    record_id: int
    employee_id: int
    course_code: str
    course_name: str
    organization_name: str
    start_datetime: datetime
    end_datetime: datetime
    status: str


class TrainingStatus(str, Enum):
    completed = "Tamamlandı"
    ongoing = "Devam ediyor"
    not_started = "Başlamadı"


app = FastAPI(
    title="Training Analytics API",
    description="Backend API for the Employee Training Monitoring & Analytics prototype",
    version="2.0.0",
)


# ============================================================
# DATABASE HELPERS
# ============================================================

def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "training_demo"),
        password=os.getenv("DB_PASSWORD"),
        database="training_synthetic_demo",
        charset="utf8mb4",
        use_unicode=True,
        connection_timeout=10,
    )


@contextmanager
def db_cursor():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        yield cursor
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def fetch_one(query: str, params=()):
    with db_cursor() as cursor:
        cursor.execute(query, tuple(params))
        return cursor.fetchone()


def fetch_all(query: str, params=()):
    with db_cursor() as cursor:
        cursor.execute(query, tuple(params))
        return cursor.fetchall()


def append_training_filters(
    query: str,
    params: list,
    *,
    organization_id: Optional[int] = None,
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    if organization_id is not None:
        query += " AND tr.organization_id = %s"
        params.append(organization_id)

    if course_id is not None:
        query += " AND tr.course_id = %s"
        params.append(course_id)

    if status is not None:
        query += " AND tr.status = %s"
        params.append(status.value)

    if start_date is not None:
        query += " AND tr.start_datetime >= %s"
        params.append(datetime.combine(start_date, time.min))

    if end_date is not None:
        next_day = end_date + timedelta(days=1)
        query += " AND tr.start_datetime < %s"
        params.append(datetime.combine(next_day, time.min))

    return query, params


@app.exception_handler(MySQLError)
async def mysql_error_handler(request, exc):
    return JSONResponse(
        status_code=503,
        content={"detail": "Database service is temporarily unavailable"},
    )


# ============================================================
# HEALTH / METADATA
# ============================================================

@app.get("/")
def root():
    return {"message": "Training Analytics API is running", "version": "2.0.0"}


@app.get("/meta")
def get_meta():
    result = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM training_records) AS training_records,
            (SELECT COUNT(*) FROM employees) AS employees,
            (SELECT COUNT(*) FROM courses) AS courses,
            (SELECT COUNT(*) FROM organizations) AS organizations,
            DATE(MIN(start_datetime)) AS min_start_date,
            DATE(MAX(start_datetime)) AS max_start_date
        FROM training_records
        """
    )
    return result


# ============================================================
# LOOKUPS
# ============================================================

@app.get("/courses", response_model=list[CourseResponse])
def get_courses():
    return fetch_all(
        """
        SELECT course_id, course_code, course_name
        FROM courses
        ORDER BY course_name, course_code
        """
    )


@app.get("/organizations", response_model=list[OrganizationResponse])
def get_organizations():
    return fetch_all(
        """
        SELECT organization_id, organization_name
        FROM organizations
        ORDER BY organization_name
        """
    )


@app.get("/employees", response_model=list[EmployeeResponse])
def get_employees(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    return fetch_all(
        """
        SELECT employee_id, employee_code
        FROM employees
        ORDER BY employee_id
        LIMIT %s OFFSET %s
        """,
        (limit, offset),
    )


@app.get("/employees/search", response_model=list[EmployeeResponse])
def search_employees(
    query: str = Query(..., min_length=1),
    limit: int = Query(30, ge=1, le=100),
):
    return fetch_all(
        """
        SELECT employee_id, employee_code
        FROM employees
        WHERE employee_code LIKE %s
        ORDER BY employee_code
        LIMIT %s
        """,
        (f"%{query.strip()}%", limit),
    )


# ============================================================
# OVERVIEW
# ============================================================

@app.get("/kpis", response_model=KPIResponse)
def get_kpis(
    organization_id: Optional[int] = None,
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = """
        SELECT
            COUNT(*) AS total_trainings,
            SUM(CASE WHEN tr.status = 'Tamamlandı' THEN 1 ELSE 0 END) AS completed,
            SUM(CASE WHEN tr.status = 'Devam ediyor' THEN 1 ELSE 0 END) AS ongoing,
            SUM(CASE WHEN tr.status = 'Başlamadı' THEN 1 ELSE 0 END) AS not_started,
            COUNT(DISTINCT tr.employee_id) AS employees
        FROM training_records tr
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        organization_id=organization_id,
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    result = fetch_one(query, params)

    total = int(result["total_trainings"] or 0)
    completed = int(result["completed"] or 0)
    ongoing = int(result["ongoing"] or 0)
    not_started = int(result["not_started"] or 0)
    employees = int(result["employees"] or 0)

    return {
        "total_trainings": total,
        "completed": completed,
        "ongoing": ongoing,
        "not_started": not_started,
        "employees": employees,
        "completion_rate": round(100.0 * completed / total, 2) if total else 0.0,
    }


@app.get("/overview/status-distribution")
def get_status_distribution(
    organization_id: Optional[int] = None,
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = """
        SELECT tr.status, COUNT(*) AS records
        FROM training_records tr
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        organization_id=organization_id,
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    query += " GROUP BY tr.status ORDER BY records DESC"
    return fetch_all(query, params)


@app.get("/overview/monthly-activity")
def get_monthly_activity(
    organization_id: Optional[int] = None,
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = """
        SELECT
            DATE_FORMAT(tr.start_datetime, '%Y-%m') AS training_month,
            COUNT(*) AS records
        FROM training_records tr
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        organization_id=organization_id,
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    query += """
        GROUP BY DATE_FORMAT(tr.start_datetime, '%Y-%m')
        ORDER BY training_month
    """
    return fetch_all(query, params)


# ============================================================
# COURSE / ORGANIZATION SUMMARIES
# ============================================================

@app.get("/courses/summary")
def get_course_summary(
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = """
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS training_records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started,
            ROUND(
                100.0 * SUM(tr.status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        organization_id=organization_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    query += """
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY training_records DESC
    """
    return fetch_all(query, params)


@app.get("/organizations/summary")
def get_organization_summary(
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = """
        SELECT
            o.organization_name,
            COUNT(*) AS training_records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            COUNT(DISTINCT tr.course_id) AS courses,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started,
            ROUND(
                100.0 * SUM(tr.status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate
        FROM training_records tr
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    query += """
        GROUP BY o.organization_id, o.organization_name
        ORDER BY training_records DESC
    """
    return fetch_all(query, params)


# ============================================================
# EMPLOYEE EXPLORER
# ============================================================

@app.get("/employees/{employee_id}/profile")
def get_employee_profile(employee_id: int):
    employee = fetch_one(
        """
        SELECT employee_id, employee_code
        FROM employees
        WHERE employee_id = %s
        """,
        (employee_id,),
    )
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    summary = fetch_one(
        """
        SELECT
            COUNT(*) AS total_records,
            COUNT(DISTINCT course_id) AS distinct_courses,
            COUNT(DISTINCT organization_id) AS organizations_seen,
            SUM(status = 'Tamamlandı') AS completed,
            SUM(status = 'Devam ediyor') AS ongoing,
            SUM(status = 'Başlamadı') AS not_started,
            ROUND(
                100.0 * SUM(status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate,
            MIN(start_datetime) AS first_record,
            MAX(start_datetime) AS latest_record
        FROM training_records
        WHERE employee_id = %s
        """,
        (employee_id,),
    )

    repeated_summary = fetch_one(
        """
        SELECT COUNT(*) AS repeated_groups
        FROM (
            SELECT course_id
            FROM training_records
            WHERE employee_id = %s
            GROUP BY course_id
            HAVING COUNT(*) > 1
        ) x
        """,
        (employee_id,),
    )

    history = fetch_all(
        """
        SELECT
            tr.record_id,
            c.course_code,
            c.course_name,
            o.organization_name,
            tr.start_datetime,
            tr.end_datetime,
            tr.status
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE tr.employee_id = %s
        ORDER BY tr.start_datetime DESC
        """,
        (employee_id,),
    )

    organizations = fetch_all(
        """
        SELECT
            o.organization_name,
            COUNT(*) AS training_records,
            MIN(tr.start_datetime) AS first_record,
            MAX(tr.start_datetime) AS latest_record
        FROM training_records tr
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE tr.employee_id = %s
        GROUP BY o.organization_id, o.organization_name
        ORDER BY latest_record DESC
        """,
        (employee_id,),
    )

    repeated_courses = fetch_all(
        """
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS times_recorded,
            MIN(tr.start_datetime) AS first_record,
            MAX(tr.start_datetime) AS latest_record
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE tr.employee_id = %s
        GROUP BY tr.course_id, c.course_code, c.course_name
        HAVING COUNT(*) > 1
        ORDER BY times_recorded DESC, latest_record DESC
        """,
        (employee_id,),
    )

    return {
        "employee": employee,
        "summary": summary,
        "repeated_groups": int(repeated_summary["repeated_groups"] or 0),
        "organizations": organizations,
        "repeated_courses": repeated_courses,
        "history": history,
    }


@app.get(
    "/employees/{employee_id}/trainings",
    response_model=list[EmployeeTrainingResponse],
)
def get_employee_trainings(
    employee_id: int,
    limit: int = Query(50, ge=1, le=500),
):
    employee = fetch_one(
        "SELECT employee_id FROM employees WHERE employee_id = %s",
        (employee_id,),
    )
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    return fetch_all(
        """
        SELECT
            tr.record_id,
            tr.employee_id,
            c.course_code,
            c.course_name,
            o.organization_name,
            tr.start_datetime,
            tr.end_datetime,
            tr.status
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE tr.employee_id = %s
        ORDER BY tr.start_datetime DESC
        LIMIT %s
        """,
        (employee_id, limit),
    )


# ============================================================
# TRAINING RECORDS
# ============================================================

@app.get("/trainings", response_model=list[TrainingResponse])
def get_trainings(
    status: Optional[TrainingStatus] = None,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    query = """
        SELECT
            tr.record_id,
            tr.employee_id,
            e.employee_code,
            tr.course_id,
            c.course_code,
            c.course_name,
            tr.organization_id,
            o.organization_name,
            tr.start_datetime,
            tr.end_datetime,
            tr.status
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE 1 = 1
    """
    query, params = append_training_filters(
        query,
        [],
        organization_id=organization_id,
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )
    query += """
        ORDER BY tr.start_datetime DESC
        LIMIT %s OFFSET %s
    """
    params.extend([limit, offset])
    return fetch_all(query, params)


# ============================================================
# ANALYTICAL REPORT ENDPOINTS
# All SQL used by the Streamlit analytics pages lives here.
# The frontend sends only validated filters/control values.
# ============================================================

def build_report_filter(
    *,
    start_date: date,
    end_date: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    query = "1 = 1"
    params = []
    return append_training_filters(
        query,
        params,
        organization_id=organization_id,
        course_id=course_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )


@app.get("/decision-support/scope")
def decision_support_scope(
    start_date: date,
    end_date: date,
    historical_end: date,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            COUNT(*) AS total_records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            COUNT(DISTINCT tr.course_id) AS courses,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started
        FROM training_records tr
        WHERE {where}
        """,
        params,
    )


@app.get("/decision-support/course-review")
def decision_support_course_review(
    start_date: date,
    end_date: date,
    historical_end: date,
    min_records: int = Query(100, ge=1, le=1000000),
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    params.append(min_records)
    return fetch_all(
        f"""
        SELECT
            c.course_id,
            c.course_code,
            c.course_name,
            COUNT(*) AS total_records,
            COUNT(DISTINCT tr.employee_id) AS employee_reach,
            COUNT(DISTINCT tr.organization_id) AS organization_reach,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY c.course_id, c.course_code, c.course_name
        HAVING COUNT(*) >= %s
        ORDER BY incomplete_records DESC, employee_reach DESC
        """,
        params,
    )


@app.get("/decision-support/recent-changes")
def decision_support_recent_changes(
    recent_start: date,
    recent_end: date,
    previous_start: date,
    previous_end: date,
    organization_id: Optional[int] = None,
):
    org_clause = ""
    recent_params = [recent_start, recent_end]
    previous_params = [previous_start, previous_end]
    if organization_id is not None:
        org_clause = " AND tr.organization_id = %s"
        recent_params.append(organization_id)
        previous_params.append(organization_id)

    return fetch_all(
        f"""
        SELECT
            'Recent' AS period_name,
            c.course_id,
            c.course_code,
            c.course_name,
            COUNT(*) AS records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            SUM(
                CASE WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                     THEN 1 ELSE 0 END
            ) AS incomplete_records
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE tr.start_datetime >= %s
          AND tr.start_datetime < DATE_ADD(%s, INTERVAL 1 DAY)
          {org_clause}
        GROUP BY c.course_id, c.course_code, c.course_name

        UNION ALL

        SELECT
            'Previous' AS period_name,
            c.course_id,
            c.course_code,
            c.course_name,
            COUNT(*) AS records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            SUM(
                CASE WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                     THEN 1 ELSE 0 END
            ) AS incomplete_records
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE tr.start_datetime >= %s
          AND tr.start_datetime < DATE_ADD(%s, INTERVAL 1 DAY)
          {org_clause}
        GROUP BY c.course_id, c.course_code, c.course_name
        """,
        recent_params + previous_params,
    )


@app.get("/decision-support/monthly-activity")
def decision_support_monthly_activity(
    start_date: date,
    end_date: date,
    historical_end: date,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            DATE_FORMAT(tr.start_datetime, '%Y-%m') AS training_month,
            COUNT(*) AS records
        FROM training_records tr
        WHERE {where}
        GROUP BY DATE_FORMAT(tr.start_datetime, '%Y-%m')
        ORDER BY training_month
        """,
        params,
    )


@app.get("/decision-support/peak-contributors")
def decision_support_peak_contributors(
    peak_start: date,
    peak_next_month: date,
    organization_id: Optional[int] = None,
):
    query = """
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS records
        FROM training_records tr
        JOIN courses c ON tr.course_id = c.course_id
        WHERE tr.start_datetime >= %s
          AND tr.start_datetime < %s
    """
    params = [peak_start, peak_next_month]
    if organization_id is not None:
        query += " AND tr.organization_id = %s"
        params.append(organization_id)
    query += """
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY records DESC
        LIMIT 10
    """
    return fetch_all(query, params)


@app.get("/analytics/coverage/course-reach")
def analytics_course_reach(
    start_date: date,
    end_date: date,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS total_records,
            COUNT(DISTINCT tr.employee_id) AS employee_reach,
            COUNT(DISTINCT tr.organization_id) AS organization_reach,
            ROUND(
                100.0 * SUM(tr.status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY employee_reach DESC, total_records DESC
        """,
        params,
    )


@app.get("/analytics/coverage/scope")
def analytics_coverage_scope(
    start_date: date,
    end_date: date,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            COUNT(DISTINCT tr.employee_id) AS employees_in_scope,
            COUNT(DISTINCT tr.organization_id) AS organizations_in_scope
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        WHERE {where}
        """,
        params,
    )


@app.get("/analytics/coverage/organization-breadth")
def analytics_organization_breadth(
    start_date: date,
    end_date: date,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            o.organization_name,
            COUNT(*) AS total_records,
            COUNT(DISTINCT tr.employee_id) AS employee_reach,
            COUNT(DISTINCT tr.course_id) AS course_breadth
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE {where}
        GROUP BY o.organization_id, o.organization_name
        ORDER BY course_breadth DESC, employee_reach DESC
        """,
        params,
    )


@app.get("/analytics/coverage/training-mix")
def analytics_training_mix(
    start_date: date,
    end_date: date,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            o.organization_name,
            c.course_code,
            c.course_name,
            COUNT(*) AS records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE {where}
        GROUP BY
            o.organization_id,
            o.organization_name,
            c.course_id,
            c.course_code,
            c.course_name
        """,
        params,
    )


@app.get("/analytics/repeat/summary")
def analytics_repeat_summary(
    start_date: date,
    end_date: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
    )
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS repeating_employee_groups,
            SUM(x.record_count) AS records_in_repeating_groups,
            ROUND(AVG(x.record_count), 2) AS avg_records_per_group,
            MAX(x.record_count) AS max_times_recorded
        FROM (
            SELECT
                tr.employee_id,
                tr.course_id,
                COUNT(*) AS record_count
            FROM training_records tr
            JOIN employees e ON tr.employee_id = e.employee_id
            WHERE {where}
            GROUP BY tr.employee_id, tr.course_id
            HAVING COUNT(*) > 1
        ) x
        JOIN courses c ON x.course_id = c.course_id
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY repeating_employee_groups DESC, records_in_repeating_groups DESC
        """,
        params,
    )


@app.get("/analytics/repeat/pair-scope")
def analytics_repeat_pair_scope(
    start_date: date,
    end_date: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
    )
    return fetch_all(
        f"""
        SELECT
            COUNT(*) AS employee_course_groups,
            COALESCE(SUM(record_count), 0) AS total_records
        FROM (
            SELECT
                tr.employee_id,
                tr.course_id,
                COUNT(*) AS record_count
            FROM training_records tr
            JOIN employees e ON tr.employee_id = e.employee_id
            WHERE {where}
            GROUP BY tr.employee_id, tr.course_id
        ) g
        """,
        params,
    )


@app.get("/analytics/repeat/cadence")
def analytics_repeat_cadence(
    start_date: date,
    end_date: date,
    min_intervals: int = Query(20, ge=1, le=1000000),
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
    )
    params.append(min_intervals)
    return fetch_all(
        f"""
        WITH ordered_records AS (
            SELECT
                tr.employee_id,
                tr.course_id,
                c.course_code,
                c.course_name,
                tr.start_datetime,
                LAG(tr.start_datetime) OVER (
                    PARTITION BY tr.employee_id, tr.course_id
                    ORDER BY tr.start_datetime, tr.record_id
                ) AS previous_start
            FROM training_records tr
            JOIN employees e ON tr.employee_id = e.employee_id
            JOIN courses c ON tr.course_id = c.course_id
            WHERE {where}
        ),
        gaps AS (
            SELECT
                course_id,
                course_code,
                course_name,
                TIMESTAMPDIFF(DAY, previous_start, start_datetime) AS gap_days
            FROM ordered_records
            WHERE previous_start IS NOT NULL
        )
        SELECT
            course_code,
            course_name,
            COUNT(*) AS repeat_intervals,
            ROUND(AVG(gap_days), 1) AS avg_gap_days,
            MIN(gap_days) AS min_gap_days,
            MAX(gap_days) AS max_gap_days
        FROM gaps
        WHERE gap_days > 0
        GROUP BY course_id, course_code, course_name
        HAVING COUNT(*) >= %s
        ORDER BY repeat_intervals DESC, avg_gap_days DESC
        LIMIT 100
        """,
        params,
    )


@app.get("/analytics/time/monthly")
def analytics_time_monthly(
    start_date: date,
    end_date: date,
    historical_end: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
        status=status,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            DATE_FORMAT(tr.start_datetime, '%Y-%m-01') AS month_start,
            COUNT(*) AS records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            COUNT(DISTINCT tr.course_id) AS courses
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        WHERE {where}
        GROUP BY DATE_FORMAT(tr.start_datetime, '%Y-%m-01')
        ORDER BY month_start
        """,
        params,
    )


@app.get("/analytics/time/course-monthly")
def analytics_time_course_monthly(
    start_date: date,
    end_date: date,
    historical_end: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
        status=status,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            DATE_FORMAT(tr.start_datetime, '%Y-%m-01') AS month_start,
            c.course_code,
            c.course_name,
            COUNT(*) AS records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY
            DATE_FORMAT(tr.start_datetime, '%Y-%m-01'),
            c.course_id,
            c.course_code,
            c.course_name
        ORDER BY month_start
        """,
        params,
    )


@app.get("/analytics/employee-distribution")
def analytics_employee_distribution(
    start_date: date,
    end_date: date,
    course_id: Optional[int] = None,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            e.employee_code,
            COUNT(*) AS training_records,
            COUNT(DISTINCT tr.course_id) AS distinct_courses,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        WHERE {where}
        GROUP BY tr.employee_id, e.employee_code
        ORDER BY training_records DESC
        """,
        params,
    )


@app.get("/analytics/concentration/courses")
def analytics_concentration_courses(
    start_date: date,
    end_date: date,
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY records DESC
        """,
        params,
    )


@app.get("/analytics/concentration/organizations")
def analytics_concentration_organizations(
    start_date: date,
    end_date: date,
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        status=status,
    )
    return fetch_all(
        f"""
        SELECT
            o.organization_name,
            COUNT(*) AS records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE {where}
        GROUP BY o.organization_id, o.organization_name
        ORDER BY records DESC
        """,
        params,
    )


@app.get("/analytics/comparison/courses")
def analytics_compare_courses(
    start_date: date,
    end_date: date,
    selected_ids: list[int] = Query(...),
    organization_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    if not selected_ids:
        return []
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
        status=status,
    )
    placeholders = ", ".join(["%s"] * len(selected_ids))
    params.extend(selected_ids)
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS training_records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            COUNT(DISTINCT tr.organization_id) AS organizations,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started,
            ROUND(
                100.0 * SUM(tr.status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
          AND tr.course_id IN ({placeholders})
        GROUP BY c.course_id, c.course_code, c.course_name
        ORDER BY training_records DESC
        """,
        params,
    )


@app.get("/analytics/comparison/organizations")
def analytics_compare_organizations(
    start_date: date,
    end_date: date,
    selected_ids: list[int] = Query(...),
    course_id: Optional[int] = None,
    status: Optional[TrainingStatus] = None,
):
    if not selected_ids:
        return []
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        course_id=course_id,
        status=status,
    )
    placeholders = ", ".join(["%s"] * len(selected_ids))
    params.extend(selected_ids)
    return fetch_all(
        f"""
        SELECT
            o.organization_name,
            COUNT(*) AS training_records,
            COUNT(DISTINCT tr.employee_id) AS employees,
            COUNT(DISTINCT tr.course_id) AS courses,
            SUM(tr.status = 'Tamamlandı') AS completed,
            SUM(tr.status = 'Devam ediyor') AS ongoing,
            SUM(tr.status = 'Başlamadı') AS not_started,
            ROUND(
                100.0 * SUM(tr.status = 'Tamamlandı')
                / NULLIF(COUNT(*), 0),
                2
            ) AS completion_rate
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE {where}
          AND tr.organization_id IN ({placeholders})
        GROUP BY o.organization_id, o.organization_name
        ORDER BY training_records DESC
        """,
        params,
    )


@app.get("/analytics/course-review/baseline")
def analytics_course_review_baseline(
    start_date: date,
    end_date: date,
    historical_end: date,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            COUNT(*) AS total_records,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        WHERE {where}
        """,
        params,
    )


@app.get("/analytics/course-review/courses")
def analytics_course_review_courses(
    start_date: date,
    end_date: date,
    historical_end: date,
    min_records: int = Query(100, ge=1, le=1000000),
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.extend([historical_end, min_records])
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS total_records,
            COUNT(DISTINCT tr.employee_id) AS employee_reach,
            COUNT(DISTINCT tr.organization_id) AS organization_reach,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records,
            ROUND(
                100.0 * SUM(
                    CASE
                        WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                        THEN 1 ELSE 0
                    END
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS incomplete_share
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY c.course_id, c.course_code, c.course_name
        HAVING COUNT(*) >= %s
        ORDER BY incomplete_records DESC, employee_reach DESC
        """,
        params,
    )


@app.get("/data-integrity/quality")
def data_integrity_quality():
    return fetch_all(
        """
        SELECT
            COUNT(*) AS records,
            COUNT(DISTINCT source_row_number) AS unique_source_rows,
            COUNT(*) - COUNT(DISTINCT source_row_number)
                AS duplicate_source_row_ids,
            SUM(
                CASE
                    WHEN status NOT IN
                        ('Tamamlandı', 'Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS unexpected_statuses,
            SUM(
                CASE WHEN end_datetime < start_datetime
                     THEN 1 ELSE 0 END
            ) AS end_before_start,
            SUM(
                CASE
                    WHEN employee_id IS NULL
                      OR course_id IS NULL
                      OR organization_id IS NULL
                      OR start_datetime IS NULL
                      OR end_datetime IS NULL
                      OR status IS NULL
                      OR source_row_number IS NULL
                    THEN 1 ELSE 0
                END
            ) AS missing_required_values,
            SUM(status = 'Tamamlandı') AS completed_records,
            SUM(status = 'Devam ediyor') AS ongoing_records,
            SUM(status = 'Başlamadı') AS not_started_records
        FROM training_records
        """
    )


@app.get("/data-integrity/unmapped")
def data_integrity_unmapped():
    return fetch_all(
        """
        SELECT COUNT(*) AS unmapped_dimension_records
        FROM training_records tr
        LEFT JOIN employees e ON tr.employee_id = e.employee_id
        LEFT JOIN courses c ON tr.course_id = c.course_id
        LEFT JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE e.employee_id IS NULL
           OR c.course_id IS NULL
           OR o.organization_id IS NULL
        """
    )


@app.get("/data-integrity/ambiguous-course-codes")
def data_integrity_ambiguous_course_codes():
    return fetch_all(
        """
        SELECT
            course_code,
            COUNT(*) AS mapped_courses
        FROM courses
        GROUP BY course_code
        HAVING COUNT(*) > 1
        ORDER BY mapped_courses DESC, course_code
        """
    )


@app.get("/incomplete/baseline")
def incomplete_baseline(
    start_date: date,
    end_date: date,
    historical_end: date,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.append(historical_end)
    return fetch_all(
        f"""
        SELECT
            COUNT(*) AS total_records,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        WHERE {where}
        """,
        params,
    )


@app.get("/incomplete/age")
def incomplete_age(
    start_date: date,
    end_date: date,
    reference_date: date,
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    query_params = [reference_date] + params + [reference_date]
    return fetch_all(
        f"""
        SELECT
            CASE
                WHEN DATEDIFF(ref.reference_date, DATE(tr.start_datetime)) <= 7
                    THEN 'Last 7 days'
                WHEN DATEDIFF(ref.reference_date, DATE(tr.start_datetime)) <= 30
                    THEN '8–30 days'
                WHEN DATEDIFF(ref.reference_date, DATE(tr.start_datetime)) <= 90
                    THEN '31–90 days'
                ELSE 'More than 90 days'
            END AS record_age,
            COUNT(*) AS incomplete_records
        FROM training_records tr
        CROSS JOIN (SELECT %s AS reference_date) ref
        WHERE {where}
          AND tr.status IN ('Devam ediyor', 'Başlamadı')
          AND DATE(tr.start_datetime) <= %s
        GROUP BY record_age
        """,
        query_params,
    )


@app.get("/incomplete/courses")
def incomplete_courses(
    start_date: date,
    end_date: date,
    historical_end: date,
    min_records: int = Query(100, ge=1, le=1000000),
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.extend([historical_end, min_records])
    return fetch_all(
        f"""
        SELECT
            c.course_code,
            c.course_name,
            COUNT(*) AS total_records,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN courses c ON tr.course_id = c.course_id
        WHERE {where}
        GROUP BY c.course_id, c.course_code, c.course_name
        HAVING COUNT(*) >= %s
        ORDER BY incomplete_records DESC, total_records DESC
        """,
        params,
    )


@app.get("/incomplete/organizations")
def incomplete_organizations(
    start_date: date,
    end_date: date,
    historical_end: date,
    min_records: int = Query(100, ge=1, le=1000000),
    organization_id: Optional[int] = None,
):
    where, params = build_report_filter(
        start_date=start_date,
        end_date=end_date,
        organization_id=organization_id,
    )
    where += " AND DATE(tr.start_datetime) <= %s"
    params.extend([historical_end, min_records])
    return fetch_all(
        f"""
        SELECT
            o.organization_name,
            COUNT(*) AS total_records,
            SUM(
                CASE
                    WHEN tr.status IN ('Devam ediyor', 'Başlamadı')
                    THEN 1 ELSE 0
                END
            ) AS incomplete_records
        FROM training_records tr
        JOIN employees e ON tr.employee_id = e.employee_id
        JOIN organizations o ON tr.organization_id = o.organization_id
        WHERE {where}
        GROUP BY o.organization_id, o.organization_name
        HAVING COUNT(*) >= %s
        ORDER BY incomplete_records DESC, total_records DESC
        """,
        params,
    )
