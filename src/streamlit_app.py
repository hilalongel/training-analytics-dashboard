import os
from dataclasses import dataclass
from datetime import date, timedelta

import altair as alt
import pandas as pd
import requests
import streamlit as st


# ============================================================
# Demo Training Monitoring - Final Evidence-Based Analytics Version
# ============================================================

st.set_page_config(
    page_title="Demo Training Monitoring",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.5rem;
            max-width: 1500px;
        }
        [data-testid="stMetric"] {
            background: rgba(255,255,255,0.035);
            border: 1px solid rgba(255,255,255,0.09);
            border-radius: 13px;
            padding: 13px 15px;
        }
        div[data-testid="stDataFrame"] {
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 11px;
            overflow: hidden;
        }
        .summary-strip {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
            margin: .7rem 0 1.1rem 0;
        }
        .summary-card {
            border: 1px solid rgba(255,255,255,.10);
            background: rgba(255,255,255,.035);
            border-radius: 12px;
            padding: 10px 14px;
        }
        .summary-label {
            opacity: .64;
            font-size: .75rem;
        }
        .summary-value {
            font-size: 1.12rem;
            font-weight: 650;
        }
        @media (max-width: 900px) {
            .summary-strip { grid-template-columns: repeat(2, 1fr); }
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# FASTAPI CLIENT
# All application data access goes through the FastAPI backend.
# ============================================================

API_BASE_URL = os.getenv("TRAINING_DEMO_API_URL", "http://127.0.0.1:8000").rstrip("/")


@st.cache_data(ttl=300, show_spinner=False)
def api_get(path, params=None):
    response = requests.get(
        f"{API_BASE_URL}{path}",
        params=params or {},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def safe_api_json(path, params=None, message="API request failed."):
    try:
        return api_get(path, params or {})
    except requests.RequestException as exc:
        st.error(
            f"{message}\n\n"
            f"Make sure FastAPI is running at {API_BASE_URL}.\n\n{exc}"
        )
        return None


def safe_api_dataframe(path, params=None, message="API request failed."):
    payload = safe_api_json(path, params=params, message=message)
    if payload is None:
        return pd.DataFrame()
    return pd.DataFrame(payload)


# ============================================================
# LOOKUPS — CACHED
# ============================================================

@st.cache_data(ttl=900, show_spinner=False)
def get_lookup_data():
    courses = safe_api_dataframe(
        "/courses",
        message="Could not load course lookup data from the API.",
    )
    organizations = safe_api_dataframe(
        "/organizations",
        message="Could not load organization lookup data from the API.",
    )
    meta = safe_api_json(
        "/meta",
        message="Could not load dataset metadata from the API.",
    )

    if courses.empty or organizations.empty or meta is None:
        st.stop()

    date_bounds = pd.DataFrame(
        [
            {
                "min_date": meta["min_start_date"],
                "max_date": meta["max_start_date"],
            }
        ]
    )
    summary = pd.DataFrame(
        [
            {
                "training_records": meta["training_records"],
                "employees": meta["employees"],
                "courses": meta["courses"],
                "organizations": meta["organizations"],
            }
        ]
    )
    return courses, organizations, date_bounds, summary


courses_df, organizations_df, date_bounds_df, summary_df = get_lookup_data()

min_date = pd.to_datetime(date_bounds_df.iloc[0]["min_date"]).date()
max_date = pd.to_datetime(date_bounds_df.iloc[0]["max_date"]).date()
summary = summary_df.iloc[0]


# ============================================================
# HEADER
# ============================================================

st.caption("Portfolio demo • Synthetic data only")
st.title("Employee Training Monitoring & Analytics")
st.caption(
    "Search, investigate, validate and analyze synthetic "
    "training records through one consolidated interface."
)

st.caption("Dataset totals (unfiltered)")

st.markdown(
    f"""
    <div class="summary-strip">
        <div class="summary-card">
            <div class="summary-label">TRAINING RECORDS</div>
            <div class="summary-value">{int(summary['training_records']):,}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">EMPLOYEES</div>
            <div class="summary-value">{int(summary['employees']):,}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">COURSES</div>
            <div class="summary-value">{int(summary['courses']):,}</div>
        </div>
        <div class="summary-card">
            <div class="summary-label">RECORDED ORGANIZATIONS</div>
            <div class="summary-value">{int(summary['organizations']):,}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# PAGE NAVIGATION
# IMPORTANT: only the selected page's code runs.
# ============================================================

PAGES = [
    "Overview",
    "Decision Support",
    "Employee Explorer",
    "Courses",
    "Organizations",
    "Analytics Lab",
    "Data Integrity",
    "Incomplete Patterns",
]

page = st.radio(
    "View",
    PAGES,
    horizontal=True,
    label_visibility="collapsed",
    key="nav_page",
)


# ============================================================
# FILTER STATE
# Page-specific filters reduce ambiguity: controls are only shown
# where they actually affect the selected analysis.
# ============================================================

course_options = {
    f"{row.course_name} ({row.course_code})": int(row.course_id)
    for row in courses_df.itertuples()
}

organization_options = {
    row.organization_name: int(row.organization_id)
    for row in organizations_df.itertuples()
}

defaults = {
    "f_employee": "",
    "f_course": "All",
    "f_org": "All",
    "f_status": "All",
    "f_date_from": min_date,
    "f_date_to": max_date,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# Clean obsolete widget state from earlier prototype versions so hot-reloading
# the revised app does not leave invalid selections behind.
for obsolete_key in [
    "mix_metric",
    "cohort_min_participants",
    "audit_type_loaded",
    "audit_summary",
    "loaded_sessions",
    "loaded_cohorts",
    "cohort_loaded_mode",
    "cohort_loaded_min",
    "cohort_grouping",
    "cohort_min_employees",
    "inspect_cohort",
    "trend_exclude_future",
]:
    st.session_state.pop(obsolete_key, None)


STALE_RESULT_KEYS = [
    "training_mix_df",
    "repeat_cadence_df",
    "repeat_cadence_min",
]


def clear_analysis_state():
    """Remove query results that should not survive a filter reset/change."""
    for key in STALE_RESULT_KEYS:
        st.session_state.pop(key, None)


def goto_page(target_page, **extra_state):
    """Callback-safe cross-page navigation.

    Use this as an st.button(on_click=...) callback. The callback runs before
    widgets are recreated on the next rerun, so the keyed page radio can be
    updated safely while preserving the separate filter state.
    """
    st.session_state["nav_page"] = target_page
    for key, value in extra_state.items():
        st.session_state[key] = value
        if key == "advanced_analysis_mode" and value in ANALYTICS_OPTIONS:
            st.session_state[ANALYTICS_MODE_PERSIST_KEY] = value


ANALYTICS_OPTIONS = [
    "Coverage & Mix",
    "Repeat Patterns",
    "Time Patterns",
    "Employee Distribution",
    "Concentration",
    "Course Review",
    "Comparison Lab",
]

# Keep the selected Analytics Lab mode in a non-widget shadow key.
# Apply/Reset can call st.rerun from the sidebar before the main-page radio
# is rendered; Streamlit may then clean up the radio widget state. The shadow
# value survives that early rerun and restores the correct mode.
ANALYTICS_MODE_PERSIST_KEY = "_analytics_mode_persisted"

if st.session_state.get(ANALYTICS_MODE_PERSIST_KEY) not in ANALYTICS_OPTIONS:
    existing_mode = st.session_state.get("advanced_analysis_mode")
    st.session_state[ANALYTICS_MODE_PERSIST_KEY] = (
        existing_mode if existing_mode in ANALYTICS_OPTIONS else ANALYTICS_OPTIONS[0]
    )

if st.session_state.get("advanced_analysis_mode") not in ANALYTICS_OPTIONS:
    st.session_state["advanced_analysis_mode"] = st.session_state[
        ANALYTICS_MODE_PERSIST_KEY
    ]


def sync_analytics_mode():
    """Persist the Analytics Lab radio selection outside widget-owned state."""
    selected = st.session_state.get("advanced_analysis_mode")
    if selected in ANALYTICS_OPTIONS:
        st.session_state[ANALYTICS_MODE_PERSIST_KEY] = selected


if st.session_state.get("concentration_dimension") not in {"Courses", "Organizations"}:
    st.session_state["concentration_dimension"] = "Courses"
if st.session_state.get("compare_type") not in {"Courses", "Organizations"}:
    st.session_state["compare_type"] = "Courses"


def filter_visibility():
    show_employee = page == "Employee Explorer"
    show_course = False
    show_org = False
    show_status = False
    show_date = page not in {"Employee Explorer", "Data Integrity"}

    if page == "Overview":
        show_course = show_org = show_status = True
    elif page == "Decision Support":
        show_org = True
    elif page == "Courses":
        show_org = show_status = True
    elif page == "Organizations":
        show_course = show_status = True
    elif page == "Incomplete Patterns":
        show_org = True
    elif page == "Analytics Lab":
        mode = st.session_state[ANALYTICS_MODE_PERSIST_KEY]
        if mode == "Coverage & Mix":
            show_org = show_status = True
        elif mode == "Repeat Patterns":
            show_course = show_org = True
        elif mode == "Time Patterns":
            show_course = show_org = show_status = True
        elif mode == "Employee Distribution":
            show_course = show_org = show_status = True
        elif mode == "Concentration":
            show_status = True
            if st.session_state["concentration_dimension"] == "Courses":
                show_org = True
            else:
                show_course = True
        elif mode == "Course Review":
            show_org = True
        elif mode == "Comparison Lab":
            show_status = True
            if st.session_state["compare_type"] == "Courses":
                show_org = True
            else:
                show_course = True

    return show_employee, show_course, show_org, show_status, show_date


(
    show_employee_filter,
    show_course_filter,
    show_org_filter,
    show_status_filter,
    show_date_filter,
) = filter_visibility()


with st.sidebar:
    if page == "Data Integrity":
        st.header("Data Integrity")
        st.caption("Checks use the complete loaded dataset.")

    elif page == "Employee Explorer":
        st.header("Find Employee")
        st.caption("Search by synthetic employee code.")

        if "ui_employee" not in st.session_state:
            st.session_state["ui_employee"] = st.session_state["f_employee"]

        with st.form("employee_filter_form"):
            input_employee = st.text_input(
                "Employee code",
                placeholder="Enter synthetic employee code",
                key="ui_employee",
            )
            apply_filters = st.form_submit_button(
                "Open Employee", use_container_width=True
            )

        if apply_filters:
            st.session_state["f_employee"] = input_employee.strip()
            clear_analysis_state()
            api_get.clear()

        def clear_employee_search():
            st.session_state["f_employee"] = ""
            st.session_state["ui_employee"] = ""
            clear_analysis_state()
            api_get.clear()

        st.button(
            "Clear Employee Search",
            use_container_width=True,
            on_click=clear_employee_search,
        )

    else:
        st.header("Explore Records")

        # Keep the visible sidebar controls separate from the applied filter
        # values. This ensures Reset updates both the calculations and the UI.
        sidebar_widget_defaults = {
            "ui_course": st.session_state["f_course"],
            "ui_org": st.session_state["f_org"],
            "ui_status": st.session_state["f_status"],
            "ui_date_from": st.session_state["f_date_from"],
            "ui_date_to": st.session_state["f_date_to"],
        }
        for widget_key, widget_value in sidebar_widget_defaults.items():
            if widget_key not in st.session_state:
                st.session_state[widget_key] = widget_value

        with st.form(f"filters_{page.replace(' ', '_')}"):
            if show_course_filter:
                course_labels = ["All"] + list(course_options.keys())
                if st.session_state["ui_course"] not in course_labels:
                    st.session_state["ui_course"] = st.session_state["f_course"]
                input_course = st.selectbox(
                    "Course",
                    course_labels,
                    key="ui_course",
                )
            else:
                input_course = st.session_state["f_course"]

            if show_org_filter:
                org_labels = ["All"] + list(organization_options.keys())
                if st.session_state["ui_org"] not in org_labels:
                    st.session_state["ui_org"] = st.session_state["f_org"]
                input_org = st.selectbox(
                    "Organization",
                    org_labels,
                    key="ui_org",
                )
            else:
                input_org = st.session_state["f_org"]

            if show_status_filter:
                statuses = ["All", "Tamamlandı", "Devam ediyor", "Başlamadı"]
                if st.session_state["ui_status"] not in statuses:
                    st.session_state["ui_status"] = st.session_state["f_status"]
                input_status = st.selectbox(
                    "Status",
                    statuses,
                    key="ui_status",
                )
            else:
                input_status = st.session_state["f_status"]

            if show_date_filter:
                input_date_from = st.date_input(
                    "Start date from",
                    min_value=min_date,
                    max_value=max_date,
                    key="ui_date_from",
                )
                input_date_to = st.date_input(
                    "Start date to",
                    min_value=min_date,
                    max_value=max_date,
                    key="ui_date_to",
                )
            else:
                input_date_from = st.session_state["f_date_from"]
                input_date_to = st.session_state["f_date_to"]

            apply_filters = st.form_submit_button(
                "Apply Filters", use_container_width=True
            )

        if apply_filters:
            if show_course_filter:
                st.session_state["f_course"] = input_course
            if show_org_filter:
                st.session_state["f_org"] = input_org
            if show_status_filter:
                st.session_state["f_status"] = input_status

            if show_date_filter and input_date_from > input_date_to:
                st.error("Start date from cannot be after Start date to.")
            else:
                if show_date_filter:
                    st.session_state["f_date_from"] = input_date_from
                    st.session_state["f_date_to"] = input_date_to
                clear_analysis_state()
                api_get.clear()
                # Form submission already causes a full Streamlit rerun.
                # Do not trigger a second rerun from the sidebar, because it can
                # interrupt the script before the selected Analytics Lab content
                # is rendered.

        def reset_record_filters():
            """Reset applied filters and visible controls without changing navigation."""
            for key, value in defaults.items():
                st.session_state[key] = value

            # Reset the actual widgets too, not only the applied values.
            st.session_state["ui_course"] = defaults["f_course"]
            st.session_state["ui_org"] = defaults["f_org"]
            st.session_state["ui_status"] = defaults["f_status"]
            st.session_state["ui_date_from"] = defaults["f_date_from"]
            st.session_state["ui_date_to"] = defaults["f_date_to"]

            clear_analysis_state()
            api_get.clear()

        st.button(
            "Reset Filters",
            use_container_width=True,
            on_click=reset_record_filters,
        )


employee_search = st.session_state["f_employee"] if show_employee_filter else ""
selected_course_label = st.session_state["f_course"] if show_course_filter else "All"
selected_org_label = st.session_state["f_org"] if show_org_filter else "All"
selected_status = st.session_state["f_status"] if show_status_filter else "All"
date_from = st.session_state["f_date_from"]
date_to = st.session_state["f_date_to"]
show_completion = selected_status == "All"


def format_scope_date(value):
    return pd.Timestamp(value).strftime("%d %b %Y")


def render_analysis_window(extra_note=None):
    scope_text = (
        f"Analysis window: **{format_scope_date(date_from)} – "
        f"{format_scope_date(date_to)}**"
    )
    if extra_note:
        scope_text += f" • {extra_note}"
    st.caption(scope_text)


def render_active_filters():
    parts = []
    if selected_course_label != "All":
        parts.append(f"Course: {selected_course_label}")
    if selected_org_label != "All":
        parts.append(f"Organization: {selected_org_label}")
    if selected_status != "All":
        status_label = {
            "Tamamlandı": "Completed",
            "Devam ediyor": "Ongoing",
            "Başlamadı": "Not Started",
        }.get(selected_status, selected_status)
        parts.append(f"Status: {status_label}")
    if parts:
        st.caption("Active filters: **" + " • ".join(parts) + "**")


COMPLETION_CAUTION_NOTE = (
    "Most demo records are completed, so small differences in completion "
    "rate may not be very meaningful on their own."
)
COMPLETION_CAUTION_HELP = COMPLETION_CAUTION_NOTE


def completion_caution(style="note"):
    return COMPLETION_CAUTION_HELP if style == "help" else COMPLETION_CAUTION_NOTE


def build_api_filter_params(
    include_status=True,
    include_course=True,
    include_org=True,
):
    api_params = {
        "start_date": date_from.isoformat(),
        "end_date": date_to.isoformat(),
    }

    if include_course and selected_course_label != "All":
        api_params["course_id"] = course_options[selected_course_label]

    if include_org and selected_org_label != "All":
        api_params["organization_id"] = organization_options[selected_org_label]

    if include_status and selected_status != "All":
        api_params["status"] = selected_status

    return api_params


# ============================================================
# SHARED FILTER CONTEXT
# Bundles the filter-derived SQL fragments/selections used by
# Decision Support and Analytics Lab. Built once per rerun from the
# exact build_filters() calls above -- a pure extraction, no new
# filters, thresholds or behavior.
# ============================================================

@dataclass(frozen=True)
class FilterContext:
    selected_course_label: str
    selected_org_label: str
    selected_status: str
    date_from: date
    date_to: date
    show_completion: bool
    course_options: dict
    organization_options: dict


ctx = FilterContext(
    selected_course_label=selected_course_label,
    selected_org_label=selected_org_label,
    selected_status=selected_status,
    date_from=date_from,
    date_to=date_to,
    show_completion=show_completion,
    course_options=course_options,
    organization_options=organization_options,
)



def render_decision_support(ctx):
    selected_org_label = ctx.selected_org_label
    date_from = ctx.date_from
    date_to = ctx.date_to

    st.subheader("Decision Support")
    render_active_filters()
    render_analysis_window()
    st.caption(
        "This page uses rule-based calculations to highlight training patterns "
        "that may be useful for further review."
    )

    effective_hist_end = min(date_to, date.today())
    # ========================================================
    # COURSE REVIEW
    # ========================================================
    st.markdown("### Course Review")
    st.caption("Incomplete = Ongoing + Not Started.")

    min_review_records = st.slider(
        "Minimum records per course for the review shortlist",
        min_value=25,
        max_value=1000,
        value=100,
        step=25,
        key="decision_support_min_records",
    )

    scope_df = safe_api_dataframe(
            "/decision-support/scope",
            params={
                **build_api_filter_params(include_status=False, include_course=False),
                "historical_end": effective_hist_end.isoformat(),
            },
            message="Could not load decision-support scope from the API.",
        )

    course_review_df = safe_api_dataframe(
            "/decision-support/course-review",
            params={
                **build_api_filter_params(include_status=False, include_course=False),
                "historical_end": effective_hist_end.isoformat(),
                "min_records": min_review_records,
            },
            message="Could not load decision-support course review from the API.",
        )

    if scope_df.empty:
        st.info("No training records found for the selected scope.")
        return

    scope = scope_df.iloc[0]
    historical_records = int(scope["total_records"] or 0)
    completed = int(scope["completed"] or 0)
    ongoing = int(scope["ongoing"] or 0)
    not_started = int(scope["not_started"] or 0)
    incomplete = ongoing + not_started
    incomplete_share = (
        100.0 * incomplete / historical_records if historical_records else 0.0
    )

    review_candidates = pd.DataFrame()
    median_reach = 0.0
    highest_incomplete_course = None
    if not course_review_df.empty:
        for col in [
            "total_records",
            "employee_reach",
            "organization_reach",
            "incomplete_records",
        ]:
            course_review_df[col] = pd.to_numeric(course_review_df[col])

        course_review_df["incomplete_share"] = (
            100.0
            * course_review_df["incomplete_records"]
            / course_review_df["total_records"]
        ).round(2)
        course_review_df["vs_baseline_pp"] = (
            course_review_df["incomplete_share"] - incomplete_share
        ).round(2)
        median_reach = float(course_review_df["employee_reach"].median())
        course_review_df["review_candidate"] = (
            (course_review_df["employee_reach"] >= median_reach)
            & (course_review_df["incomplete_share"] > incomplete_share)
        )
        review_candidates = course_review_df[
            course_review_df["review_candidate"]
        ].sort_values(
            ["incomplete_records", "employee_reach", "incomplete_share"],
            ascending=[False, False, False],
        )
        highest_incomplete_course = course_review_df.sort_values(
            ["incomplete_records", "employee_reach"],
            ascending=[False, False],
        ).iloc[0]

    c1, c2, c3 = st.columns(3)
    c1.metric("Historical Records", f"{historical_records:,}")
    c2.metric(
        "Incomplete Records / Share",
        f"{incomplete:,} / {incomplete_share:.2f}%",
    )
    c3.metric("Courses Meeting Review Criteria", f"{len(review_candidates):,}")

    if review_candidates.empty:
        st.info("No courses meet the current course-review rule.")
    else:
        st.markdown("#### Course Review Shortlist")
        shortlist_display = review_candidates.head(15)[
            [
                "course_code",
                "course_name",
                "total_records",
                "employee_reach",
                "organization_reach",
                "incomplete_records",
                "incomplete_share",
                "vs_baseline_pp",
            ]
        ].rename(
            columns={
                "course_code": "Course Code",
                "course_name": "Course",
                "total_records": "Training Records",
                "employee_reach": "Distinct Employees",
                "organization_reach": "Recorded Organizations",
                "incomplete_records": "Incomplete Records",
                "incomplete_share": "Incomplete Share (%)",
                "vs_baseline_pp": "Difference from Overall (pp)",
            }
        )
        st.dataframe(shortlist_display, use_container_width=True, hide_index=True)
        st.download_button(
            "Download course review shortlist",
            data=shortlist_display.to_csv(index=False).encode("utf-8-sig"),
            file_name="decision_support_course_review.csv",
            mime="text/csv",
            key="download_decision_support_course_review",
        )

    if highest_incomplete_course is not None:
        h = highest_incomplete_course
        st.markdown("#### Highest Incomplete Volume Among Eligible Courses")
        st.info(
            f"**{h['course_name']} ({h['course_code']})** has "
            f"{int(h['incomplete_records']):,} incomplete records out of "
            f"{int(h['total_records']):,} records "
            f"({float(h['incomplete_share']):.2f}%) and reaches "
            f"{int(h['employee_reach']):,} employees."
        )

    with st.expander("How courses are selected for review"):
        st.write(
            f"A course must have at least {min_review_records:,} records, employee "
            f"reach at or above the median among eligible courses "
            f"({median_reach:,.0f}), and an incomplete share above the overall "
            f"historical incomplete share ({incomplete_share:.2f}%)."
        )

    # ========================================================
    # RECENT CHANGES
    # ========================================================
    st.markdown("### Recent Changes")
    rc1, rc2 = st.columns(2)
    comparison_months = rc1.selectbox(
        "Complete calendar months per period",
        options=[1, 3, 6, 12],
        index=1,
        format_func=lambda n: f"{n} month" if n == 1 else f"{n} months",
        key="decision_support_comparison_months",
    )
    recent_min_records = rc2.slider(
        "Minimum records per course in each period",
        min_value=20,
        max_value=500,
        value=50,
        step=10,
        key="decision_support_change_min_records",
    )

    effective_end_ts = pd.Timestamp(effective_hist_end)
    effective_month_end = (effective_end_ts + pd.offsets.MonthEnd(0)).date()
    if effective_hist_end == effective_month_end:
        recent_end = effective_hist_end
    else:
        recent_end = (
            effective_end_ts.replace(day=1) - pd.Timedelta(days=1)
        ).date()

    recent_end_ts = pd.Timestamp(recent_end)
    recent_start = (
        recent_end_ts.replace(day=1)
        - pd.DateOffset(months=comparison_months - 1)
    ).date()
    previous_end = (pd.Timestamp(recent_start) - pd.Timedelta(days=1)).date()
    previous_start = (
        pd.Timestamp(previous_end).replace(day=1)
        - pd.DateOffset(months=comparison_months - 1)
    ).date()

    enough_history_for_change = (
        date_from <= previous_start
        and previous_start <= previous_end
        and recent_start <= recent_end
    )

    if not enough_history_for_change:
        st.info(
            "The selected analysis window does not contain two complete comparison "
            "periods. Extend the start date or choose a shorter window."
        )
    else:
        st.caption(
            f"Previous: **{format_scope_date(previous_start)} – "
            f"{format_scope_date(previous_end)}** • Recent: "
            f"**{format_scope_date(recent_start)} – {format_scope_date(recent_end)}**"
        )

        period_course_df = safe_api_dataframe(
            "/decision-support/recent-changes",
            params={
                "recent_start": recent_start.isoformat(),
                "recent_end": recent_end.isoformat(),
                "previous_start": previous_start.isoformat(),
                "previous_end": previous_end.isoformat(),
                **(
                    {"organization_id": ctx.organization_options[selected_org_label]}
                    if selected_org_label != "All"
                    else {}
                ),
            },
            message="Could not calculate recent course changes through the API.",
        )

        if period_course_df.empty:
            st.info("No course records are available for the two comparison periods.")
        else:
            for col in ["records", "employees", "incomplete_records"]:
                period_course_df[col] = pd.to_numeric(period_course_df[col])

            recent_part = period_course_df[
                period_course_df["period_name"] == "Recent"
            ].drop(columns=["period_name"]).rename(
                columns={
                    "records": "recent_records",
                    "employees": "recent_employees",
                    "incomplete_records": "recent_incomplete_records",
                }
            )
            previous_part = period_course_df[
                period_course_df["period_name"] == "Previous"
            ].drop(columns=["period_name"]).rename(
                columns={
                    "records": "previous_records",
                    "employees": "previous_employees",
                    "incomplete_records": "previous_incomplete_records",
                }
            )

            change_df = recent_part.merge(
                previous_part,
                on=["course_id", "course_code", "course_name"],
                how="outer",
            )
            numeric_cols = [
                "recent_records",
                "recent_employees",
                "recent_incomplete_records",
                "previous_records",
                "previous_employees",
                "previous_incomplete_records",
            ]
            # MySQL aggregate columns may arrive as Decimal/object values.
            # Convert them explicitly so percentage/ratio calculations remain numeric.
            for col in numeric_cols:
                change_df[col] = (
                    pd.to_numeric(change_df[col], errors="coerce")
                    .fillna(0)
                    .astype(float)
                )

            recent_total_records = int(change_df["recent_records"].sum())
            previous_total_records = int(change_df["previous_records"].sum())
            recent_total_incomplete = int(
                change_df["recent_incomplete_records"].sum()
            )
            previous_total_incomplete = int(
                change_df["previous_incomplete_records"].sum()
            )
            recent_incomplete_share = (
                100.0 * recent_total_incomplete / recent_total_records
                if recent_total_records else 0.0
            )
            previous_incomplete_share = (
                100.0 * previous_total_incomplete / previous_total_records
                if previous_total_records else 0.0
            )

            change_df["recent_incomplete_share"] = (
                100.0
                * change_df["recent_incomplete_records"]
                / change_df["recent_records"].replace(0, float("nan"))
            )
            change_df["previous_incomplete_share"] = (
                100.0
                * change_df["previous_incomplete_records"]
                / change_df["previous_records"].replace(0, float("nan"))
            )
            change_df["incomplete_change_pp"] = (
                change_df["recent_incomplete_share"]
                - change_df["previous_incomplete_share"]
            )
            change_df["record_volume_ratio"] = (
                change_df["recent_records"]
                / change_df["previous_records"].replace(0, float("nan"))
            )
            change_df["record_increase_percent"] = (
                100.0
                * (change_df["recent_records"] - change_df["previous_records"])
                / change_df["previous_records"].replace(0, float("nan"))
            )
            change_df["eligible_period_comparison"] = (
                (change_df["recent_records"] >= recent_min_records)
                & (change_df["previous_records"] >= recent_min_records)
            )

            eligible = change_df["eligible_period_comparison"]
            recent_above = (
                change_df["recent_incomplete_share"] > recent_incomplete_share
            )
            previous_above = (
                change_df["previous_incomplete_share"] > previous_incomplete_share
            )

            change_df["change_pattern"] = "At or Below Overall Rate"
            change_df.loc[
                eligible & recent_above & ~previous_above,
                "change_pattern",
            ] = "Recent Increase"
            change_df.loc[
                eligible & recent_above & previous_above,
                "change_pattern",
            ] = "Remained High"
            change_df.loc[
                eligible & ~recent_above & previous_above,
                "change_pattern",
            ] = "Returned Lower"
            change_df.loc[~eligible, "change_pattern"] = "Insufficient Volume"

            recent_increase_df = change_df[
                change_df["change_pattern"] == "Recent Increase"
            ].sort_values(
                ["incomplete_change_pp", "recent_incomplete_records"],
                ascending=[False, False],
            )
            large_increase_df = change_df[
                eligible & (change_df["record_volume_ratio"] >= 1.50)
            ].sort_values(
                ["record_volume_ratio", "recent_records"],
                ascending=[False, False],
            )

            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Previous Period Records", f"{previous_total_records:,}")
            r2.metric("Recent Period Records", f"{recent_total_records:,}")
            r3.metric(
                "Incomplete Records – Previous Period",
                f"{previous_total_incomplete:,} ({previous_incomplete_share:.2f}%)",
            )
            r4.metric(
                "Incomplete Records – Recent Period",
                f"{recent_total_incomplete:,} ({recent_incomplete_share:.2f}%)",
            )

            r5, r6 = st.columns(2)
            r5.metric(
                "Courses with a Recent Increase in Incomplete Records",
                f"{len(recent_increase_df):,}",
            )
            r6.metric(
                "Courses with a Large Increase in Record Volume",
                f"{len(large_increase_df):,}",
            )

            st.markdown("#### Change Patterns")
            st.caption(
                f"Overall incomplete rate: Previous **{previous_incomplete_share:.2f}%** "
                f"• Recent **{recent_incomplete_share:.2f}%**"
            )
            pattern_view = change_df[change_df["eligible_period_comparison"]].copy()
            pattern_view = pattern_view.sort_values(
                ["incomplete_change_pp", "recent_incomplete_records"],
                ascending=[False, False],
            ).head(30)
            if pattern_view.empty:
                st.info("No courses meet the minimum-record requirement in both periods.")
            else:
                pattern_display = pattern_view[
                    [
                        "course_code",
                        "course_name",
                        "previous_records",
                        "recent_records",
                        "previous_incomplete_share",
                        "recent_incomplete_share",
                        "incomplete_change_pp",
                        "change_pattern",
                    ]
                ].rename(
                    columns={
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "previous_records": "Previous Records",
                        "recent_records": "Recent Records",
                        "previous_incomplete_share": "Previous Incomplete (%)",
                        "recent_incomplete_share": "Recent Incomplete (%)",
                        "incomplete_change_pp": "Change (pp)",
                        "change_pattern": "Change Pattern",
                    }
                )
                st.dataframe(pattern_display, use_container_width=True, hide_index=True)

            st.markdown("#### Large Record Increases")
            if large_increase_df.empty:
                st.info("No courses meet the 1.50× record-increase rule.")
            else:
                surge_display = large_increase_df.head(20)[
                    [
                        "course_name",
                        "previous_records",
                        "recent_records",
                        "record_increase_percent",
                    ]
                ].copy()
                surge_display["previous_records"] = (
                    pd.to_numeric(surge_display["previous_records"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
                surge_display["recent_records"] = (
                    pd.to_numeric(surge_display["recent_records"], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
                surge_display["record_increase_percent"] = (
                    pd.to_numeric(
                        surge_display["record_increase_percent"],
                        errors="coerce",
                    )
                    .round(1)
                )
                surge_display = surge_display.rename(
                    columns={
                        "course_name": "Course",
                        "previous_records": "Previous Records",
                        "recent_records": "Recent Records",
                        "record_increase_percent": "Increase (%)",
                    }
                )
                st.dataframe(surge_display, use_container_width=True, hide_index=True)

            st.download_button(
                "Download recent change data",
                data=change_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="decision_support_recent_changes.csv",
                mime="text/csv",
                key="download_decision_support_recent_changes",
            )

            with st.expander("How recent changes are calculated"):
                st.write(
                    "The most recent complete calendar period is compared with the "
                    "immediately preceding period of the same length. Partial ending "
                    "months are excluded. A course must meet the selected minimum "
                    "record count in both periods. 'Recent Increase' means the course "
                    "moved from at/below the previous overall incomplete share to above "
                    "the recent overall incomplete share. 'Large Record Increase' uses "
                    "the existing recent/previous record ratio of at least 1.50×."
                )

    # ========================================================
    # PEAK ACTIVITY
    # ========================================================
    st.markdown("### Peak Activity")
    monthly_df = safe_api_dataframe(
        "/decision-support/monthly-activity",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": effective_hist_end.isoformat(),
        },
        message="Could not load decision-support monthly activity from the API.",
    )

    peak_month = None
    peak_records = 0
    median_monthly_records = 0.0
    peak_vs_median = 0.0
    if not monthly_df.empty:
        monthly_df = monthly_df.copy()
        monthly_df["records"] = pd.to_numeric(monthly_df["records"])
        monthly_df["month_start"] = pd.to_datetime(monthly_df["training_month"] + "-01")
        monthly_df["month_end"] = monthly_df["month_start"] + pd.offsets.MonthEnd(0)
        full_months_df = monthly_df[
            (monthly_df["month_start"].dt.date >= date_from)
            & (monthly_df["month_end"].dt.date <= effective_hist_end)
        ].copy()
        if not full_months_df.empty:
            peak_row = full_months_df.loc[full_months_df["records"].idxmax()]
            peak_month = str(peak_row["training_month"])
            peak_records = int(peak_row["records"])
            median_monthly_records = float(full_months_df["records"].median())
            if median_monthly_records > 0:
                peak_vs_median = peak_records / median_monthly_records

    if peak_month is None:
        st.info("No complete calendar month is available in the selected scope.")
    else:
        peak_label = pd.Timestamp(f"{peak_month}-01").strftime("%b %Y")
        st.metric("Peak Month", f"{peak_label} — {peak_records:,} training records")
        st.caption(
            f"About {peak_vs_median:.1f}× the typical full-month volume "
            f"(median {median_monthly_records:,.0f} records)."
        )

        peak_start = pd.Timestamp(f"{peak_month}-01").date()
        peak_next_month = (
            pd.Timestamp(peak_start) + pd.offsets.MonthBegin(1)
        ).date()
        peak_contributors_df = safe_api_dataframe(
            "/decision-support/peak-contributors",
            params={
                "peak_start": peak_start.isoformat(),
                "peak_next_month": peak_next_month.isoformat(),
                **(
                    {"organization_id": ctx.organization_options[selected_org_label]}
                    if selected_org_label != "All"
                    else {}
                ),
            },
            message="Could not calculate peak-month contributors through the API.",
        )
        if not peak_contributors_df.empty:
            peak_contributors_df["records"] = pd.to_numeric(
                peak_contributors_df["records"]
            )
            peak_contributors_df["share_percent"] = (
                100.0 * peak_contributors_df["records"] / peak_records
            ).round(2)
            st.markdown("#### Peak-Month Contributors")
            st.dataframe(
                peak_contributors_df.rename(
                    columns={
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "records": "Training Records",
                        "share_percent": "Peak-Month Share (%)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        with st.expander("How peak activity is calculated"):
            st.write(
                "Only complete calendar months inside the selected analysis window "
                "are used for the peak comparison. The peak month is compared with "
                "the median record count across those complete months."
            )

    st.markdown("### Data Limitation")
    st.info(completion_caution("note"))

def render_coverage_and_mix(ctx):
    st.markdown("### Course Reach")
    st.caption(
        "Shows how many distinct employees and organizations appear in the records for each course."
    )

    reach_df = safe_api_dataframe(
        "/analytics/coverage/course-reach",
        params=build_api_filter_params(include_course=False),
        message="Could not load course-reach analytics from the API.",
    )

    reach_scope_df = safe_api_dataframe(
        "/analytics/coverage/scope",
        params=build_api_filter_params(include_course=False),
        message="Could not load coverage scope from the API.",
    )

    if not reach_df.empty:
        reach_df["total_records"] = pd.to_numeric(reach_df["total_records"])
        reach_df["employee_reach"] = pd.to_numeric(reach_df["employee_reach"])
        reach_df["organization_reach"] = pd.to_numeric(
            reach_df["organization_reach"]
        )
        reach_df["label"] = (
            reach_df["course_name"] + " (" + reach_df["course_code"] + ")"
        )

        top_reach = reach_df.iloc[0]
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Courses in View", f"{len(reach_df):,}")
        r2.metric(
            "Highest Employee Reach",
            f"{int(reach_df['employee_reach'].max()):,}",
        )
        r3.metric(
            "Highest Organization Count",
            f"{int(reach_df['organization_reach'].max()):,}",
        )
        r4.metric(
            "Highest Record Count",
            f"{int(reach_df['total_records'].max()):,}",
        )

        scope_employees = 0
        scope_organizations = 0
        if not reach_scope_df.empty:
            scope_employees = int(
                reach_scope_df.iloc[0]["employees_in_scope"] or 0
            )
            scope_organizations = int(
                reach_scope_df.iloc[0]["organizations_in_scope"] or 0
            )

        employee_pct = (
            100.0 * float(top_reach["employee_reach"]) / scope_employees
            if scope_employees
            else 0.0
        )
        organization_pct = (
            100.0 * float(top_reach["organization_reach"])
            / scope_organizations
            if scope_organizations
            else 0.0
        )

        scope_text = ""
        if scope_employees and scope_organizations:
            scope_text = (
                f" This represents {employee_pct:.1f}% of employees and "
                f"{organization_pct:.1f}% of recorded organizations in the "
                "comparable current scope."
            )

        st.info(
            "Broadest employee reach in the current view: "
            f"**{top_reach['course_name']} ({top_reach['course_code']})** — "
            f"{int(top_reach['employee_reach']):,} employees across "
            f"{int(top_reach['organization_reach']):,} organizations."
            + scope_text
        )

        reach_tooltips = [
            alt.Tooltip("label:N", title="Course"),
            alt.Tooltip("employee_reach:Q", title="Employees", format=","),
            alt.Tooltip(
                "organization_reach:Q",
                title="Organizations",
                format=",",
            ),
            alt.Tooltip("total_records:Q", title="Records", format=","),
        ]

        reach_chart = (
            alt.Chart(reach_df)
            .mark_circle(opacity=0.72)
            .encode(
                x=alt.X("employee_reach:Q", title="Distinct Employees"),
                y=alt.Y("organization_reach:Q", title="Distinct Organizations"),
                size=alt.Size(
                    "total_records:Q",
                    title="Training Records",
                    legend=None,
                ),
                tooltip=reach_tooltips,
            )
            .properties(height=430)
            .interactive()
        )
        st.altair_chart(reach_chart, use_container_width=True)

        st.markdown("#### Courses with Broadest Reach")
        reach_columns = [
            "course_code",
            "course_name",
            "employee_reach",
            "organization_reach",
            "total_records",
        ]
        reach_display = reach_df.head(15)[reach_columns].rename(
            columns={
                "course_code": "Course Code",
                "course_name": "Course",
                "employee_reach": "Distinct Employees",
                "organization_reach": "Distinct Organizations",
                "total_records": "Training Records",
            }
        )
        st.dataframe(
            reach_display,
            use_container_width=True,
            hide_index=True,
        )
    st.markdown("### Organization Coverage")
    st.caption(
        "Shows how many employees and courses appear in the records associated with each organization."
    )

    breadth_df = safe_api_dataframe(
        "/analytics/coverage/organization-breadth",
        params=build_api_filter_params(include_course=False),
        message="Could not load organization coverage from the API.",
    )

    if not breadth_df.empty:
        for col in ["total_records", "employee_reach", "course_breadth"]:
            breadth_df[col] = pd.to_numeric(breadth_df[col])

        b1, b2, b3 = st.columns(3)
        b1.metric(
            "Highest Course Count",
            f"{int(breadth_df['course_breadth'].max()):,}",
        )
        b2.metric(
            "Median Course Count",
            f"{breadth_df['course_breadth'].median():.0f}",
        )
        b3.metric(
            "Organizations in View",
            f"{len(breadth_df):,}",
        )

        breadth_chart = (
            alt.Chart(breadth_df)
            .mark_circle(opacity=0.7)
            .encode(
                x=alt.X("employee_reach:Q", title="Distinct Employees"),
                y=alt.Y("course_breadth:Q", title="Distinct Courses"),
                size=alt.Size("total_records:Q", legend=None),
                tooltip=[
                    alt.Tooltip(
                        "organization_name:N",
                        title="Organization",
                    ),
                    alt.Tooltip(
                        "employee_reach:Q",
                        title="Employees",
                        format=",",
                    ),
                    alt.Tooltip(
                        "course_breadth:Q",
                        title="Distinct Courses",
                        format=",",
                    ),
                    alt.Tooltip(
                        "total_records:Q",
                        title="Records",
                        format=",",
                    ),
                ],
            )
            .properties(height=380)
            .interactive()
        )
        st.altair_chart(breadth_chart, use_container_width=True)

        if len(breadth_df) > 1:
            breadth_sorted = breadth_df.sort_values(
                "employee_reach", ascending=False
            ).reset_index(drop=True)
            if (
                breadth_sorted.loc[0, "employee_reach"]
                > 2 * max(breadth_sorted.loc[1, "employee_reach"], 1)
            ):
                with st.expander("Main-cluster zoom"):
                    st.caption(
                        "The largest organization is excluded only from this zoom so the remaining points are easier to inspect."
                    )
                    cluster_df = breadth_sorted.iloc[1:].copy()
                    cluster_chart = (
                        alt.Chart(cluster_df)
                        .mark_circle(opacity=0.7)
                        .encode(
                            x=alt.X(
                                "employee_reach:Q",
                                title="Distinct Employees",
                            ),
                            y=alt.Y(
                                "course_breadth:Q",
                                title="Distinct Courses",
                            ),
                            size=alt.Size(
                                "total_records:Q",
                                legend=None,
                            ),
                            tooltip=[
                                alt.Tooltip(
                                    "organization_name:N",
                                    title="Organization",
                                ),
                                alt.Tooltip(
                                    "employee_reach:Q",
                                    title="Employees",
                                    format=",",
                                ),
                                alt.Tooltip(
                                    "course_breadth:Q",
                                    title="Distinct Courses",
                                    format=",",
                                ),
                                alt.Tooltip(
                                    "total_records:Q",
                                    title="Records",
                                    format=",",
                                ),
                            ],
                        )
                        .properties(height=330)
                        .interactive()
                    )
                    st.altair_chart(
                        cluster_chart,
                        use_container_width=True,
                    )

    st.markdown("### Training Mix by Organization")
    st.caption(
        "Shows what percentage of each organization's training records belongs to each course."
    )

    hm1, hm2 = st.columns(2)
    top_org_n = hm1.slider(
        "Organizations to show",
        min_value=5,
        max_value=20,
        value=10,
        step=5,
        key="mix_org_n",
    )
    top_course_n = hm2.slider(
        "Courses to show",
        min_value=5,
        max_value=20,
        value=10,
        step=5,
        key="mix_course_n",
    )

    if st.button("Build Heatmap", key="build_mix_heatmap"):
        with st.spinner("Building course-organization matrix..."):
            mix_df = safe_api_dataframe(
                "/analytics/coverage/training-mix",
                params=build_api_filter_params(include_course=False),
                message="Could not build the training-mix view through the API.",
            )
        st.session_state["training_mix_df"] = mix_df

    mix_df = st.session_state.get("training_mix_df")

    if isinstance(mix_df, pd.DataFrame) and not mix_df.empty:
        mix_df = mix_df.copy()
        mix_df["records"] = pd.to_numeric(mix_df["records"])
        mix_df["course_label"] = (
            mix_df["course_name"] + " (" + mix_df["course_code"] + ")"
        )

        org_totals = mix_df.groupby("organization_name")["records"].sum()
        course_totals = mix_df.groupby("course_label")["records"].sum()
        top_orgs = org_totals.nlargest(top_org_n).index.tolist()
        top_courses = course_totals.nlargest(top_course_n).index.tolist()

        full_grid = pd.MultiIndex.from_product(
            [top_orgs, top_courses],
            names=["organization_name", "course_label"],
        ).to_frame(index=False)

        mix_view = full_grid.merge(
            mix_df[["organization_name", "course_label", "records"]],
            on=["organization_name", "course_label"],
            how="left",
        )
        mix_view["records"] = (
            pd.to_numeric(mix_view["records"], errors="coerce")
            .fillna(0)
            .astype(float)
        )
        mix_view["organization_total"] = (
            pd.to_numeric(
                mix_view["organization_name"].map(org_totals),
                errors="coerce",
            )
            .fillna(0)
            .astype(float)
        )
        mix_view["org_share_percent"] = (
            100.0
            * mix_view["records"]
            / mix_view["organization_total"].replace(0, float("nan"))
        ).fillna(0).round(2)

        color_field = "org_share_percent:Q"
        color_title = "Share of Organization Records (%)"

        mix_chart = (
            alt.Chart(mix_view)
            .mark_rect()
            .encode(
                x=alt.X(
                    "course_label:N",
                    title="Course",
                    sort=top_courses,
                    axis=alt.Axis(
                        labelAngle=-35,
                        labelLimit=180,
                        labelOverlap=False,
                    ),
                ),
                y=alt.Y(
                    "organization_name:N",
                    title="Organization",
                    sort=top_orgs,
                    axis=alt.Axis(labelOverlap=False),
                ),
                color=alt.Color(color_field, title=color_title),
                tooltip=[
                    alt.Tooltip(
                        "organization_name:N",
                        title="Organization",
                    ),
                    alt.Tooltip("course_label:N", title="Course"),
                    alt.Tooltip("records:Q", title="Records", format=","),
                    alt.Tooltip(
                        "org_share_percent:Q",
                        title="Share of Organization Records (%)",
                        format=".2f",
                    ),
                ],
            )
            .properties(height=max(340, 31 * len(top_orgs)))
        )
        st.altair_chart(mix_chart, use_container_width=True)
        st.caption(
            "Only the selected top courses are shown, so displayed percentages may not add up to 100%."
        )
    elif isinstance(mix_df, pd.DataFrame):
        st.warning(
            "No organization-course combinations were found under the current "
            "filters."
        )
    else:
        st.info("Press **Build Heatmap** to create the training-mix view.")


def render_repeat_patterns(ctx):
    st.markdown("### Repeated Employee-Course Patterns")
    st.caption(
        "A repeated pair means the same employee and course appears more than once in the records. "
        "This may represent recurring training and is not automatically treated as a duplicate."
    )

    repeat_df = safe_api_dataframe(
        "/analytics/repeat/summary",
        params=build_api_filter_params(include_status=False),
        message="Could not load repeat-pattern summary from the API.",
    )

    all_pair_df = safe_api_dataframe(
        "/analytics/repeat/pair-scope",
        params=build_api_filter_params(include_status=False),
        message="Could not load repeat-pattern scope from the API.",
    )

    if repeat_df.empty:
        st.info("No repeated employee-course groups under the current filters.")
    else:
        numeric_cols = [
            "repeating_employee_groups",
            "records_in_repeating_groups",
            "avg_records_per_group",
            "max_times_recorded",
        ]
        for col in numeric_cols:
            repeat_df[col] = pd.to_numeric(repeat_df[col])

        repeated_groups = int(repeat_df["repeating_employee_groups"].sum())
        total_groups = (
            int(all_pair_df.iloc[0]["employee_course_groups"] or 0)
            if not all_pair_df.empty
            else repeated_groups
        )
        repeated_share = 100.0 * repeated_groups / total_groups if total_groups else 0
        repeated_records = int(repeat_df["records_in_repeating_groups"].sum())
        total_records_in_view = (
            int(all_pair_df.iloc[0]["total_records"] or 0)
            if not all_pair_df.empty
            else repeated_records
        )
        repeated_record_share = (
            100.0 * repeated_records / total_records_in_view
            if total_records_in_view
            else 0.0
        )

        q1, q2, q3, q4 = st.columns(4)
        q1.metric("Repeated Employee-Course Pairs", f"{repeated_groups:,}")
        q2.metric("Repeated Pair Share", f"{repeated_share:.2f}%")
        q3.metric("Courses with Repeated Records", f"{len(repeat_df):,}")
        q4.metric(
            "Maximum Records for One Pair",
            f"{int(repeat_df['max_times_recorded'].max()):,}",
        )

        st.info(
            f"Repeated employee-course pairs account for **{repeated_records:,}** records "
            f"(**{repeated_record_share:.2f}%** of the current view)."
        )

        repeat_df["label"] = (
            repeat_df["course_name"] + " (" + repeat_df["course_code"] + ")"
        )
        top_repeat = repeat_df.head(15)

        repeat_chart = (
            alt.Chart(top_repeat)
            .mark_bar()
            .encode(
                x=alt.X(
                    "repeating_employee_groups:Q",
                    title="Repeated Employee-Course Pairs",
                ),
                y=alt.Y("label:N", title=None, sort="-x"),
                tooltip=[
                    alt.Tooltip("label:N", title="Course"),
                    alt.Tooltip(
                        "repeating_employee_groups:Q",
                        title="Repeated Pairs",
                        format=",",
                    ),
                    alt.Tooltip(
                        "records_in_repeating_groups:Q",
                        title="Records in Repeated Pairs",
                        format=",",
                    ),
                    alt.Tooltip(
                        "avg_records_per_group:Q",
                        title="Average Records / Pair",
                        format=".2f",
                    ),
                    alt.Tooltip(
                        "max_times_recorded:Q",
                        title="Maximum Records / Pair",
                        format=",",
                    ),
                ],
            )
            .properties(height=420)
        )
        st.altair_chart(repeat_chart, use_container_width=True)

        st.dataframe(
            repeat_df.drop(columns=["label"]).rename(
                columns={
                    "course_code": "Course Code",
                    "course_name": "Course",
                    "repeating_employee_groups": "Repeated Employee-Course Pairs",
                    "records_in_repeating_groups": "Records in Repeated Pairs",
                    "avg_records_per_group": "Average Records / Pair",
                    "max_times_recorded": "Maximum Records / Pair",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("### Repeat Cadence")
    st.caption(
        "Measures the number of days between consecutive records for the same employee-course pair. "
        "Same-day repeats are excluded."
    )
    min_intervals = st.slider(
        "Minimum repeat intervals required",
        5,
        100,
        20,
        step=5,
        key="cadence_min_intervals",
    )

    if st.button("Analyze Repeat Intervals", key="load_repeat_cadence"):
        with st.spinner("Calculating intervals between repeated records..."):
            cadence_df = safe_api_dataframe(
                "/analytics/repeat/cadence",
                params={
                    **build_api_filter_params(include_status=False),
                    "min_intervals": min_intervals,
                },
                message=(
                    "Repeat cadence API request failed. This analysis requires "
                    "a MySQL version with window-function support."
                ),
            )
        st.session_state["repeat_cadence_df"] = cadence_df
        st.session_state["repeat_cadence_min"] = min_intervals

    cadence_df = st.session_state.get("repeat_cadence_df")
    loaded_cadence_min = st.session_state.get("repeat_cadence_min")
    if isinstance(cadence_df, pd.DataFrame) and not cadence_df.empty:
        if loaded_cadence_min is not None:
            st.caption(
                f"Displayed cadence results were loaded with a minimum of "
                f"{int(loaded_cadence_min)} positive-day intervals per course."
            )
        for col in [
            "repeat_intervals",
            "avg_gap_days",
            "min_gap_days",
            "max_gap_days",
        ]:
            cadence_df[col] = pd.to_numeric(cadence_df[col])

        cadence_df["label"] = (
            cadence_df["course_name"] + " (" + cadence_df["course_code"] + ")"
        )

        c1, c2, c3 = st.columns(3)
        c1.metric(
            "Courses Analyzed",
            f"{len(cadence_df):,}",
        )
        c2.metric(
            "Most Repeat Intervals",
            f"{int(cadence_df['repeat_intervals'].max()):,}",
        )
        c3.metric(
            "Median Average Gap",
            f"{cadence_df['avg_gap_days'].median():.0f} days",
        )

        cadence_chart = (
            alt.Chart(cadence_df.head(15))
            .mark_bar()
            .encode(
                x=alt.X("repeat_intervals:Q", title="Repeat Intervals"),
                y=alt.Y("label:N", title=None, sort="-x"),
                tooltip=[
                    alt.Tooltip("label:N", title="Course"),
                    alt.Tooltip(
                        "repeat_intervals:Q",
                        title="Intervals",
                        format=",",
                    ),
                    alt.Tooltip(
                        "avg_gap_days:Q",
                        title="Average Gap (Days)",
                        format=".1f",
                    ),
                ],
            )
        )
        st.altair_chart(cadence_chart, use_container_width=True)

        st.dataframe(
            cadence_df.drop(columns=["label"]).rename(
                columns={
                    "course_code": "Course Code",
                    "course_name": "Course",
                    "repeat_intervals": "Repeat Intervals",
                    "avg_gap_days": "Average Gap (Days)",
                    "min_gap_days": "Minimum Gap (Days)",
                    "max_gap_days": "Maximum Gap (Days)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
    elif isinstance(cadence_df, pd.DataFrame):
        st.info("No courses meet the current repeat-interval requirement.")
    else:
        st.info(
            "Press **Analyze Repeat Intervals** to calculate repeat cadence."
        )


def render_time_patterns(ctx):
    date_from = ctx.date_from
    date_to = ctx.date_to
    selected_course_label = ctx.selected_course_label

    st.markdown("### Monthly Training Records")

    monthly_df = safe_api_dataframe(
        "/analytics/time/monthly",
        params={
            **build_api_filter_params(),
            "historical_end": date.today().isoformat(),
        },
        message="Could not load monthly time-pattern data from the API.",
    )

    if not monthly_df.empty:
        monthly_df["month_start"] = pd.to_datetime(monthly_df["month_start"])
        for col in ["records", "employees", "courses"]:
            monthly_df[col] = pd.to_numeric(monthly_df[col])
        monthly_df["rolling_3m"] = monthly_df["records"].rolling(
            3, min_periods=1
        ).mean()
        # Avoid treating partial boundary months as fully comparable months
        # in the headline peak/average statistics.
        summary_months = monthly_df.copy()
        first_month = pd.Timestamp(date_from).to_period("M")
        effective_last_date = min(date_to, date.today())
        last_month = pd.Timestamp(effective_last_date).to_period("M")
        first_is_partial = date_from.day != 1
        last_month_end = (pd.Timestamp(effective_last_date) + pd.offsets.MonthEnd(0)).date()
        last_is_partial = effective_last_date != last_month_end

        if first_is_partial:
            summary_months = summary_months[
                summary_months["month_start"].dt.to_period("M") != first_month
            ]
        if last_is_partial:
            summary_months = summary_months[
                summary_months["month_start"].dt.to_period("M") != last_month
            ]
        if summary_months.empty:
            summary_months = monthly_df

        peak = summary_months.loc[summary_months["records"].idxmax()]
        t1, t2, t3, t4 = st.columns(4)
        t1.metric("Months with Records", f"{len(monthly_df):,}")
        t2.metric("Peak Month", peak["month_start"].strftime("%b %Y"))
        t3.metric("Peak Month Records", f"{int(peak['records']):,}")
        t4.metric(
            "Average Monthly Records",
            f"{summary_months['records'].mean():,.0f}",
        )

        trend_long = pd.concat(
            [
                monthly_df[["month_start", "records"]]
                .rename(columns={"records": "value"})
                .assign(series="Monthly Records"),
                monthly_df[["month_start", "rolling_3m"]]
                .rename(columns={"rolling_3m": "value"})
                .assign(series="3-Month Moving Average"),
            ],
            ignore_index=True,
        )
        trend_chart = (
            alt.Chart(trend_long)
            .mark_line(point=True)
            .encode(
                x=alt.X("month_start:T", title="Month"),
                y=alt.Y("value:Q", title="Training Records"),
                color=alt.Color("series:N", title=None),
                tooltip=[
                    alt.Tooltip("series:N", title="Series"),
                    alt.Tooltip("month_start:T", title="Month", format="%Y-%m"),
                    alt.Tooltip("value:Q", title="Records", format=",.0f"),
                ],
            )
            .properties(height=390)
        )
        st.altair_chart(trend_chart, use_container_width=True)
        st.caption(
            "Peak and average metrics use complete months only; partial boundary months may still appear in the chart."
        )

        if selected_course_label == "All":
            st.markdown("### Most Active Courses Over Time")
            if st.session_state.get("trend_top_courses", 5) > 5:
                st.session_state["trend_top_courses"] = 5
            top_trend_n = st.slider(
                "Number of Courses to Compare",
                3,
                5,
                5,
                key="trend_top_courses",
            )
        else:
            st.markdown("### Selected Course Over Time")
            top_trend_n = 1
        course_month_df = safe_api_dataframe(
            "/analytics/time/course-monthly",
            params={
                **build_api_filter_params(),
                "historical_end": date.today().isoformat(),
            },
            message="Could not load course time-pattern data from the API.",
        )

        if not course_month_df.empty:
            course_month_df["records"] = pd.to_numeric(
                course_month_df["records"]
            )
            course_month_df["month_start"] = pd.to_datetime(
                course_month_df["month_start"]
            )
            course_month_df["label"] = (
                course_month_df["course_name"]
                + " ("
                + course_month_df["course_code"]
                + ")"
            )
            if selected_course_label == "All":
                top_labels = (
                    course_month_df.groupby("label")["records"]
                    .sum()
                    .nlargest(top_trend_n)
                    .index
                )
                trend_view = course_month_df[
                    course_month_df["label"].isin(top_labels)
                ]
            else:
                trend_view = course_month_df

            course_trend_chart = (
                alt.Chart(trend_view)
                .mark_line(point=True)
                .encode(
                    x=alt.X("month_start:T", title="Month"),
                    y=alt.Y("records:Q", title="Training Records"),
                    color=alt.Color("label:N", title="Course"),
                    tooltip=[
                        alt.Tooltip("label:N", title="Course"),
                        alt.Tooltip(
                            "month_start:T",
                            title="Month",
                            format="%Y-%m",
                        ),
                        alt.Tooltip("records:Q", title="Records", format=","),
                    ],
                )
                .properties(height=420)
                .interactive()
            )
            st.altair_chart(course_trend_chart, use_container_width=True)

            trend_export = trend_view[
                ["month_start", "course_code", "course_name", "records"]
            ].copy()
            st.download_button(
                "Download course trend data",
                data=trend_export.to_csv(index=False).encode("utf-8-sig"),
                file_name="course_activity_trends.csv",
                mime="text/csv",
                key="download_course_trends",
            )
    else:
        st.info("No activity records found for the selected filters.")


def render_employee_distribution(ctx):
    selected_status = ctx.selected_status
    selected_course_label = ctx.selected_course_label

    st.markdown("### Training Records per Employee")
    st.caption(
        "Shows how training records are distributed across employees in the selected view."
    )

    load_df = safe_api_dataframe(
        "/analytics/employee-distribution",
        params=build_api_filter_params(),
        message="Could not load employee-distribution data from the API.",
    )

    if load_df.empty:
        st.info("No employee records found for the selected filters.")
        return

    for col in [
        "training_records",
        "distinct_courses",
        "completed",
        "ongoing",
        "not_started",
    ]:
        load_df[col] = pd.to_numeric(load_df[col])

    median_records = load_df["training_records"].median()
    p90_records = load_df["training_records"].quantile(0.90)

    if selected_course_label == "All":
        l1, l2, l3, l4 = st.columns(4)
        l1.metric("Employees in View", f"{len(load_df):,}")
        l2.metric("Median Records per Employee", f"{median_records:.0f}")
        l3.metric(
            "Median Distinct Courses",
            f"{load_df['distinct_courses'].median():.0f}",
        )
        l4.metric(
            "90% of Employees Have At Most",
            f"{p90_records:.0f} Records",
        )
    else:
        l1, l2, l3 = st.columns(3)
        l1.metric("Employees in View", f"{len(load_df):,}")
        l2.metric("Median Records per Employee", f"{median_records:.0f}")
        l3.metric("90th Percentile Records", f"{p90_records:.0f}")

    st.markdown("#### Distribution of Training Records per Employee")
    histogram = (
        alt.Chart(load_df)
        .mark_bar()
        .encode(
            x=alt.X(
                "training_records:Q",
                bin=alt.Bin(maxbins=35),
                title="Training Records per Employee",
            ),
            y=alt.Y("count():Q", title="Employees"),
            tooltip=[alt.Tooltip("count():Q", title="Employees")],
        )
        .properties(height=360)
    )
    st.altair_chart(histogram, use_container_width=True)

    if selected_course_label == "All":
        st.markdown("#### Training Records vs. Distinct Courses")
        load_scatter = (
            alt.Chart(load_df)
            .mark_circle(opacity=0.55)
            .encode(
                x=alt.X("distinct_courses:Q", title="Distinct Courses"),
                y=alt.Y("training_records:Q", title="Training Records"),
                tooltip=[
                    alt.Tooltip("employee_code:N", title="Employee Code"),
                    alt.Tooltip("training_records:Q", title="Records", format=","),
                    alt.Tooltip(
                        "distinct_courses:Q", title="Distinct Courses", format=","
                    ),
                ],
            )
            .properties(height=360)
            .interactive()
        )
        st.altair_chart(load_scatter, use_container_width=True)

    st.markdown("#### Employees with the Most Training Records")
    display_load = load_df.head(25).rename(
        columns={
            "employee_code": "Employee Code",
            "training_records": "Training Records",
            "distinct_courses": "Distinct Courses",
            "completed": "Completed",
            "ongoing": "Ongoing",
            "not_started": "Not Started",
        }
    )
    if selected_course_label != "All":
        display_load = display_load.drop(columns=["Distinct Courses"], errors="ignore")
    if selected_status != "All":
        display_load = display_load.drop(
            columns=["Completed", "Ongoing", "Not Started"], errors="ignore"
        )

    st.dataframe(display_load, use_container_width=True, hide_index=True)
    st.download_button(
        "Download employee distribution data",
        data=load_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="employee_training_record_distribution.csv",
        mime="text/csv",
        key="download_employee_load",
    )

def render_concentration(ctx):
    st.markdown("### Where Training Records Are Concentrated")
    st.caption(
        "Shows whether most training records are spread across many courses or "
        "organizations, or concentrated in a smaller number of them."
    )

    concentration_dimension = st.radio(
        "Compare by",
        ["Courses", "Organizations"],
        horizontal=True,
        key="concentration_dimension",
    )

    if concentration_dimension == "Courses":
        concentration_df = safe_api_dataframe(
            "/analytics/concentration/courses",
            params=build_api_filter_params(include_course=False),
            message="Could not load course concentration data from the API.",
        )
        if not concentration_df.empty:
            concentration_df["entity"] = (
                concentration_df["course_name"]
                + " ("
                + concentration_df["course_code"]
                + ")"
            )
        entity_label = "Course"
        plural = "Courses"
    else:
        concentration_df = safe_api_dataframe(
            "/analytics/concentration/organizations",
            params=build_api_filter_params(include_org=False),
            message="Could not load organization concentration data from the API.",
        )
        if not concentration_df.empty:
            concentration_df["entity"] = concentration_df["organization_name"]
        entity_label = "Organization"
        plural = "Organizations"

    if concentration_df.empty:
        st.info("No training records found for the selected filters.")
        return

    concentration_df["records"] = pd.to_numeric(concentration_df["records"])
    concentration_df = concentration_df.sort_values(
        "records", ascending=False
    ).reset_index(drop=True)
    total_records = concentration_df["records"].sum()
    concentration_df["rank"] = range(1, len(concentration_df) + 1)
    concentration_df["share_percent"] = (
        100.0 * concentration_df["records"] / total_records
    )
    concentration_df["cumulative_share_percent"] = concentration_df[
        "share_percent"
    ].cumsum()

    top5_share = concentration_df.head(5)["share_percent"].sum()
    top10_share = concentration_df.head(10)["share_percent"].sum()
    entities_to_80 = min(
        int((concentration_df["cumulative_share_percent"] < 80).sum() + 1),
        len(concentration_df),
    )

    p1, p2, p3, p4 = st.columns(4)
    p1.metric(f"{plural} in View", f"{len(concentration_df):,}")
    p2.metric(f"Share of Records in Top 5 {plural}", f"{top5_share:.2f}%")
    p3.metric(f"Share of Records in Top 10 {plural}", f"{top10_share:.2f}%")
    p4.metric(f"{plural} Covering About 80% of Records", f"{entities_to_80:,}")

    # The chart and table must show the exact same ranked Top 10 entities.
    # This applies dynamically to both Courses and Organizations.
    top_concentration = concentration_df.head(10).copy()
    entity_order = top_concentration["entity"].tolist()

    top_bar = (
        alt.Chart(top_concentration)
        .mark_bar()
        .encode(
            x=alt.X("share_percent:Q", title="Share of Records (%)"),
            y=alt.Y(
                "entity:N",
                title=None,
                sort=entity_order,
            ),
            tooltip=[
                alt.Tooltip("rank:Q", title="Rank", format=".0f"),
                alt.Tooltip("entity:N", title=entity_label),
                alt.Tooltip("records:Q", title="Training Records", format=","),
                alt.Tooltip(
                    "share_percent:Q", title="Share of Records (%)", format=".2f"
                ),
            ],
        )
        .properties(height=360)
    )
    st.altair_chart(top_bar, use_container_width=True)

    st.markdown(f"#### Top 10 {plural}")
    st.dataframe(
        top_concentration[
            ["rank", "entity", "records", "share_percent"]
        ].rename(
            columns={
                "rank": "Rank",
                "entity": entity_label,
                "records": "Training Records",
                "share_percent": "Share of Records (%)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

def render_comparison_lab(ctx):
    course_options = ctx.course_options
    organization_options = ctx.organization_options
    selected_status = ctx.selected_status
    selected_course_label = ctx.selected_course_label
    selected_org_label = ctx.selected_org_label
    show_completion = ctx.show_completion

    st.markdown("### Comparison Lab")
    st.caption("Compare selected courses or organizations side by side.")

    compare_type = st.radio(
        "Compare",
        ["Courses", "Organizations"],
        horizontal=True,
        key="compare_type",
    )

    if compare_type == "Courses":
        st.caption("Uses the active Organization, Status and Date filters.")
        if len(st.session_state.get("compare_courses", [])) > 3:
            st.session_state["compare_courses"] = st.session_state[
                "compare_courses"
            ][:3]
        selected_labels = st.multiselect(
            "Select 2–3 courses",
            list(course_options.keys()),
            max_selections=3,
            key="compare_courses",
        )

        if len(selected_labels) < 2:
            st.info("Select at least two courses to compare.")
        else:
            selected_ids = [course_options[x] for x in selected_labels]
            compare_df = safe_api_dataframe(
                "/analytics/comparison/courses",
                params={
                    **build_api_filter_params(include_course=False),
                    "selected_ids": selected_ids,
                },
                message="Could not compare the selected courses through the API.",
            )

            if compare_df.empty:
                st.info(
                    "No comparison data found for the selected courses under the "
                    "current Organization, Status and Date filters."
                )
            else:
                for col in [
                    "training_records",
                    "employees",
                    "organizations",
                    "completed",
                    "ongoing",
                    "not_started",
                    "completion_rate",
                ]:
                    compare_df[col] = pd.to_numeric(compare_df[col])
                compare_df["label"] = (
                    compare_df["course_name"]
                    + " ("
                    + compare_df["course_code"]
                    + ")"
                )

                if len(compare_df) < len(selected_ids):
                    st.caption(
                        "At least one selected course has no records under the current filters."
                    )

                cols = st.columns(len(compare_df))
                for col, (_, row) in zip(cols, compare_df.iterrows()):
                    with col:
                        st.markdown(f"**{row['course_name']}**")
                        st.caption(str(row["course_code"]))
                        st.metric("Records", f"{int(row['training_records']):,}")
                        st.metric("Employees", f"{int(row['employees']):,}")
                        if selected_org_label == "All":
                            st.metric(
                                "Organizations",
                                f"{int(row['organizations']):,}",
                            )
                        if show_completion:
                            st.metric(
                                "Completion",
                                f"{float(row['completion_rate']):.2f}%"
                            )

                left, right = st.columns(2)
                with left:
                    records_chart = (
                        alt.Chart(compare_df)
                        .mark_bar()
                        .encode(
                            x=alt.X("training_records:Q", title="Training Records"),
                            y=alt.Y("label:N", title=None, sort="-x"),
                            tooltip=[
                                alt.Tooltip("label:N", title="Course"),
                                alt.Tooltip(
                                    "training_records:Q",
                                    title="Records",
                                    format=",",
                                ),
                            ],
                        )
                    )
                    st.altair_chart(records_chart, use_container_width=True)
                with right:
                    reach_chart = (
                        alt.Chart(compare_df)
                        .mark_bar()
                        .encode(
                            x=alt.X("employees:Q", title="Distinct Employees"),
                            y=alt.Y("label:N", title=None, sort="-x"),
                            tooltip=[
                                alt.Tooltip("label:N", title="Course"),
                                alt.Tooltip(
                                    "employees:Q",
                                    title="Employees",
                                    format=",",
                                ),
                            ],
                        )
                    )
                    st.altair_chart(reach_chart, use_container_width=True)

                display_compare = compare_df.drop(columns=["label"]).rename(
                    columns={
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "training_records": "Training Records",
                        "employees": "Distinct Employees",
                        "organizations": "Distinct Organizations",
                        "completed": "Completed",
                        "ongoing": "Ongoing",
                        "not_started": "Not Started",
                        "completion_rate": "Completion Rate (%)",
                    }
                )
                if selected_org_label != "All":
                    display_compare = display_compare.drop(
                        columns=["Distinct Organizations"], errors="ignore"
                    )
                if selected_course_label != "All":
                    display_compare = display_compare.drop(
                        columns=["Distinct Courses"], errors="ignore"
                    )
                if not show_completion:
                    display_compare = display_compare.drop(
                        columns=[
                            "Completed",
                            "Ongoing",
                            "Not Started",
                            "Completion Rate (%)",
                        ],
                        errors="ignore",
                    )

                st.dataframe(
                    display_compare,
                    use_container_width=True,
                    hide_index=True,
                )

    else:
        st.caption("Uses the active Course, Status and Date filters.")
        if len(st.session_state.get("compare_organizations", [])) > 3:
            st.session_state["compare_organizations"] = st.session_state[
                "compare_organizations"
            ][:3]
        selected_labels = st.multiselect(
            "Select 2–3 organizations",
            list(organization_options.keys()),
            max_selections=3,
            key="compare_organizations",
        )

        if len(selected_labels) < 2:
            st.info("Select at least two organizations to compare.")
        else:
            selected_ids = [organization_options[x] for x in selected_labels]
            compare_df = safe_api_dataframe(
                "/analytics/comparison/organizations",
                params={
                    **build_api_filter_params(include_org=False),
                    "selected_ids": selected_ids,
                },
                message="Could not compare the selected organizations through the API.",
            )

            if compare_df.empty:
                st.info(
                    "No comparison data found for the selected organizations under the "
                    "current Course, Status and Date filters."
                )
            else:
                for col in [
                    "training_records",
                    "employees",
                    "courses",
                    "completed",
                    "ongoing",
                    "not_started",
                    "completion_rate",
                ]:
                    compare_df[col] = pd.to_numeric(compare_df[col])

                if len(compare_df) < len(selected_ids):
                    st.caption(
                        "At least one selected organization has no records under the current filters."
                    )

                cols = st.columns(len(compare_df))
                for col, (_, row) in zip(cols, compare_df.iterrows()):
                    with col:
                        st.markdown(f"**{row['organization_name']}**")
                        st.metric("Records", f"{int(row['training_records']):,}")
                        st.metric("Employees", f"{int(row['employees']):,}")
                        if selected_course_label == "All":
                            st.metric("Courses", f"{int(row['courses']):,}")
                        if show_completion:
                            st.metric(
                                "Completion",
                                f"{float(row['completion_rate']):.2f}%"
                            )

                left, right = st.columns(2)
                with left:
                    records_chart = (
                        alt.Chart(compare_df)
                        .mark_bar()
                        .encode(
                            x=alt.X("training_records:Q", title="Training Records"),
                            y=alt.Y(
                                "organization_name:N",
                                title=None,
                                sort="-x",
                            ),
                            tooltip=[
                                alt.Tooltip(
                                    "organization_name:N",
                                    title="Organization",
                                ),
                                alt.Tooltip(
                                    "training_records:Q",
                                    title="Records",
                                    format=",",
                                ),
                            ],
                        )
                    )
                    st.altair_chart(records_chart, use_container_width=True)
                with right:
                    if selected_course_label == "All":
                        second_chart = (
                            alt.Chart(compare_df)
                            .mark_bar()
                            .encode(
                                x=alt.X("courses:Q", title="Distinct Courses"),
                                y=alt.Y("organization_name:N", title=None, sort="-x"),
                                tooltip=[
                                    alt.Tooltip("organization_name:N", title="Organization"),
                                    alt.Tooltip("courses:Q", title="Courses", format=","),
                                ],
                            )
                        )
                    else:
                        second_chart = (
                            alt.Chart(compare_df)
                            .mark_bar()
                            .encode(
                                x=alt.X("employees:Q", title="Distinct Employees"),
                                y=alt.Y("organization_name:N", title=None, sort="-x"),
                                tooltip=[
                                    alt.Tooltip("organization_name:N", title="Organization"),
                                    alt.Tooltip("employees:Q", title="Employees", format=","),
                                ],
                            )
                        )
                    st.altair_chart(second_chart, use_container_width=True)

                st.caption("Organization values come directly from the training records.")
                display_compare = compare_df.rename(
                    columns={
                        "organization_name": "Organization",
                        "training_records": "Training Records",
                        "employees": "Distinct Employees in Records",
                        "courses": "Distinct Courses",
                        "completed": "Completed",
                        "ongoing": "Ongoing",
                        "not_started": "Not Started",
                        "completion_rate": "Completion Rate (%)",
                    }
                )
                if not show_completion:
                    display_compare = display_compare.drop(
                        columns=[
                            "Completed",
                            "Ongoing",
                            "Not Started",
                            "Completion Rate (%)",
                        ],
                        errors="ignore",
                    )

                st.dataframe(
                    display_compare,
                    use_container_width=True,
                    hide_index=True,
                )


def render_course_review(ctx):
    st.markdown("### Course Reach & Incomplete Record Matrix")
    st.caption(
        "Compares employee reach with the share of records marked Ongoing or Not Started. Future-start records are excluded."
    )

    review_min_records = st.slider(
        "Minimum records required for comparison",
        min_value=25,
        max_value=1000,
        value=100,
        step=25,
        key="course_review_min_records",
    )
    st.caption(
        "Courses with fewer records are left out of this percentage comparison "
        "so very small record bases do not dominate the result. The value is adjustable."
    )

    review_baseline_df = safe_api_dataframe(
        "/analytics/course-review/baseline",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": date.today().isoformat(),
        },
        message="Could not load the course-review baseline from the API.",
    )

    review_df = safe_api_dataframe(
        "/analytics/course-review/courses",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": date.today().isoformat(),
            "min_records": review_min_records,
        },
        message="Could not load course-review data from the API.",
    )

    if review_df.empty:
        st.info(
            "No courses meet the current minimum-record threshold under the "
            "active organization/date filters."
        )
    else:
        for col in [
            "total_records",
            "employee_reach",
            "organization_reach",
            "incomplete_records",
            "incomplete_share",
        ]:
            review_df[col] = pd.to_numeric(review_df[col])

        baseline_total = 0
        baseline_incomplete = 0
        if not review_baseline_df.empty:
            baseline_total = int(
                review_baseline_df.iloc[0]["total_records"] or 0
            )
            baseline_incomplete = int(
                review_baseline_df.iloc[0]["incomplete_records"] or 0
            )
        baseline_share = (
            100.0 * baseline_incomplete / baseline_total
            if baseline_total
            else 0.0
        )
        median_reach = float(review_df["employee_reach"].median())

        review_df["above_median_reach"] = (
            review_df["employee_reach"] >= median_reach
        )
        review_df["above_incomplete_baseline"] = (
            review_df["incomplete_share"] > baseline_share
        )
        review_df["review_region"] = (
            review_df["above_median_reach"]
            & review_df["above_incomplete_baseline"]
        )
        review_df["excess_vs_baseline_pp"] = (
            review_df["incomplete_share"] - baseline_share
        ).round(2)
        review_df["label"] = (
            review_df["course_name"]
            + " ("
            + review_df["course_code"]
            + ")"
        )

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Courses Included", f"{len(review_df):,}")
        r2.metric("Median Employee Reach", f"{median_reach:,.0f}")
        r3.metric("Overall Incomplete Share", f"{baseline_share:.2f}%")
        r4.metric(
            "Courses Meeting Both Review Conditions",
            f"{int(review_df['review_region'].sum()):,}",
        )

        y_max = max(
            1.0,
            float(review_df["incomplete_share"].max()) * 1.15,
            baseline_share * 1.15,
        )
        x_max = max(
            1.0,
            float(review_df["employee_reach"].max()) * 1.05,
        )

        # Label a small set of high-value review candidates without
        # inventing a synthetic score: prioritize courses with the most
        # incomplete records, plus the highest incomplete share and reach.
        review_region_df = review_df[review_df["review_region"]].copy()
        if not review_region_df.empty:
            label_indices = []
            label_indices.extend(
                review_region_df.nlargest(3, "incomplete_records").index.tolist()
            )
            label_indices.extend(
                review_region_df.nlargest(1, "incomplete_share").index.tolist()
            )
            label_indices.extend(
                review_region_df.nlargest(1, "employee_reach").index.tolist()
            )
            label_indices = list(dict.fromkeys(label_indices))[:5]
            label_df = review_df.loc[label_indices].copy()
            label_df["point_label"] = label_df["course_name"].astype(str).str.slice(0, 18)
        else:
            label_df = review_df.iloc[0:0].copy()
            label_df["point_label"] = pd.Series(dtype="string")

        points = (
            alt.Chart(review_df)
            .mark_circle(opacity=0.72)
            .encode(
                x=alt.X(
                    "employee_reach:Q",
                    title="Distinct Employees",
                    scale=alt.Scale(domain=[0, x_max]),
                ),
                y=alt.Y(
                    "incomplete_share:Q",
                    title="Incomplete Share (%)",
                    scale=alt.Scale(domain=[0, y_max]),
                ),
                size=alt.Size(
                    "total_records:Q",
                    title="Training Records",
                    legend=None,
                ),
                tooltip=[
                    alt.Tooltip("label:N", title="Course"),
                    alt.Tooltip(
                        "total_records:Q",
                        title="Training Records",
                        format=",",
                    ),
                    alt.Tooltip(
                        "employee_reach:Q",
                        title="Distinct Employees",
                        format=",",
                    ),
                    alt.Tooltip(
                        "organization_reach:Q",
                        title="Recorded Organizations",
                        format=",",
                    ),
                    alt.Tooltip(
                        "incomplete_records:Q",
                        title="Incomplete Records",
                        format=",",
                    ),
                    alt.Tooltip(
                        "incomplete_share:Q",
                        title="Incomplete Share (%)",
                        format=".2f",
                    ),
                    alt.Tooltip(
                        "excess_vs_baseline_pp:Q",
                        title="Difference from Overall (pp)",
                        format="+.2f",
                    ),
                ],
            )
            .properties(height=460)
            .interactive()
        )

        baseline_rule = (
            alt.Chart(pd.DataFrame({"baseline": [baseline_share]}))
            .mark_rule(
                strokeDash=[6, 4],
                strokeWidth=2.2,
                color="#FFFFFF",
                opacity=0.9,
            )
            .encode(y=alt.Y("baseline:Q"))
        )
        reach_rule = (
            alt.Chart(pd.DataFrame({"median_reach": [median_reach]}))
            .mark_rule(
                strokeDash=[6, 4],
                strokeWidth=2.2,
                color="#FFFFFF",
                opacity=0.9,
            )
            .encode(x=alt.X("median_reach:Q"))
        )

        if not label_df.empty:
            right_cutoff = x_max * 0.82
            label_left_df = label_df[
                label_df["employee_reach"] <= right_cutoff
            ].copy()
            label_right_df = label_df[
                label_df["employee_reach"] > right_cutoff
            ].copy()
        else:
            label_left_df = label_df.copy()
            label_right_df = label_df.copy()

        left_labels = (
            alt.Chart(label_left_df)
            .mark_text(
                align="left",
                dx=8,
                dy=-9,
                fontSize=11,
                fontWeight="bold",
                color="#E6EDF3",
            )
            .encode(
                x=alt.X("employee_reach:Q"),
                y=alt.Y("incomplete_share:Q"),
                text=alt.Text("point_label:N"),
            )
        )
        right_labels = (
            alt.Chart(label_right_df)
            .mark_text(
                align="right",
                dx=-8,
                dy=-9,
                fontSize=11,
                fontWeight="bold",
                color="#E6EDF3",
            )
            .encode(
                x=alt.X("employee_reach:Q"),
                y=alt.Y("incomplete_share:Q"),
                text=alt.Text("point_label:N"),
            )
        )

        st.altair_chart(
            (points + baseline_rule + reach_rule + left_labels + right_labels),
            use_container_width=True,
        )
        st.caption(
            "Upper-right area = courses above both reference lines. Bubble size represents training-record volume."
        )

        review_candidates = review_df[
            review_df["review_region"]
        ].sort_values(
            ["incomplete_records", "employee_reach", "incomplete_share"],
            ascending=[False, False, False],
        )

        st.markdown("#### Courses Above Both Reference Lines — Review List")
        if review_candidates.empty:
            st.info(
                "No eligible courses are simultaneously above median employee "
                "reach and above the current overall incomplete share."
            )
        else:
            st.dataframe(
                review_candidates.head(15)[
                    [
                        "course_code",
                        "course_name",
                        "total_records",
                        "employee_reach",
                        "incomplete_records",
                        "incomplete_share",
                        "excess_vs_baseline_pp",
                    ]
                ].rename(
                    columns={
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "total_records": "Training Records",
                        "employee_reach": "Distinct Employees",
                        "incomplete_records": "Incomplete Records",
                        "incomplete_share": "Incomplete Share (%)",
                        "excess_vs_baseline_pp": "Difference from Overall (pp)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        st.download_button(
            "Download course review data",
            data=review_df.drop(
                columns=[
                    "above_median_reach",
                    "above_incomplete_baseline",
                    "review_region",
                    "label",
                ],
                errors="ignore",
            ).to_csv(index=False).encode("utf-8-sig"),
            file_name="course_review_matrix.csv",
            mime="text/csv",
            key="download_course_review",
        )


if page == "Overview":
    st.subheader("Overview")
    render_active_filters()
    render_analysis_window()

    with st.spinner("Loading overview..."):
        overview_api_params = build_api_filter_params()
        kpi_payload = safe_api_json(
            "/kpis",
            params=overview_api_params,
            message="Could not load overview KPIs from the API.",
        )
        kpi_df = (
            pd.DataFrame(
                [
                    {
                        "total_training_records": kpi_payload["total_trainings"],
                        "completed_trainings": kpi_payload["completed"],
                        "ongoing_trainings": kpi_payload["ongoing"],
                        "not_started_trainings": kpi_payload["not_started"],
                        "completion_rate_percent": kpi_payload["completion_rate"],
                        "unique_employees": kpi_payload["employees"],
                    }
                ]
            )
            if kpi_payload is not None
            else pd.DataFrame()
        )

    if not kpi_df.empty:
        kpi = kpi_df.iloc[0]
        current_records = int(kpi["total_training_records"] or 0)
        st.caption(
            f"Showing **{current_records:,}** of "
            f"**{int(summary['training_records']):,}** dataset records."
        )

        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Training Records", f"{current_records:,}")
        c2.metric("Completed", f"{int(kpi['completed_trainings'] or 0):,}")
        c3.metric("Ongoing", f"{int(kpi['ongoing_trainings'] or 0):,}")
        c4.metric("Not Started", f"{int(kpi['not_started_trainings'] or 0):,}")
        c5.metric(
            "Completion Rate",
            (
                f"{float(kpi['completion_rate_percent'] or 0):.2f}%"
                if show_completion
                else "—"
            ),
            help=completion_caution("help"),
        )
        c6.metric("Employees", f"{int(kpi['unique_employees'] or 0):,}")

        if not show_completion:
            st.caption(
                "Completion Rate is hidden while a Status filter is active because "
                "filtering to one status would make the rate mechanically misleading."
            )

    left, right = st.columns(2)

    with left:
        st.markdown("### Status Distribution")
        status_df = safe_api_dataframe(
            "/overview/status-distribution",
            params=overview_api_params,
            message="Could not load status distribution from the API.",
        )

        if not status_df.empty:
            status_df["share_percent"] = (
                100 * status_df["records"] / status_df["records"].sum()
            ).round(2)

            chart = (
                alt.Chart(status_df)
                .mark_bar()
                .encode(
                    x=alt.X("share_percent:Q", title="Share (%)"),
                    y=alt.Y("status:N", title=None, sort="-x"),
                    tooltip=[
                        alt.Tooltip("status:N", title="Status"),
                        alt.Tooltip("records:Q", title="Records", format=","),
                        alt.Tooltip(
                            "share_percent:Q",
                            title="Share (%)",
                            format=".2f",
                        ),
                    ],
                )
            )
            st.altair_chart(chart, use_container_width=True)

    with right:
        st.markdown("### Record Activity Over Time")
        time_df = safe_api_dataframe(
            "/overview/monthly-activity",
            params=overview_api_params,
            message="Could not load monthly activity from the API.",
        )

        if not time_df.empty:
            chart = (
                alt.Chart(time_df)
                .mark_line(point=True)
                .encode(
                    x=alt.X("training_month:N", title="Month", sort=None),
                    y=alt.Y("records:Q", title="Training Records"),
                    tooltip=[
                        alt.Tooltip("training_month:N", title="Month"),
                        alt.Tooltip("records:Q", title="Records", format=","),
                    ],
                )
            )
            st.altair_chart(chart, use_container_width=True)

            st.button(
                "Open in Analytics Lab → Time Patterns",
                key="nav_overview_to_time_patterns",
                on_click=goto_page,
                args=("Analytics Lab",),
                kwargs={"advanced_analysis_mode": "Time Patterns"},
            )

    st.caption(
        "Boundary months may represent partial periods because the selected date "
        "range does not necessarily begin or end on a complete calendar month."
    )


# ============================================================
# DECISION SUPPORT
# ============================================================



elif page == "Decision Support":
    render_decision_support(ctx)


# ============================================================
# EMPLOYEE EXPLORER
# ============================================================

elif page == "Employee Explorer":
    st.subheader("Employee Explorer")

    if not employee_search:
        st.info(
            "Enter a synthetic employee code in the sidebar and press Open Employee."
        )
    else:
        with st.spinner("Loading employee history..."):
            matches = safe_api_dataframe(
                "/employees/search",
                params={"query": employee_search, "limit": 30},
                message="Could not search employees through the API.",
            )

        if matches.empty:
            st.warning("No employee matches this search.")

        elif len(matches) > 1:
            st.caption(
                "Multiple codes match. Enter more digits to open one employee."
            )
            st.dataframe(
                matches.rename(
                    columns={
                        "employee_id": "Employee ID",
                        "employee_code": "Employee Code",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        else:
            employee_id = int(matches.iloc[0]["employee_id"])
            employee_code = matches.iloc[0]["employee_code"]

            profile = safe_api_json(
                f"/employees/{employee_id}/profile",
                message="Could not load the employee profile from the API.",
            )

            if profile is None:
                st.warning("No training records were found for this employee.")
            else:
                summary_emp = pd.Series(profile["summary"])
                repeated_groups = int(profile["repeated_groups"] or 0)

                history_df = pd.DataFrame(profile["history"])
                org_df = pd.DataFrame(profile["organizations"])
                repeated = pd.DataFrame(profile["repeated_courses"])

                st.markdown(f"### Employee {employee_code}")

                top1, top2, top3 = st.columns(3)
                top1.metric(
                    "Total Records",
                    f"{int(summary_emp['total_records'] or 0):,}",
                )
                top2.metric(
                    "Distinct Courses",
                    f"{int(summary_emp['distinct_courses'] or 0):,}",
                )
                top3.metric(
                    "Completion Rate",
                    f"{float(summary_emp['completion_rate'] or 0):.2f}%",
                )

                bottom1, bottom2, bottom3 = st.columns(3)
                bottom1.metric(
                    "Completed",
                    f"{int(summary_emp['completed'] or 0):,}",
                )
                bottom2.metric(
                    "Ongoing",
                    f"{int(summary_emp['ongoing'] or 0):,}",
                )
                bottom3.metric(
                    "Not Started",
                    f"{int(summary_emp['not_started'] or 0):,}",
                )

                def format_record_date(value):
                    if pd.isna(value):
                        return "—"
                    return pd.to_datetime(value).strftime("%Y-%m-%d")

                st.markdown("### Employee Record Summary")
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Repeated Course Groups", f"{repeated_groups:,}")
                r2.metric(
                    "Organizations in Records",
                    f"{int(summary_emp['organizations_seen'] or 0):,}",
                )
                r3.metric(
                    "First Record",
                    format_record_date(summary_emp["first_record"]),
                )
                r4.metric(
                    "Latest Record",
                    format_record_date(summary_emp["latest_record"]),
                )
                st.caption(
                    "Organization information is taken directly from the training "
                    "records and does not necessarily represent the employee's department."
                )

                left, right = st.columns(2)

                with left:
                    st.markdown("### Organizations in Training Records")
                    st.dataframe(
                        org_df.rename(
                            columns={
                                "organization_name": "Organization",
                                "training_records": "Training Records",
                                "first_record": "First Record",
                                "latest_record": "Latest Record",
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )

                with right:
                    st.markdown("### Courses Recorded More Than Once")
                    if repeated.empty:
                        st.caption("No repeated course groups.")
                    else:
                        st.dataframe(
                            repeated.rename(
                                columns={
                                    "course_code": "Course Code",
                                    "course_name": "Course",
                                    "times_recorded": "Times Recorded",
                                    "first_record": "First Record",
                                    "latest_record": "Latest Record",
                                }
                            ),
                            use_container_width=True,
                            hide_index=True,
                        )

                st.markdown("### Complete Training History")
                display_history = history_df.rename(
                    columns={
                        "record_id": "Record ID",
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "organization_name": "Organization",
                        "start_datetime": "Start Date/Time",
                        "end_datetime": "End Date/Time",
                        "status": "Status",
                    }
                )

                st.dataframe(
                    display_history,
                    use_container_width=True,
                    hide_index=True,
                )

                st.download_button(
                    "Download employee history",
                    data=display_history.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"employee_{employee_code}_history.csv",
                    mime="text/csv",
                )


# ============================================================
# COURSES
# ============================================================

elif page == "Courses":
    st.subheader("Course Overview")
    render_active_filters()
    render_analysis_window()
    st.caption("Counts show training records, not unique training events.")

    st.markdown("#### Top Courses by Training Records")

    course_df = safe_api_dataframe(
        "/courses/summary",
        params=build_api_filter_params(include_course=False),
        message="Could not load course summary data from the API.",
    )

    if not course_df.empty:
        course_df["label"] = (
            course_df["course_name"] + " (" + course_df["course_code"] + ")"
        )

        tooltip_fields = [
            alt.Tooltip("label:N", title="Course"),
            alt.Tooltip("training_records:Q", title="Records", format=","),
        ]
        if show_completion:
            tooltip_fields.append(
                alt.Tooltip(
                    "completion_rate:Q",
                    title="Completion Rate (%)",
                    format=".2f",
                )
            )

        chart = (
            alt.Chart(course_df.head(10))
            .mark_bar()
            .encode(
                x=alt.X("training_records:Q", title="Training Records"),
                y=alt.Y("label:N", title=None, sort="-x"),
                tooltip=tooltip_fields,
            )
        )
        st.altair_chart(chart, use_container_width=True)

        display_course = course_df.drop(columns=["label"]).rename(
            columns={
                "course_code": "Course Code",
                "course_name": "Course",
                "training_records": "Training Records",
                "employees": "Distinct Employees",
                "completed": "Completed",
                "ongoing": "Ongoing",
                "not_started": "Not Started",
                "completion_rate": "Completion Rate (%)",
            }
        )
        if not show_completion:
            display_course = display_course.drop(
                columns=[
                    "Completed",
                    "Ongoing",
                    "Not Started",
                    "Completion Rate (%)",
                ],
                errors="ignore",
            )

        st.dataframe(
            display_course,
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No training records found for the selected filters.")


# ============================================================
# ORGANIZATIONS
# ============================================================

elif page == "Organizations":
    st.subheader("Organization Overview")
    render_active_filters()
    render_analysis_window()
    st.caption(
        "Organization values come directly from the training records and may not "
        "represent employees' current departments."
    )

    st.markdown("#### Top Organizations by Training Records")
    org_df = safe_api_dataframe(
        "/organizations/summary",
        params=build_api_filter_params(include_org=False),
        message="Could not load organization summary data from the API.",
    )

    if org_df.empty:
        st.info("No training records found for the selected filters.")
    else:
        tooltip_fields = [
            alt.Tooltip("organization_name:N", title="Organization"),
            alt.Tooltip("training_records:Q", title="Records", format=","),
            alt.Tooltip("employees:Q", title="Distinct Employees", format=","),
        ]
        if selected_course_label == "All":
            tooltip_fields.append(
                alt.Tooltip("courses:Q", title="Distinct Courses", format=",")
            )
        if show_completion:
            tooltip_fields.append(
                alt.Tooltip("completion_rate:Q", title="Completion Rate (%)", format=".2f")
            )

        chart = (
            alt.Chart(org_df.head(15))
            .mark_bar()
            .encode(
                x=alt.X("training_records:Q", title="Training Records"),
                y=alt.Y("organization_name:N", title=None, sort="-x"),
                tooltip=tooltip_fields,
            )
        )
        st.altair_chart(chart, use_container_width=True)

        display_org = org_df.rename(
            columns={
                "organization_name": "Organization",
                "training_records": "Training Records",
                "employees": "Distinct Employees in Records",
                "courses": "Distinct Courses",
                "completed": "Completed",
                "ongoing": "Ongoing",
                "not_started": "Not Started",
                "completion_rate": "Completion Rate (%)",
            }
        )
        if selected_course_label != "All":
            display_org = display_org.drop(columns=["Distinct Courses"], errors="ignore")
        if not show_completion:
            display_org = display_org.drop(
                columns=["Completed", "Ongoing", "Not Started", "Completion Rate (%)"],
                errors="ignore",
            )
        st.dataframe(display_org, use_container_width=True, hide_index=True)


# ============================================================
# ANALYTICS LAB
# ============================================================

elif page == "Analytics Lab":
    st.subheader("Analytics Lab")
    st.caption("Explore training patterns from different analytical perspectives.")
    render_active_filters()
    render_analysis_window()

    analysis_mode = st.radio(
        "Analysis",
        ANALYTICS_OPTIONS,
        horizontal=True,
        label_visibility="collapsed",
        key="advanced_analysis_mode",
        on_change=sync_analytics_mode,
    )
    # Defensive sync for restored sessions / hot reloads.
    st.session_state[ANALYTICS_MODE_PERSIST_KEY] = analysis_mode

    # --------------------------------------------------------
    # COVERAGE & MIX
    # --------------------------------------------------------
    if analysis_mode == "Coverage & Mix":
        render_coverage_and_mix(ctx)

    # --------------------------------------------------------
    # REPEAT PATTERNS
    # --------------------------------------------------------
    elif analysis_mode == "Repeat Patterns":
        render_repeat_patterns(ctx)

    # --------------------------------------------------------
    # TIME PATTERNS
    # --------------------------------------------------------
    elif analysis_mode == "Time Patterns":
        render_time_patterns(ctx)

    # --------------------------------------------------------
    # EMPLOYEE DISTRIBUTION
    # --------------------------------------------------------
    elif analysis_mode == "Employee Distribution":
        render_employee_distribution(ctx)

    # --------------------------------------------------------
    # CONCENTRATION / PARETO
    # --------------------------------------------------------
    elif analysis_mode == "Concentration":
        render_concentration(ctx)

    # --------------------------------------------------------
    # COMPARISON LAB
    # --------------------------------------------------------
    elif analysis_mode == "Comparison Lab":
        render_comparison_lab(ctx)

    # --------------------------------------------------------
    # COURSE REVIEW MATRIX
    # --------------------------------------------------------
    elif analysis_mode == "Course Review":
        render_course_review(ctx)


# ============================================================
# DATA INTEGRITY
# ============================================================

elif page == "Data Integrity":
    st.subheader("Data Integrity & Validation")
    st.caption("Scope: **complete loaded dataset** • no page filters are applied.")

    st.markdown("## Pre-Load Validation")
    st.caption(
        "What the preprocessing pipeline checked before any row reached "
        "MySQL. These are process guarantees from that run, not a live query "
        "against the current database."
    )

    st.markdown("### Validation Rules Applied Before Loading")
    st.markdown(
        """
        - Required source columns are checked before transformation.
        - Required project fields must be present and non-missing.
        - Date fields must be parseable.
        - Status values must match the synthetic source domain.
        - Every training record must map to employee, course and organization dimensions.
        - Source-row traceability is retained through `source_row_number`.
        - Status is taken directly from the source field and is not inferred from dates.
        - Course mapping accounts for synthetic identifier ambiguity.
        """
    )

    st.markdown("## Post-Load / Live Database Validation")
    st.caption(
        "Checks are computed from the current MySQL database."
    )

    quality = safe_api_dataframe(
        "/data-integrity/quality",
        message="Could not load data-integrity quality checks from the API.",
    )

    mapping = safe_api_dataframe(
        "/data-integrity/unmapped",
        message="Could not load relational mapping checks from the API.",
    )

    if not quality.empty and not mapping.empty:
        q = quality.iloc[0]
        unmapped = int(mapping.iloc[0]["unmapped_dimension_records"] or 0)

        q1, q2, q3 = st.columns(3)
        q1.metric("Database Records", f"{int(q['records']):,}")
        q2.metric("Unique Source Rows", f"{int(q['unique_source_rows']):,}")
        q3.metric(
            "Duplicate Source Row IDs",
            f"{int(q['duplicate_source_row_ids'] or 0):,}",
        )

        checks = pd.DataFrame(
            [
                {
                    "Check": "Unexpected status records",
                    "Result": int(q["unexpected_statuses"] or 0),
                },
                {
                    "Check": "End date before start date",
                    "Result": int(q["end_before_start"] or 0),
                },
                {
                    "Check": "Missing required loaded fields",
                    "Result": int(q["missing_required_values"] or 0),
                },
                {
                    "Check": "Unmapped dimension references",
                    "Result": unmapped,
                },
            ]
        )
        checks["Validation"] = checks["Result"].apply(
            lambda value: "PASS" if int(value) == 0 else "REVIEW"
        )

        st.markdown("### Core Integrity Checks")
        st.dataframe(
            checks,
            use_container_width=True,
            hide_index=True,
        )

        all_core_ok = (
            int(q["duplicate_source_row_ids"] or 0) == 0
            and (checks["Result"].astype(int) == 0).all()
        )
        if all_core_ok:
            st.success(
                "Core data integrity checks passed for the loaded dataset."
            )
        else:
            st.warning(
                "At least one integrity check requires review. The table above shows "
                "which check is non-zero."
            )


        completed_records = int(q["completed_records"] or 0)
        ongoing_records = int(q["ongoing_records"] or 0)
        not_started_records = int(q["not_started_records"] or 0)
        total_loaded_records = int(q["records"] or 0)
        completed_share = (
            100.0 * completed_records / total_loaded_records
            if total_loaded_records
            else 0.0
        )

        st.markdown("### Source Status Profile")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Completed", f"{completed_records:,}")
        s2.metric("Ongoing", f"{ongoing_records:,}")
        s3.metric("Not Started", f"{not_started_records:,}")
        s4.metric(
            "Completed Share",
            f"{completed_share:.2f}%",
            help=completion_caution("help"),
        )

        if completed_share >= 90:
            st.info(completion_caution("note"))

    st.markdown("### Shared-Code Course Mapping")
    st.caption(
        "Shared course code alone is not assumed to be unique because the "
        "synthetic source contains shared codes associated with multiple course "
        "names. The relational course mapping therefore uses the prepared course "
        "identity logic rather than shared code alone."
    )

    ambiguous = safe_api_dataframe(
        "/data-integrity/ambiguous-course-codes",
        message="Could not load course-code ambiguity checks from the API.",
    )

    ambiguous_count = len(ambiguous)
    largest_ambiguity = (
        int(pd.to_numeric(ambiguous["mapped_courses"]).max())
        if not ambiguous.empty
        else 0
    )

    a1, a2 = st.columns(2)
    a1.metric(
        "Shared Codes Representing Multiple Courses",
        f"{ambiguous_count:,}",
    )
    a2.metric(
        "Largest Ambiguity",
        f"{largest_ambiguity:,} mapped courses / code",
    )

    if not ambiguous.empty:
        st.dataframe(
            ambiguous.rename(
                columns={
                    "course_code": "Shared Course Code",
                    "mapped_courses": "Mapped Courses",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("### Known Source-Data Constraints")
    st.markdown(
        """
        - `Organizasyon` is analyzed as the organization value associated with each source record; fixed employee departmental membership is not inferred.
        - The provided fields do not include an official training-session identifier, so the final prototype does not reconstruct or claim official sessions.
        - Start/end timestamps are treated as recorded timestamps; the prototype does not infer true instructional duration from their difference.
        - Shared course codes can be ambiguous after simulation, so course identity is not based on shared code alone.
        - The source status distribution is highly concentrated in completed records, which limits how informative small completion-rate differences can be.
        - All input records are fictional; displayed analyses are derived from the synthetic source fields and relational mappings.
        """
    )


elif page == "Incomplete Patterns":
    st.subheader("Incomplete Record Patterns")
    render_active_filters()
    render_analysis_window("Future-start records are excluded.")
    st.caption("Incomplete = Ongoing + Not Started. Rankings use incomplete share after a minimum-record filter.")

    min_records = st.slider(
        "Minimum records per course / organization",
        10,
        1000,
        100,
        step=10,
    )
    st.caption("Higher values reduce the influence of very small record bases on percentage rankings.")

    today = date.today()
    baseline_df = safe_api_dataframe(
        "/incomplete/baseline",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": today.isoformat(),
        },
        message="Could not load incomplete-record baseline from the API.",
    )

    total_records = 0
    incomplete_records = 0
    overall_share = 0.0
    if not baseline_df.empty:
        total_records = int(baseline_df.iloc[0]["total_records"] or 0)
        incomplete_records = int(
            baseline_df.iloc[0]["incomplete_records"] or 0
        )
        overall_share = (
            100.0 * incomplete_records / total_records
            if total_records
            else 0.0
        )

    b1, b2, b3 = st.columns(3)
    b1.metric("Historical Records in View", f"{total_records:,}")
    b2.metric("Incomplete Records", f"{incomplete_records:,}")
    b3.metric(
        "Overall Incomplete Share",
        f"{overall_share:.2f}%",
    )
    st.caption(
        f"Courses and organizations are ranked by incomplete share after the "
        f"minimum-record filter (**{min_records:,}** records). Employee reach is not used here."
    )
    st.button(
        "Open Decision Support",
        key="nav_incomplete_patterns_to_decision_support",
        on_click=goto_page,
        args=("Decision Support",),
    )

    # --------------------------------------------------------
    # INCOMPLETE RECORD AGE
    # --------------------------------------------------------
    st.markdown("### Incomplete Records by Record Age")
    st.caption(
        f"Record age is measured from the latest training start date in the "
        f"loaded dataset ({format_scope_date(max_date)}), so this analysis stays "
        "stable even when the app is opened later."
    )

    age_df = safe_api_dataframe(
        "/incomplete/age",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "reference_date": max_date.isoformat(),
        },
        message="Could not calculate incomplete-record age groups through the API.",
    )

    age_order = [
        "Last 7 days",
        "8–30 days",
        "31–90 days",
        "More than 90 days",
    ]
    age_template = pd.DataFrame({"record_age": age_order})

    if age_df.empty:
        age_view = age_template.copy()
        age_view["incomplete_records"] = 0
    else:
        age_df = age_df.copy()
        age_df["incomplete_records"] = pd.to_numeric(
            age_df["incomplete_records"], errors="coerce"
        ).fillna(0).astype(int)
        age_view = age_template.merge(
            age_df,
            on="record_age",
            how="left",
        )
        age_view["incomplete_records"] = (
            age_view["incomplete_records"].fillna(0).astype(int)
        )

    age_cols = st.columns(4)
    for col, row in zip(age_cols, age_view.itertuples(index=False)):
        col.metric(row.record_age, f"{int(row.incomplete_records):,}")

    age_chart = (
        alt.Chart(age_view)
        .mark_bar()
        .encode(
            x=alt.X(
                "record_age:N",
                title="Record Age",
                sort=age_order,
            ),
            y=alt.Y(
                "incomplete_records:Q",
                title="Incomplete Records",
            ),
            tooltip=[
                alt.Tooltip("record_age:N", title="Record Age"),
                alt.Tooltip(
                    "incomplete_records:Q",
                    title="Incomplete Records",
                    format=",",
                ),
            ],
        )
        .properties(height=280)
    )
    st.altair_chart(age_chart, use_container_width=True)

    course_attention = safe_api_dataframe(
        "/incomplete/courses",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": today.isoformat(),
            "min_records": min_records,
        },
        message="Could not load incomplete-course rankings from the API.",
    )

    org_attention = safe_api_dataframe(
        "/incomplete/organizations",
        params={
            **build_api_filter_params(include_status=False, include_course=False),
            "historical_end": today.isoformat(),
            "min_records": min_records,
        },
        message="Could not load incomplete-organization rankings from the API.",
    )

    def prepare_incomplete_view(df):
        if df.empty:
            return df
        result = df.copy()
        result["total_records"] = pd.to_numeric(result["total_records"])
        result["incomplete_records"] = pd.to_numeric(
            result["incomplete_records"]
        )
        result["incomplete_share"] = (
            100.0
            * result["incomplete_records"]
            / result["total_records"]
        ).round(2)
        result["vs_overall_pp"] = (
            result["incomplete_share"] - overall_share
        ).round(2)
        return result.sort_values(
            ["incomplete_share", "total_records"],
            ascending=[False, False],
        ).head(10)

    course_attention = prepare_incomplete_view(course_attention)
    org_attention = prepare_incomplete_view(org_attention)

    observed_max = overall_share
    if not course_attention.empty:
        observed_max = max(
            observed_max,
            float(course_attention["incomplete_share"].max()),
        )
    if not org_attention.empty:
        observed_max = max(
            observed_max,
            float(org_attention["incomplete_share"].max()),
        )
    shared_axis_max = max(1.0, observed_max * 1.15)

    baseline_rule = (
        alt.Chart(pd.DataFrame({"baseline": [overall_share]}))
        .mark_rule(strokeDash=[5, 5])
        .encode(x=alt.X("baseline:Q"))
    )

    left, right = st.columns(2)

    with left:
        st.markdown("### Courses")

        if not course_attention.empty:
            course_attention["label"] = (
                course_attention["course_name"]
                + " ("
                + course_attention["course_code"]
                + ")"
            )

            course_bars = (
                alt.Chart(course_attention)
                .mark_bar()
                .encode(
                    x=alt.X(
                        "incomplete_share:Q",
                        title="Incomplete Share (%)",
                        scale=alt.Scale(domain=[0, shared_axis_max]),
                    ),
                    y=alt.Y("label:N", title=None, sort="-x"),
                    tooltip=[
                        alt.Tooltip("label:N", title="Course"),
                        alt.Tooltip(
                            "total_records:Q",
                            title="Total Records",
                            format=",",
                        ),
                        alt.Tooltip(
                            "incomplete_records:Q",
                            title="Incomplete Records",
                            format=",",
                        ),
                        alt.Tooltip(
                            "incomplete_share:Q",
                            title="Incomplete Share (%)",
                            format=".2f",
                        ),
                        alt.Tooltip(
                            "vs_overall_pp:Q",
                            title="Difference from Overall (pp)",
                            format="+.2f",
                        ),
                    ],
                )
            )
            st.altair_chart(
                (course_bars + baseline_rule).properties(height=350),
                use_container_width=True,
            )

            st.dataframe(
                course_attention[
                    [
                        "course_code",
                        "course_name",
                        "total_records",
                        "incomplete_records",
                        "incomplete_share",
                        "vs_overall_pp",
                    ]
                ].rename(
                    columns={
                        "course_code": "Course Code",
                        "course_name": "Course",
                        "total_records": "Total Records",
                        "incomplete_records": "Incomplete Records",
                        "incomplete_share": "Incomplete Share (%)",
                        "vs_overall_pp": "Difference from Overall (pp)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No courses meet the current minimum-record threshold.")

    with right:
        st.markdown("### Organizations")
        st.caption("Organization values come directly from the training records.")

        if not org_attention.empty:
            org_bars = (
                alt.Chart(org_attention)
                .mark_bar()
                .encode(
                    x=alt.X(
                        "incomplete_share:Q",
                        title="Incomplete Share (%)",
                        scale=alt.Scale(domain=[0, shared_axis_max]),
                    ),
                    y=alt.Y(
                        "organization_name:N",
                        title=None,
                        sort="-x",
                    ),
                    tooltip=[
                        alt.Tooltip(
                            "organization_name:N",
                            title="Organization",
                        ),
                        alt.Tooltip(
                            "total_records:Q",
                            title="Total Records",
                            format=",",
                        ),
                        alt.Tooltip(
                            "incomplete_records:Q",
                            title="Incomplete Records",
                            format=",",
                        ),
                        alt.Tooltip(
                            "incomplete_share:Q",
                            title="Incomplete Share (%)",
                            format=".2f",
                        ),
                        alt.Tooltip(
                            "vs_overall_pp:Q",
                            title="Difference from Overall (pp)",
                            format="+.2f",
                        ),
                    ],
                )
            )
            st.altair_chart(
                (org_bars + baseline_rule).properties(height=350),
                use_container_width=True,
            )

            st.dataframe(
                org_attention[
                    [
                        "organization_name",
                        "total_records",
                        "incomplete_records",
                        "incomplete_share",
                        "vs_overall_pp",
                    ]
                ].rename(
                    columns={
                        "organization_name": "Organization",
                        "total_records": "Total Records",
                        "incomplete_records": "Incomplete Records",
                        "incomplete_share": "Incomplete Share (%)",
                        "vs_overall_pp": "Difference from Overall (pp)",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No organizations meet the current minimum-record threshold.")

    st.caption(
        f"Both charts use the same 0–{shared_axis_max:.1f}% scale. "
        f"The dashed reference line marks the current overall incomplete share "
        f"({overall_share:.2f}%)."
    )


