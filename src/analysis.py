"""Exploratory analysis of CPS School Profile data (SY2024-25).

Questions answered (pandas first, then re-answered in SQL in
sql/queries.sql where noted):

Q1. How are schools and enrollment distributed by primary category
    (ES/HS/MS) and by network?
Q2. What share of CPS students are low-income, English learners, and
    students with disabilities (special ed) — district-wide and by
    network?  [SQL Q2]
Q3. Among high schools, how does low-income share relate to graduation
    rate and college enrollment rate?
Q4. Which ZIP codes concentrate the most schools and students?  [SQL Q4]
Q5. How do overall ratings distribute, and how does median low-income
    share vary across rating levels?  [SQL Q5, with a window function]
Q6. Data quality: do the ethnicity subgroup counts sum to the reported
    total enrollment?

Outputs:
- outputs/findings.md   headline numbers (also pasted into README)
- outputs/*.csv         result tables
- figures/*.png         charts
- outputs/cps.db        SQLite database used by the SQL layer

Usage:
    python src/analysis.py
"""

import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleaning import load_clean  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "cps_school_profile_sy2425.csv"
OUT = ROOT / "outputs"
FIG = ROOT / "figures"


def q1_category_and_network(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    by_cat = (
        df.groupby("primary_category")
        .agg(schools=("school_id", "count"), students=("student_count_total", "sum"),
             median_school_size=("student_count_total", "median"))
        .reset_index()
    )
    by_net = (
        df.groupby("network")
        .agg(schools=("school_id", "count"), students=("student_count_total", "sum"))
        .reset_index()
        .sort_values("students", ascending=False)
    )
    return by_cat, by_net


def q2_student_shares(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    total = df["student_count_total"].sum()
    district = pd.DataFrame(
        {
            "group": ["low_income", "english_learners", "special_ed"],
            "students": [
                df["student_count_low_income"].sum(),
                df["student_count_english_learners"].sum(),
                df["student_count_special_ed"].sum(),
            ],
        }
    )
    district["share_of_all_students"] = district["students"] / total

    by_net = (
        df.groupby("network")
        .agg(
            schools=("school_id", "count"),
            students=("student_count_total", "sum"),
            low_income=("student_count_low_income", "sum"),
            english_learners=("student_count_english_learners", "sum"),
            special_ed=("student_count_special_ed", "sum"),
        )
        .reset_index()
    )
    for col in ["low_income", "english_learners", "special_ed"]:
        by_net[f"{col}_share"] = by_net[col] / by_net["students"]
    return district, by_net.sort_values("low_income_share", ascending=False)


def q3_income_vs_outcomes(df: pd.DataFrame) -> pd.DataFrame:
    hs = df[(df["is_high_school"] == True) & df["graduation_rate_school"].notna()].copy()  # noqa: E712
    hs["low_income_band"] = pd.cut(
        hs["low_income_share"].astype(float),
        bins=[0, 0.5, 0.7, 0.85, 1.0],
        labels=["<50%", "50-70%", "70-85%", ">85%"],
        include_lowest=True,
    )
    bands = (
        hs.groupby("low_income_band", observed=True)
        .agg(
            high_schools=("school_id", "count"),
            median_graduation_rate=("graduation_rate_school", "median"),
            median_college_enrollment=("college_enrollment_rate_school", "median"),
        )
        .reset_index()
    )
    corr_grad = hs["low_income_share"].astype(float).corr(hs["graduation_rate_school"])
    corr_college = hs["low_income_share"].astype(float).corr(
        hs["college_enrollment_rate_school"]
    )
    bands.attrs["corr_grad"] = corr_grad
    bands.attrs["corr_college"] = corr_college
    bands.attrs["n_hs"] = len(hs)
    return bands


def q4_zip_concentration(df: pd.DataFrame) -> pd.DataFrame:
    by_zip = (
        df.groupby("zip")
        .agg(schools=("school_id", "count"), students=("student_count_total", "sum"))
        .reset_index()
        .sort_values("students", ascending=False)
    )
    by_zip["student_share"] = by_zip["students"] / by_zip["students"].sum()
    by_zip["cumulative_student_share"] = by_zip["student_share"].cumsum()
    return by_zip


def q5_ratings(df: pd.DataFrame) -> pd.DataFrame:
    ratings = (
        df.groupby("overall_rating")
        .agg(
            schools=("school_id", "count"),
            median_low_income_share=("low_income_share", "median"),
            median_school_size=("student_count_total", "median"),
        )
        .reset_index()
        .sort_values("schools", ascending=False)
    )
    return ratings


def q6_data_quality(df: pd.DataFrame) -> dict:
    flagged = df[df["ethnicity_exceeds_total"] == True]  # noqa: E712
    exact = (df["ethnicity_sum"] == df["student_count_total"]).sum()
    return {
        "schools": len(df),
        "ethnicity_sum_equals_total": int(exact),
        "ethnicity_sum_exceeds_total": int(len(flagged)),
        "missing_graduation_rate": int(df["graduation_rate_school"].isna().sum()),
        "missing_bilingual_services": int(df["bilingual_services"].isna().sum()),
        "duplicate_school_ids": int(df["school_id"].duplicated().sum()),
    }


def make_figures(by_cat, by_net_shares, bands, by_zip) -> list[Path]:
    FIG.mkdir(parents=True, exist_ok=True)
    paths = []

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(by_cat["primary_category"], by_cat["students"], color="#2c6fbb")
    ax.set_title("CPS enrollment by primary category (SY2024-25)")
    ax.set_ylabel("Students")
    for _, r in by_cat.iterrows():
        ax.text(r["primary_category"], r["students"], f"{int(r['students']):,}",
                ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    p = FIG / "enrollment_by_category.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    top = by_net_shares.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(top["network"], top["low_income_share"] * 100, color="#c0392b")
    ax.set_title("Low-income share of students by network (top 12)")
    ax.set_xlabel("Low-income students (% of network enrollment)")
    fig.tight_layout()
    p = FIG / "low_income_share_by_network.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    fig, ax = plt.subplots(figsize=(7, 4))
    x = range(len(bands))
    w = 0.38
    ax.bar([i - w / 2 for i in x], bands["median_graduation_rate"], width=w,
           color="#27864a", label="Median graduation rate")
    ax.bar([i + w / 2 for i in x], bands["median_college_enrollment"], width=w,
           color="#7fb3d5", label="Median college enrollment rate")
    ax.set_xticks(list(x))
    ax.set_xticklabels(bands["low_income_band"].astype(str))
    ax.set_title("High-school outcomes by low-income share band")
    ax.set_xlabel("Low-income share of school enrollment")
    ax.set_ylabel("Rate (%)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    p = FIG / "outcomes_by_income_band.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)

    topz = by_zip.head(15)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(topz["zip"].astype(str), topz["students"], color="#6c3483")
    ax.set_title("Top 15 ZIP codes by CPS enrollment")
    ax.set_xlabel("ZIP code")
    ax.set_ylabel("Students")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    fig.tight_layout()
    p = FIG / "enrollment_by_zip.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    paths.append(p)
    return paths


def load_sqlite(df: pd.DataFrame) -> Path:
    """Load cleaned data into SQLite for the SQL layer.

    Two tables: `schools` (one row per school) and `networks`
    (one row per network) so the SQL can demonstrate a JOIN.
    """
    OUT.mkdir(parents=True, exist_ok=True)
    db_path = OUT / "cps.db"
    schools = df.copy()
    # SQLite has no nullable-boolean / Int64 quirks via to_sql; cast to plain types.
    for col in schools.columns:
        if str(schools[col].dtype) in ("boolean", "Int64", "Float64", "string"):
            schools[col] = schools[col].astype(object).where(schools[col].notna(), None)
    schools["open_for_enrollment_date"] = schools["open_for_enrollment_date"].astype(str)

    networks = (
        df.groupby("network")
        .agg(network_schools=("school_id", "count"),
             network_students=("student_count_total", "sum"))
        .reset_index()
    )
    with sqlite3.connect(db_path) as conn:
        schools.to_sql("schools", conn, if_exists="replace", index=False)
        networks.to_sql("networks", conn, if_exists="replace", index=False)
    return db_path


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load_clean(DATA)
    print(f"Loaded {len(df)} schools, {df['student_count_total'].sum():,} students")

    by_cat, by_net = q1_category_and_network(df)
    district, by_net_shares = q2_student_shares(df)
    bands = q3_income_vs_outcomes(df)
    by_zip = q4_zip_concentration(df)
    ratings = q5_ratings(df)
    dq = q6_data_quality(df)

    by_cat.to_csv(OUT / "q1_by_category.csv", index=False)
    by_net.to_csv(OUT / "q1_by_network.csv", index=False)
    district.to_csv(OUT / "q2_district_shares.csv", index=False)
    by_net_shares.to_csv(OUT / "q2_network_shares.csv", index=False)
    bands.to_csv(OUT / "q3_outcomes_by_income_band.csv", index=False)
    by_zip.to_csv(OUT / "q4_by_zip.csv", index=False)
    ratings.to_csv(OUT / "q5_ratings.csv", index=False)
    df.to_csv(OUT / "schools_clean.csv", index=False)

    figs = make_figures(by_cat, by_net_shares, bands, by_zip)
    db = load_sqlite(df)

    total_students = int(df["student_count_total"].sum())
    top_zip = by_zip.iloc[0]
    n_zip_half = int((by_zip["cumulative_student_share"] <= 0.5).sum()) + 1
    lines = [
        "# Findings (generated by src/analysis.py — do not edit by hand)",
        "",
        f"- Schools: {len(df)}; total enrollment: {total_students:,}.",
        f"- Enrollment by category: "
        + ", ".join(
            f"{r.primary_category} {int(r.students):,} students in {int(r.schools)} schools"
            for r in by_cat.itertuples()
        )
        + ".",
        f"- District-wide shares: low-income {district.loc[0, 'share_of_all_students']:.1%}, "
        f"English learners {district.loc[1, 'share_of_all_students']:.1%}, "
        f"special ed {district.loc[2, 'share_of_all_students']:.1%}.",
        f"- Networks: {df['network'].nunique()} networks; largest by enrollment: "
        f"{by_net.iloc[0]['network']} ({int(by_net.iloc[0]['students']):,} students).",
        f"- High schools with graduation data: {bands.attrs['n_hs']}. "
        f"Correlation(low-income share, graduation rate) = {bands.attrs['corr_grad']:.2f}; "
        f"correlation with college enrollment rate = {bands.attrs['corr_college']:.2f}.",
        f"- ZIP concentration: {df['zip'].nunique()} ZIP codes; top ZIP {top_zip['zip']} "
        f"has {int(top_zip['students']):,} students; the top {n_zip_half} ZIPs hold half of "
        f"all enrollment.",
        f"- Data quality: ethnicity breakdown equals total in "
        f"{dq['ethnicity_sum_equals_total']}/{dq['schools']} schools; exceeds total in "
        f"{dq['ethnicity_sum_exceeds_total']}; graduation rate missing for "
        f"{dq['missing_graduation_rate']} schools (structural: mostly non-high-schools); "
        f"duplicate school_ids: {dq['duplicate_school_ids']}.",
        "",
        "## Q3 detail (median outcomes by low-income band)",
        "",
        bands.to_string(index=False),
        "",
        "## Q5 detail (ratings)",
        "",
        ratings.to_string(index=False),
    ]
    (OUT / "findings.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nFigures: {[str(p) for p in figs]}")
    print(f"SQLite DB: {db}")


if __name__ == "__main__":
    main()
