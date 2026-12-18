"""Tests for the Active NZ + Stats NZ real-data layer. Real figures stay apart from synthetic ones."""
import re
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import build_db
import real_active_nz as anz
import real_adapters
import run_queries
from real_adapters import RealDataError, load_population

REAL_TABLES = ["fact_real_active_nz_rate", "fact_real_active_nz_profile", "fact_real_population"]
SYNTHETIC = ["fact_registration", "dim_association", "dim_programme", "dq_issue", "fact_campaign_week", "fact_web_daily",
             "fact_ticket_sales", "fact_survey", "fact_finance_month", "dim_event", "dim_campaign"]


@pytest.fixture(scope="module")
def extracts():
    got = anz.load_extracts()
    if got is None:
        pytest.skip("Active NZ extract CSVs not present")
    return got


@pytest.fixture(scope="module")
def real_db():
    build_db.main()
    con = sqlite3.connect(build_db.DB)
    yield con
    con.close()


# ---- Active NZ extract ---------------------------------------------------------------------------------------------
def test_basketball_values_match_the_workbook_cells_read_by_hand(extracts):
    rates, _ = extracts
    b = rates[(rates.activity == "Basketball") & (rates.year == 2023)].set_index(["population_group", "period"])
    # read directly from the 2023 workbook: young people last 7 days, adults last 12 months, adults last 7 days
    assert (b.loc[(anz.YP, "last_7_days"), "rate"], b.loc[(anz.YP, "last_7_days"), "unweighted_base"]) == (0.119, 5890)
    assert (b.loc[(anz.AD, "last_12_months"), "rate"], b.loc[(anz.AD, "last_12_months"), "unweighted_base"]) == (0.048, 15836)
    assert (b.loc[(anz.AD, "last_7_days"), "rate"], b.loc[(anz.AD, "last_7_days"), "unweighted_base"]) == (0.013, 15674)
    yp = rates[(rates.activity == "Basketball") & (rates.population_group == anz.YP)].sort_values("year")
    assert yp["rate"].tolist() == [0.12, 0.127, 0.117, 0.111, 0.124, 0.119]


def test_rates_are_sane_and_traceable(extracts):
    rates, _ = extracts
    assert sorted(rates["year"].unique()) == anz.YEARS and 2020 not in set(rates["year"])
    assert rates["activity"].nunique() == 10 and rates["source_cell"].str.contains("!").all()
    ok = rates.dropna(subset=["rate"])
    assert ok["rate"].between(0, 1).all()
    assert (ok["ci95_low"] <= ok["rate"]).all() and (ok["rate"] <= ok["ci95_high"]).all()
    assert rates.loc[rates["rate"].isna(), ["ci95_low", "ci95_high"]].isna().all().all()   # '-' / '*' never become 0
    assert not rates.duplicated(["population_group", "period", "activity", "year"]).any()


def test_committed_extract_matches_a_fresh_read_of_the_workbook(extracts):
    if not anz.XLSX.exists():
        pytest.skip("workbook not on this machine (it is not committed)")
    fresh_rates, fresh_profile = anz.extract()
    rates, profile = extracts
    for fresh, committed in [(fresh_rates, rates), (fresh_profile, profile)]:
        pd.testing.assert_frame_equal(fresh.fillna("").reset_index(drop=True), committed.fillna("").reset_index(drop=True), check_dtype=False)


def test_rollup_rows_equal_the_rows_they_combine(extracts):
    _, p = extracts
    d = p[p.year == 2023].set_index(["population_group", "category"])["share"]
    assert d[(anz.YP, "Aktive")] == pytest.approx(sum(d[(anz.YP, c)] for c in ["Harbour Sport", "Auckland", "Counties Manukau Sport", "Sport Waitakere"]), abs=0.002)
    assert d[(anz.AD, "Auckland combined")] == pytest.approx(sum(d[(anz.AD, c)] for c in ["North Harbour", "Auckland", "Counties Manukau", "Waitakere"]), abs=0.002)
    assert d[(anz.YP, "Tamariki: 5 to 11 years")] == pytest.approx(d[(anz.YP, "5 to 7 years")] + d[(anz.YP, "8 to 11 years")], abs=0.002)
    assert d[(anz.YP, "Rangatahi: 12 to 17 years")] == pytest.approx(d[(anz.YP, "12 to 14 years")] + d[(anz.YP, "15 to 17 years")], abs=0.002)
    assert p[p.category.isin(["Aktive", "Auckland combined", "NET North Island"])]["is_rollup"].eq(1).all()


def test_profile_blocks_add_up_once_rollups_are_excluded(extracts):
    _, p = extracts
    base = p[(p.year == 2023) & (p.is_rollup == 0)]
    for (pop, dim), g in base.groupby(["population_group", "dimension"]):
        assert g["share"].sum() == pytest.approx(1.0, abs=0.01), (pop, dim)


