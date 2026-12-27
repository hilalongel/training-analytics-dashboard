from pathlib import Path
import re
import unicodedata
import pandas as pd

# ------------------------------------------------------------
# Demo Training Monitoring - Step 2 (v2): Data preparation
# Reads the synthetic Excel file and creates four
# normalized CSV files that match our relational database model.
#
# Important:
# - The synthetic course code is NOT assumed to be unique by itself.
# - Course identity uses (course_code + normalized course name).
# - Cosmetic Turkish I/İ/ı/i differences are normalized only for
#   matching; the stored display name remains a source value.
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_ROOT / "data" / "synthetic_training.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "prepared_data"
OUTPUT_DIR.mkdir(exist_ok=True)

EXPECTED_COLUMNS = [
    "Eğitim Kodu",
    "Eğitim",
    "Organizasyon",
    "Sicil Numarası",
    "Eğitime Başlama Tarihi",
    "Eğitimi Bitirme Tarihi",
    "Durum",
]

ALLOWED_STATUSES = {"Tamamlandı", "Devam ediyor", "Başlamadı"}


def fail(message: str) -> None:
    raise ValueError(message)


def normalize_course_name(value: str) -> str:
    """
    Build a comparison key for course names without inventing data.

    Example:
        DİJİTAL  -> DIJITAL
        DIJITAL  -> DIJITAL

    Only matching behavior is normalized. The course_name stored in
    courses.csv is still one of the original source values.
    """
    text = unicodedata.normalize("NFKC", str(value)).strip()
    text = re.sub(r"\s+", " ", text)

    # Treat I variants as the same letter for comparison.
    text = text.translate(
        str.maketrans(
            {
                "İ": "I",
                "ı": "I",
                "i": "I",
            }
        )
    )

    return text.upper()


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Excel file not found: {INPUT_FILE}\n"
            "Put synthetic_training.xlsx inside the project data/ folder."
        )

    #Reading Excel file

    df = pd.read_excel( #excel-> pandas Data Frame -> df
        INPUT_FILE,
        sheet_name=0,
        dtype={
            "Eğitim Kodu": "string",
            "Eğitim": "string",
            "Organizasyon": "string",
            "Sicil Numarası": "string",    #Preserve leading zeros
            "Durum": "string",
        },
        engine="openpyxl",
    )

    df.columns = [str(c).strip() for c in df.columns]

    missing_columns = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    unexpected_columns = [c for c in df.columns if c not in EXPECTED_COLUMNS]

    if missing_columns:
        fail(f"Missing expected columns: {missing_columns}")
    if unexpected_columns:
        print(f"Warning: unused extra columns found: {unexpected_columns}")

    df = df[EXPECTED_COLUMNS].copy()
    df.insert(0, "source_row_number", range(2, len(df) + 2)) #the first data is on second row

   #Cleaning text fields

    text_columns = [
        "Eğitim Kodu",
        "Eğitim",
        "Organizasyon",
        "Sicil Numarası",
        "Durum",
    ]

    for column in text_columns:
        df[column] = df[column].astype("string").str.strip()


     # "" -> missing value

    df[text_columns] = df[text_columns].replace("", pd.NA)

   #Validating dates, missing values and statuses.

    
    df["Eğitime Başlama Tarihi"] = pd.to_datetime(
        df["Eğitime Başlama Tarihi"], errors="coerce" #not a Time
    )
    df["Eğitimi Bitirme Tarihi"] = pd.to_datetime(
        df["Eğitimi Bitirme Tarihi"], errors="coerce" #not a Time
    )



    missing_counts = df[EXPECTED_COLUMNS].isna().sum()  #sum of empty cells
    missing_counts = missing_counts[missing_counts > 0]
    if not missing_counts.empty:
        fail(
            "Missing/invalid values were found:\n"
            + missing_counts.to_string()
        )

    found_statuses = set(df["Durum"].dropna().unique())
    unknown_statuses = found_statuses - ALLOWED_STATUSES
    if unknown_statuses:
        fail(f"Unexpected training statuses found: {sorted(unknown_statuses)}")

    # Course comparison key used only for relational mapping.
    df["_course_name_key"] = df["Eğitim"].map(normalize_course_name)

  #Building dimension tables

    # Employee dimension
    employees = (
        df[["Sicil Numarası"]]
        .drop_duplicates()
        .sort_values("Sicil Numarası", kind="stable")
        .reset_index(drop=True)
        .rename(columns={"Sicil Numarası": "employee_code"})
    )
    employees.insert(0, "employee_id", range(1, len(employees) + 1))

    # Organization dimension
    organizations = (
        df[["Organizasyon"]]
        .drop_duplicates()
        .sort_values("Organizasyon", kind="stable")
        .reset_index(drop=True)
        .rename(columns={"Organizasyon": "organization_name"})
    )
    organizations.insert(0, "organization_id", range(1, len(organizations) + 1))

    # --------------------------------------------------------
    # Course dimension
    # --------------------------------------------------------
    # The synthetic course code is not unique by itself.
    # Therefore course identity is:
    #     (shared course code + normalized course-name key)
    #
    # If two source spellings differ only cosmetically (e.g. I/İ),
    # keep the most frequent original spelling as the display name.
    # --------------------------------------------------------

    course_name_counts = (
        df.groupby(
            ["Eğitim Kodu", "_course_name_key", "Eğitim"],
            dropna=False,
        )
        .size()
        .reset_index(name="source_count")
        .sort_values(
            ["Eğitim Kodu", "_course_name_key", "source_count", "Eğitim"],
            ascending=[True, True, False, True],
            kind="stable",
        )
    )

    canonical_courses = (
        course_name_counts
        .drop_duplicates(["Eğitim Kodu", "_course_name_key"], keep="first")
        [["Eğitim Kodu", "_course_name_key", "Eğitim"]]
        .sort_values(["Eğitim Kodu", "_course_name_key"], kind="stable")
        .reset_index(drop=True)
        .rename(
            columns={
                "Eğitim Kodu": "course_code",
                "Eğitim": "course_name",
            }
        )
    )

    courses = canonical_courses.copy()
    courses.insert(0, "course_id", range(1, len(courses) + 1))

    # Data-quality artifact: source spellings merged into one course.
    variants = (
        course_name_counts.groupby(
            ["Eğitim Kodu", "_course_name_key"],
            as_index=False,
        )
        .agg(
            source_name_count=("Eğitim", "nunique"),
            total_rows=("source_count", "sum"),
        )
    )

    variants = variants[variants["source_name_count"] > 1].copy()

    if not variants.empty:
        variant_details = course_name_counts.merge(
            variants[["Eğitim Kodu", "_course_name_key"]],
            on=["Eğitim Kodu", "_course_name_key"],
            how="inner",
        )
        variant_details = variant_details.rename(
            columns={
                "Eğitim Kodu": "course_code",
                "_course_name_key": "normalized_course_name",
                "Eğitim": "source_course_name",
            }
        )
        variant_details.to_csv(
            OUTPUT_DIR / "course_name_variants.csv",
            index=False,
            encoding="utf-8-sig",
        )

    #Building training_records table

    employee_map = employees.set_index("employee_code")["employee_id"]
    organization_map = organizations.set_index("organization_name")["organization_id"]

    course_map = courses.set_index(
        ["course_code", "_course_name_key"]
    )["course_id"]

    training_records = pd.DataFrame(
        {
            "record_id": range(1, len(df) + 1),
            "employee_id": df["Sicil Numarası"].map(employee_map),
            "organization_id": df["Organizasyon"].map(organization_map),
            "start_datetime": df["Eğitime Başlama Tarihi"],
            "end_datetime": df["Eğitimi Bitirme Tarihi"],
            "status": df["Durum"],
            "source_row_number": df["source_row_number"],
        }
    )

    course_keys = pd.MultiIndex.from_frame(
        df[["Eğitim Kodu", "_course_name_key"]]
    )

    training_records.insert(
        2,
        "course_id",
        course_map.reindex(course_keys).to_numpy(),
    )

    id_columns = ["employee_id", "course_id", "organization_id"]
    if training_records[id_columns].isna().any().any():
        fail("At least one training record could not be mapped to a dimension table.")

    training_records[id_columns] = training_records[id_columns].astype("int64")

    training_records["start_datetime"] = training_records[
        "start_datetime"
    ].dt.strftime("%Y-%m-%d %H:%M:%S.%f")

    training_records["end_datetime"] = training_records[
        "end_datetime"
    ].dt.strftime("%Y-%m-%d %H:%M:%S.%f")

    # The normalization key is internal to preprocessing, not part of
    # the database schema.
    courses = courses.drop(columns=["_course_name_key"])

    #Writing prepared CSV files and quality summary

    employees.to_csv(
        OUTPUT_DIR / "employees.csv",
        index=False,
        encoding="utf-8-sig",
    )

    organizations.to_csv(
        OUTPUT_DIR / "organizations.csv",
        index=False,
        encoding="utf-8-sig",
    )

    courses.to_csv(
        OUTPUT_DIR / "courses.csv",
        index=False,
        encoding="utf-8-sig",
    )

    training_records.to_csv(
        OUTPUT_DIR / "training_records.csv",
        index=False,
        encoding="utf-8-sig",
    )

    duplicate_source_rows = int(df[EXPECTED_COLUMNS].duplicated().sum())
    exact_course_pairs = int(
        df[["Eğitim Kodu", "Eğitim"]].drop_duplicates().shape[0]
    )
    normalized_course_count = len(courses)
    merged_course_variants = exact_course_pairs - normalized_course_count
    status_counts = df["Durum"].value_counts()

    summary_lines = [
        "Demo Training Monitoring - Data Preparation Summary",
        "=" * 48,
        f"Raw training rows: {len(df):,}",
        f"Employees: {len(employees):,}",
        f"Organizations: {len(organizations):,}",
        f"Exact course code + name combinations: {exact_course_pairs:,}",
        f"Courses after cosmetic name normalization: {normalized_course_count:,}",
        f"Cosmetic course-name variants merged: {merged_course_variants:,}",
        f"Exact duplicate raw rows: {duplicate_source_rows:,}",
        "",
        "Status distribution:",
    ]

    for status, count in status_counts.items():
        summary_lines.append(f"- {status}: {count:,}")

    summary_lines.extend(
        [
            "",
            "Validation result: PASSED",
            "All input records are fictional.",
            "Status is taken directly from the synthetic source field.",
            "Course codes are not unique in this synthetic dataset.",
            "Different courses deliberately share some codes.",
            "Cosmetic I/İ/ı/i differences are normalized only for course matching.",
        ]
    )

    summary_text = "\n".join(summary_lines)

    (OUTPUT_DIR / "data_quality_summary.txt").write_text(
        summary_text,
        encoding="utf-8",
    )

    print()
    print(summary_text)
    print()
    print(f"Prepared files saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()