"""Tests for src/cleaning.py using a small hand-built fixture.

The fixture mimics Socrata's CSV quirks: everything arrives as text,
checkboxes are 'true'/'false' strings (sometimes blank), and one row
has an ethnicity breakdown that exceeds its reported total.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cleaning import clean_schools  # noqa: E402


@pytest.fixture()
def raw() -> pd.DataFrame:
    base = {
        "school_id": ["1", "2", "2", "3"],  # row 3 duplicates school_id 2
        "short_name": [" ALPHA ", "BETA", "BETA", "GAMMA HS"],
        "long_name": ["Alpha Elementary", "Beta Elementary", "Beta Elementary", "Gamma High School"],
        "primary_category": ["ES", "ES", "ES", "HS"],
        "is_high_school": ["false", "false", "false", "true"],
        "is_middle_school": ["true", "false", "false", "false"],
        "is_elementary_school": ["true", "true", "true", "false"],
        "is_pre_school": ["true", "false", "false", "false"],
        "address": ["1 A ST", "2 B ST", "2 B ST", "3 C ST"],
        "city": ["Chicago"] * 4,
        "state": ["Illinois"] * 4,
        "zip": ["60601", "60602", "60602", "60603"],
        "network": ["Network 1", "Network 1", "Network 1", "Network 2"],
        "grades_offered": ["K-8", "K-5", "K-5", "9-12"],
        "attendance_boundaries": ["true", "true", "true", "false"],
        "dress_code": ["false", "true", "true", "false"],
        "title_1_eligible": ["true", "true", "true", "true"],
        "bilingual_services": ["true", "", "", "false"],  # blank = not reported
        "student_count_total": ["100", "200", "200", "400"],
        "student_count_low_income": ["80", "50", "50", "360"],
        "student_count_special_ed": ["10", "20", "20", "40"],
        "student_count_english_learners": ["30", "0", "0", "20"],
        "student_count_black": ["40", "100", "100", "200"],
        "student_count_hispanic": ["50", "80", "80", "150"],
        "student_count_white": ["5", "15", "15", "30"],
        "student_count_asian": ["5", "5", "5", "10"],
        "student_count_native_american": ["0", "0", "0", "0"],
        "student_count_other_ethnicity": ["0", "0", "0", "0"],
        "student_count_asian_pacific": ["0", "0", "0", "0"],
        "student_count_multi": ["0", "0", "0", "15"],  # Gamma: 200+150+30+10+15=405 > 400
        "student_count_hawaiian_pacific": ["0", "0", "0", "0"],
        "student_count_ethnicity_not": ["0", "0", "0", "0"],
        "college_enrollment_rate_school": ["", "", "", "55.5"],
        "graduation_rate_school": ["", "", "", "88.0"],
        "overall_rating": ["Level 1", "Level 2", "Level 2", "Level 1"],
        "rating_status": ["Good Standing"] * 4,
        "school_latitude": ["41.8", "41.9", "41.9", "42.0"],
        "school_longitude": ["-87.6", "-87.7", "-87.7", "-87.8"],
        "open_for_enrollment_date": ["2008-07-01T00:00:00.000"] * 4,
        "school_year": ["School Year 2024-2025"] * 4,
    }
    return pd.DataFrame(base).astype("string")


@pytest.fixture()
def clean(raw) -> pd.DataFrame:
    return clean_schools(raw)


def test_duplicate_school_id_dropped(clean):
    assert clean["school_id"].tolist() == [1, 2, 3]


def test_text_trimmed_and_types(clean):
    assert clean.loc[0, "short_name"] == "ALPHA"
    assert str(clean["student_count_total"].dtype) == "Int64"
    assert clean.loc[0, "student_count_total"] == 100


def test_blank_checkbox_is_na_not_false(clean):
    beta = clean[clean["school_id"] == 2].iloc[0]
    assert pd.isna(beta["bilingual_services"])
    alpha = clean[clean["school_id"] == 1].iloc[0]
    assert alpha["bilingual_services"] == True  # noqa: E712


def test_structural_missing_rates_stay_nan(clean):
    es = clean[clean["primary_category"] == "ES"]
    assert es["graduation_rate_school"].isna().all()
    hs = clean[clean["primary_category"] == "HS"].iloc[0]
    assert hs["graduation_rate_school"] == 88.0


def test_derived_shares(clean):
    alpha = clean[clean["school_id"] == 1].iloc[0]
    assert float(alpha["low_income_share"]) == pytest.approx(0.80)
    assert float(alpha["english_learner_share"]) == pytest.approx(0.30)


def test_ethnicity_exceeds_total_flagged(clean):
    gamma = clean[clean["school_id"] == 3].iloc[0]
    assert gamma["ethnicity_sum"] == 405
    assert gamma["ethnicity_exceeds_total"] == True  # noqa: E712
    alpha = clean[clean["school_id"] == 1].iloc[0]
    assert alpha["ethnicity_exceeds_total"] == False  # noqa: E712


def test_date_parsed(clean):
    assert str(clean["open_for_enrollment_date"].dtype).startswith("datetime64")
    assert clean.loc[0, "open_for_enrollment_date"].year == 2008
