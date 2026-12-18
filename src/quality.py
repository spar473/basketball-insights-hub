"""Data-quality rules for a participant-registration export.

Design principles
-----------------
* Rules are explicit, numbered and documented (see RULES) so an association admin
  can be told *exactly* what is wrong with a record and how to fix it.
* Nothing is silently deleted. Every issue is written to an issue table.
  Only surplus duplicate registrations are excluded from headline counts, and
  they remain visible in the issue table.
* The analytic output contains NO names, emails or dates of birth - only a
  salted-hash person key, an age band and the cleaned categorical fields.
* The rules never see the ground-truth defect log. `evaluate_against_truth`
  scores them against it afterwards.
"""
from __future__ import annotations

import difflib
import hashlib
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime

import pandas as pd

CANONICAL_REGIONS = [
    "Northland", "Auckland", "Waikato", "Bay of Plenty", "Gisborne", "Hawke's Bay", "Taranaki",
    "Manawatū-Whanganui", "Wellington", "Nelson-Marlborough", "Canterbury", "West Coast", "Otago", "Southland",
]
PERSON_KEY_SALT = "bbnz-insights-demo-salt"  # demo salt; a real deployment would keep this out of the repo
VALID_GENDERS = {"Female", "Male", "Another gender", "Undisclosed"}
GENDER_MAP = {"f": "Female", "fem": "Female", "female": "Female", "m": "Male", "male": "Male",
              "other": "Another gender", "another gender": "Another gender", "n/a": "Undisclosed",
              "": "Undisclosed", "undisclosed": "Undisclosed"}

RULES = pd.DataFrame([
    ("DQ01", "Duplicate - same association", "blocking", False, "Same person registered twice in the same season at the same association. Surplus copy excluded from counts."),
    ("DQ02", "Duplicate - different association", "blocking", False, "Same person registered in the same season at two associations. Surplus copy excluded; association to confirm."),
    ("DQ03", "Probable duplicate - name variant", "blocking", False, "Same season plus matching date of birth or email and a near-identical name (typo or spelling variant)."),
    ("DQ04", "Date of birth missing", "major", False, "No date of birth: cannot age-band, deduplicate by DOB or track retention."),
    ("DQ05", "Date of birth impossible", "major", False, "Implied age under 3, over 90, or birth date after the season."),
    ("DQ06", "Date of birth not in ISO format", "minor", True, "Not YYYY-MM-DD (for example DD/MM/YYYY). Parsed day-first and standardised."),
    ("DQ07", "Age outside programme range", "major", False, "Age at season is outside the programme's eligible range. Check DOB or programme."),
    ("DQ08", "Region text non-standard", "minor", True, "Region label differs from the standard list (case, spacing, macrons, abbreviations). Mapped automatically."),
    ("DQ09", "Region conflicts with association", "major", False, "Region on the record differs from the association's region. Association region used for reporting."),
    ("DQ10", "Email invalid or missing", "minor", False, "Email missing or not a valid address: marketing and re-engagement cannot reach this person."),
    ("DQ11", "Marketing consent missing", "major", False, "Consent flag blank. Treated as NO consent for any marketing use until confirmed."),
    ("DQ12", "Registration date outside season", "minor", False, "Registration date year differs from the season year."),
    ("DQ13", "Gender value non-standard", "minor", True, "Value differs from the standard list. Mapped automatically."),
    ("DQ14", "Fee outlier", "major", False, "Fee is negative or more than 3x the programme's standard fee."),
], columns=["rule_id", "rule_name", "severity", "auto_fixable", "description"])

TRUTH_TO_RULE = {
    "DUP_SAME_ASSOC": "DQ01", "DUP_CROSS_ASSOC": "DQ02", "DUP_FUZZY": "DQ03", "DOB_MISSING": "DQ04",
    "DOB_IMPOSSIBLE": "DQ05", "DOB_FORMAT": "DQ06", "AGE_PROGRAMME_MISMATCH": "DQ07", "REGION_NONSTANDARD": "DQ08",
    "REGION_MISMATCH": "DQ09", "EMAIL_INVALID": "DQ10", "CONSENT_MISSING": "DQ11", "DATE_OUT_OF_SEASON": "DQ12",
    "GENDER_NONSTANDARD": "DQ13", "FEE_OUTLIER": "DQ14",
}