def test_workbook_layout_changes_fail_loudly(tmp_path, monkeypatch):
    bad = tmp_path / "rates.csv"
    pd.DataFrame([{c: 1 for c in anz.RATE_COLS}]).drop(columns=["rate"]).to_csv(bad, index=False)
    monkeypatch.setattr(anz, "RATES_CSV", bad)
    with pytest.raises(anz.ActiveNZError, match="missing columns"):
        anz.load_extracts()
    with pytest.raises(anz.ActiveNZError, match="expected survey years"):
        anz.header_years([[], [], [], [], [2017, 2018, 2019, 2020, 2021, 2022]], 0)
    with pytest.raises(anz.ActiveNZError, match="not found"):
        anz.find_row([["something else"]], "Basketball")


# ---- Stats NZ population -------------------------------------------------------------------------------------------
def test_population_file_loads_and_is_internally_consistent():
    pop = load_population()
    if pop is None:
        pytest.skip("population file absent")
    assert sorted(pop["year"].unique()) == [1996, 2001, 2006, 2013, 2018, 2023, 2024, 2025]   # NOT every year
    nz = pop[(pop.region == "New Zealand") & (pop.sex == "Total") & (pop.year == 2023)].set_index("age_group")["population"]
    five = ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64",
            "65-69", "70-74", "75-79", "80-84", "85-89", "90-*"]
    assert abs(nz[five].sum() - nz["total"]) <= 200          # published figures are rounded to 10s
    assert abs(nz[["0-14", "15-39", "40-64", "65-*"]].sum() - nz["total"]) <= 200
    assert pop["is_provisional"].eq(pop["year"].eq(2025).astype(int)).all()


@pytest.mark.parametrize("edit, message", [
    (lambda d: d.drop(columns=["Value"]), "missing columns"),
    (lambda d: d.assign(Value=-1), "negative"),
    (lambda d: pd.concat([d, d.head(1)]), "duplicate"),
    (lambda d: d.assign(Sex="Other"), "unexpected Sex"),
])
def test_population_bad_files_fail_loudly(tmp_path, edit, message):
    raw = pd.read_csv(real_adapters.POPULATION_FILE, encoding="utf-8-sig")
    if not len(raw):
        pytest.skip("no population file")
    f = tmp_path / "pop.csv"
    edit(raw.head(50)).to_csv(f, index=False)
    with pytest.raises(RealDataError, match=message):
        load_population(f)


# ---- database and queries ------------------------------------------------------------------------------------------
def test_real_tables_are_real_only_and_never_linked_to_synthetic_tables(real_db):
    for t in REAL_TABLES:
        assert real_db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] > 0
        assert real_db.execute(f"SELECT COUNT(*) FROM {t} WHERE data_origin <> 'real'").fetchone()[0] == 0
        assert not list(real_db.execute(f"PRAGMA foreign_key_list({t})"))
    text = (build_db.ROOT / "sql" / "analysis.sql").read_text()
    for name, sql in run_queries.parse_queries(text).items():
        if name.startswith(("q24", "q25", "q26")):
            assert not any(re.search(rf"\b{t}\b", sql) for t in SYNTHETIC), f"{name} touches a synthetic table"


def test_q24_matches_an_independent_calculation_and_has_no_invented_years(real_db):
    q = run_queries.run_all()["q24_real_basketball_participation_trend"]
    assert set(q.loc[q.est_players.notna(), "year"]) == {2018, 2023}      # the only survey years with a population year
    pop = pd.read_csv(real_adapters.POPULATION_FILE, encoding="utf-8-sig")
    nz = pop[(pop.Region == "New Zealand") & (pop.Sex == "Total") & (pop["Year as at 30 June"] == 2023)].set_index("Age group")["Value"]
    young = nz["5-9"] + nz["10-14"] + 0.6 * nz["15-19"]
    adult = nz["total"] - (nz["0-4"] + young)
    r = q[(q.year == 2023)].set_index(["population_group", "period"])
    assert r.loc[(anz.YP, "last_7_days"), "population_estimate"] == pytest.approx(young)
    assert r.loc[(anz.AD, "last_12_months"), "population_estimate"] == pytest.approx(adult)
    assert r.loc[(anz.YP, "last_7_days"), "est_players"] == round(0.119 * young / 1000) * 1000
    assert r.loc[(anz.AD, "last_12_months"), "est_players"] == round(0.048 * adult / 1000) * 1000
    assert (q["est_players_low"].dropna() <= q["est_players"].dropna()).all()


def test_q25_basketball_is_second_of_ten_team_sports_in_every_group(real_db):
    q = run_queries.run_all()["q25_real_team_ball_sport_rank_2023"]
    assert q.groupby(["population_group", "period"]).size().eq(10).all()
    b = q[q.activity == "Basketball"].set_index(["population_group", "period"])["rank_among_ten"]
    assert (b == 2).all() and len(b) == 3
    top = q[q.rank_among_ten == 1]
    assert set(top["activity"]) == {"Football/Soccer"}


def test_q26_excludes_rollups_and_is_labelled_as_a_profile(real_db):
    q = run_queries.run_all()["q26_real_basketball_player_profile_2023"]
    assert not q["category"].isin(["Aktive", "Auckland combined", "Tamariki: 5 to 11 years"]).any()
    assert not q["category"].str.upper().str.startswith("NET").any()
    g = q[(q.dimension == "gender") & (q.population_group == anz.YP)]["share"].sum()
    assert g == pytest.approx(1.0, abs=0.01)
