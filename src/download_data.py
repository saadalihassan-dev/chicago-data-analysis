"""Download CPS School Profile data (SY2024-25) from the City of Chicago open data portal.

Dataset: Chicago Public Schools - School Profile Information SY2425
Source:  https://data.cityofchicago.org/d/3dhs-m3w4
API:     Socrata SODA endpoint https://data.cityofchicago.org/resource/3dhs-m3w4.csv

We request only the columns this project uses (via SoQL $select) so the
download stays small. The full dataset has 652 rows and ~100 columns.

Usage:
    python src/download_data.py            # writes data/cps_school_profile_sy2425.csv
"""

from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATASET_ID = "3dhs-m3w4"
BASE_URL = f"https://data.cityofchicago.org/resource/{DATASET_ID}.csv"

# Columns used by the analysis. Socrata field names are snake_case.
COLUMNS = [
    "school_id",
    "short_name",
    "long_name",
    "primary_category",  # ES / HS / MS
    "is_high_school",
    "is_middle_school",
    "is_elementary_school",
    "is_pre_school",
    "address",
    "city",
    "state",
    "zip",
    "network",
    "grades_offered",
    "attendance_boundaries",
    "dress_code",
    "title_1_eligible",
    "bilingual_services",
    "student_count_total",
    "student_count_low_income",
    "student_count_special_ed",
    "student_count_english_learners",
    "student_count_black",
    "student_count_hispanic",
    "student_count_white",
    "student_count_asian",
    "student_count_native_american",
    "student_count_other_ethnicity",
    "student_count_asian_pacific",
    "student_count_multi",
    "student_count_hawaiian_pacific",
    "student_count_ethnicity_not",
    "college_enrollment_rate_school",
    "graduation_rate_school",
    "overall_rating",
    "rating_status",
    "school_latitude",
    "school_longitude",
    "open_for_enrollment_date",
    "school_year",
]

OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "cps_school_profile_sy2425.csv"


def build_url(limit: int = 50000) -> str:
    """Build the SODA CSV URL with a $select for our columns."""
    params = {"$select": ",".join(COLUMNS), "$limit": str(limit), "$order": "school_id"}
    return f"{BASE_URL}?{urlencode(params)}"


def download(url: str, out_path: Path = OUT_PATH) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "cps-data-analysis/1.0 (portfolio project)"})
    with urlopen(req, timeout=120) as resp:
        data = resp.read()
    out_path.write_bytes(data)
    return out_path


if __name__ == "__main__":
    url = build_url()
    print(f"Downloading: {url}")
    path = download(url)
    print(f"Saved {path.stat().st_size:,} bytes to {path}")