# ------------------------------------------------------------------ helpers
def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm_text(s) -> str:
    """Lower-case, accent-free, letters/digits only (single spaces)."""
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return ""
    s = strip_accents(str(s)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


_REGION_LOOKUP = {norm_text(r): r for r in CANONICAL_REGIONS}
_REGION_LOOKUP.update({
    "akl": "Auckland", "tamaki makaurau": "Auckland", "wgtn": "Wellington", "chch": "Canterbury", "bop": "Bay of Plenty",
    "hb": "Hawke's Bay", "hawkes bay": "Hawke's Bay", "manawatu wanganui": "Manawatū-Whanganui",
    "manawatu whanganui": "Manawatū-Whanganui", "nelson marlborough": "Nelson-Marlborough",
})


def norm_region(s) -> str | None:
    key = norm_text(s)
    key = re.sub(r"\bregion$", "", key).strip()
    return _REGION_LOOKUP.get(key)


def parse_dob(s) -> tuple[date | None, str]:
    """Return (date or None, status) where status in ok | missing | dmy | invalid."""
    if s is None or (isinstance(s, float) and pd.isna(s)) or str(s).strip() == "":
        return None, "missing"
    s = str(s).strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            return datetime.strptime(s, "%Y-%m-%d").date(), "ok"
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s):
            return datetime.strptime(s, "%d/%m/%Y").date(), "dmy"
    except ValueError:
        pass
    return None, "invalid"


def valid_email(e) -> bool:
    return bool(isinstance(e, str) and re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", e.strip()))


def age_band(age: float | None) -> str:
    if age is None or pd.isna(age):
        return "Unknown"
    for lo, hi, lab in [(0, 4, "Under 5"), (5, 8, "5-8"), (9, 12, "9-12"), (13, 15, "13-15"), (16, 18, "16-18"),
                        (19, 34, "19-34"), (35, 100, "35+")]:
        if lo <= age <= hi:
            return lab
    return "Unknown"


class _UF:
    def __init__(self):
        self.p: dict[str, str] = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)  # the lowest registration_id is the root


# ------------------------------------------------------------------ main
def run_quality(raw: pd.DataFrame, assoc: pd.DataFrame, prog: pd.DataFrame, name_threshold: float = 0.85):
    """Apply all rules. Returns (clean_registrations, issues, summary_stats)."""
    df = raw.copy()
    df["registration_id"] = df["registration_id"].astype(str)
    for c in ["first_name", "last_name", "dob", "gender", "region_text", "email", "consent_marketing", "registration_date", "programme"]:
        df[c] = df[c].fillna("").astype(str)
    df = df.merge(assoc.rename(columns={"region": "association_region"})[["association_code", "association_region"]], on="association_code", how="left")
    df = df.merge(prog, left_on="programme", right_on="programme_name", how="left")
    issues: list[tuple[str, str, str]] = []

    def add(mask: pd.Series, rule: str, detail=None):
        for rid in df.loc[mask, "registration_id"]:
            issues.append((rid, rule, "" if detail is None else str(detail)))

    # --- date of birth
    parsed = df["dob"].map(parse_dob)
    df["dob_date"] = parsed.map(lambda t: t[0])
    df["dob_status"] = parsed.map(lambda t: t[1])
    df["age_at_season"] = [(s - d.year) if d is not None else None for s, d in zip(df["season"], df["dob_date"])]
    add(df["dob_status"] == "missing", "DQ04")
    add(df["dob_status"].isin(["dmy", "invalid"]), "DQ06")
    imposs = df["age_at_season"].map(lambda a: a is not None and (a < 3 or a > 90))
    add(imposs, "DQ05")
    df["dob_valid"] = df["dob_date"].notna() & ~imposs
    mismatch = df["dob_valid"] & ((df["age_at_season"] < df["min_age"]) | (df["age_at_season"] > df["max_age"]))
    add(mismatch, "DQ07", None)

    # --- region
    mapped = df["region_text"].map(norm_region)
    add(df["region_text"].map(lambda t: t not in CANONICAL_REGIONS), "DQ08")
    add(mapped.notna() & (mapped != df["association_region"]), "DQ09")

    # --- other field rules
    add(~df["email"].map(valid_email), "DQ10")
    add(~df["consent_marketing"].isin(["Y", "N"]), "DQ11")
    reg_year = pd.to_datetime(df["registration_date"], errors="coerce").dt.year
    add(reg_year != df["season"], "DQ12")
    add(~df["gender"].isin(VALID_GENDERS), "DQ13")
    fee = pd.to_numeric(df["fee_paid"], errors="coerce")
    add((fee < 0) | (fee > 3 * df["standard_fee_nzd"]), "DQ14")

    # --- duplicates: block on (season, dob) and (season, email), compare names, cluster, keep lowest id
    df["name_norm"] = (df["first_name"].map(norm_text) + " " + df["last_name"].map(norm_text)).str.strip()
    uf = _UF()
    blocks: dict[tuple, list[int]] = defaultdict(list)
    for i, (season, d, e) in enumerate(zip(df["season"], df["dob_date"], df["email"])):
        if d is not None:
            blocks[("dob", season, d)].append(i)
        if valid_email(e):
            blocks[("email", season, e.strip().lower())].append(i)
    ids, names = df["registration_id"].to_numpy(), df["name_norm"].to_numpy()
    for members in blocks.values():
        if len(members) < 2:
            continue
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                if names[i] == names[j] or difflib.SequenceMatcher(None, names[i], names[j]).ratio() >= name_threshold:
                    uf.union(ids[i], ids[j])
    root_of = {rid: uf.find(rid) for rid in ids if rid in uf.p}
    df["dup_root"] = df["registration_id"].map(root_of)
    df["is_duplicate"] = df["dup_root"].notna() & (df["dup_root"] != df["registration_id"])
    keep = df.set_index("registration_id")
    for rid, root in df.loc[df["is_duplicate"], ["registration_id", "dup_root"]].itertuples(index=False):
        a, b = keep.loc[rid], keep.loc[root]
        if a["name_norm"] != b["name_norm"]:
            rule = "DQ03"
        elif a["association_code"] == b["association_code"]:
            rule = "DQ01"
        else:
            rule = "DQ02"
        issues.append((rid, rule, f"duplicate of {root}"))

    # --- cleaned, privacy-minimised analytic table
    reg_clean = df["region_text"].map(norm_region)
    df["region"] = df["association_region"]  # association region is authoritative for geography
    df["region_reported"] = reg_clean.fillna("Unknown")
    df["gender_std"] = df["gender"].map(lambda g: g if g in VALID_GENDERS else GENDER_MAP.get(norm_text(g), "Undisclosed"))
    df["consent_std"] = df["consent_marketing"].where(df["consent_marketing"].isin(["Y", "N"]), "Unknown")
    df["fee_paid_nzd"] = fee
    df["age_band"] = [age_band(a) if v else "Unknown" for a, v in zip(df["age_at_season"], df["dob_valid"])]
    pk_src = df["first_name"].map(norm_text) + "|" + df["last_name"].map(norm_text) + "|" + df["dob_date"].astype(str)
    df["person_key"] = [
        hashlib.sha256((PERSON_KEY_SALT + s).encode()).hexdigest()[:12] if (v and not dup) else None
        for s, v, dup in zip(pk_src, df["dob_valid"], df["is_duplicate"])
    ]
    df["include_in_age_analysis"] = df["dob_valid"] & ~mismatch
    df["contactable"] = (df["consent_std"] == "Y") & df["email"].map(valid_email) & ~df["is_duplicate"]
    clean = pd.DataFrame({
        "registration_id": df["registration_id"], "association_code": df["association_code"], "season": df["season"],
        "programme_id": df["programme_id"].astype(int), "person_key": df["person_key"],
        "age_at_season": df["age_at_season"].where(df["include_in_age_analysis"]), "age_band": df["age_band"],
        "gender": df["gender_std"], "region": df["region"], "registration_date": df["registration_date"],
        "fee_paid_nzd": df["fee_paid_nzd"], "status": df["status"], "marketing_consent": df["consent_std"],
        "is_duplicate": df["is_duplicate"].astype(int), "contactable": df["contactable"].astype(int), "include_in_age_analysis": df["include_in_age_analysis"].astype(int),
        "data_origin": "synthetic",
    })
    iss = pd.DataFrame(issues, columns=["registration_id", "rule_id", "detail"]).merge(
        RULES[["rule_id", "severity"]], on="rule_id").sort_values(["registration_id", "rule_id"]).reset_index(drop=True)
    return clean, iss, {"n_raw": len(df), "n_duplicates": int(df["is_duplicate"].sum())}


def evaluate_against_truth(issues: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Score each rule against the injected-defect ground truth."""
    rows = []
    for dtype, rule in TRUTH_TO_RULE.items():
        t = set(truth.loc[truth["defect_type"] == dtype, "registration_id"])
        f = set(issues.loc[issues["rule_id"] == rule, "registration_id"])
        tp = len(t & f)
        rows.append({"rule_id": rule, "injected_defect": dtype, "injected": len(t), "flagged": len(f), "true_positives": tp,
                     "recall": tp / len(t) if t else float("nan"), "precision": tp / len(f) if f else float("nan")})
    return pd.DataFrame(rows)
