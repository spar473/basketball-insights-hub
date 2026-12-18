"""Generate the SYNTHETIC datasets for the Basketball Insights Hub.

Everything produced here is fictional. Names, emails, counts, money and
campaign results are random draws from seeded distributions. None of it is
Basketball New Zealand data and none of it should be quoted as fact.

Why synthetic data at all? A registration platform export, campaign reports and
finance ledgers are internal to an organisation. To show how I would clean,
model and report on that kind of data, I generate a stand-in with realistic
mess, and I record exactly which defects I injected (ground truth) so the
quality checks can be tested against a known answer.

Run:  python src/generate_synthetic.py
"""
from __future__ import annotations

import datetime as dt
import difflib
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "synthetic"
VAL = OUT / "_validation"
SEED = 20261211
SEASONS = [2023, 2024, 2025]

# region -> (rough relative weight used ONLY to size synthetic associations, n associations)
REGIONS = {
    "Auckland": (33, 6), "Waikato": (9, 3), "Bay of Plenty": (7, 3), "Wellington": (11, 3),
    "Canterbury": (13, 3), "Otago": (5, 2), "Manawatū-Whanganui": (5, 3), "Northland": (4, 2),
    "Hawke's Bay": (3.5, 2), "Taranaki": (2.5, 1), "Southland": (2, 2),
    "Nelson-Marlborough": (3.5, 3), "Gisborne": (1, 1), "West Coast": (0.6, 1),
}
REGION_ABBREV = {
    "Auckland": ["AKL", "Tāmaki Makaurau"], "Wellington": ["WGTN", "Wellington Region"],
    "Canterbury": ["CHCH", "Canterbury Region"], "Bay of Plenty": ["BOP"],
    "Manawatū-Whanganui": ["Manawatu-Wanganui", "Manawatu Whanganui"],
    "Nelson-Marlborough": ["Nelson Marlborough", "Nelson/Marlborough"],
    "Hawke's Bay": ["Hawkes Bay", "HB"],
}

# (id, name, min_age, max_age, standard_fee_nzd, share)
PROGRAMMES = [
    (1, "Kiwi Hoops", 5, 12, 45, 0.24),
    (2, "Junior League", 9, 14, 95, 0.20),
    (3, "Secondary School", 13, 18, 120, 0.25),
    (4, "Senior Club", 17, 59, 180, 0.15),
    (5, "3x3 Social", 15, 59, 60, 0.08),
    (6, "Masters & Social", 30, 75, 110, 0.08),
]
PROG_RETENTION = {1: 0.58, 2: 0.64, 3: 0.68, 4: 0.60, 5: 0.45, 6: 0.66}

FIRST = ["Aroha", "Liam", "Mia", "Noah", "Olivia", "Jack", "Isla", "Mason", "Ava", "Ethan", "Sophie", "Tane",
         "Hemi", "Maia", "Tamati", "Leilani", "Sione", "Mele", "Fetu", "Losa", "Wiremu", "Kahu", "Anika", "Ravi",
         "Priya", "Arjun", "Mei", "Kai", "Jin", "Seo", "Min", "Hana", "Lucas", "Chloe", "Oliver", "Grace", "Henry",
         "Ruby", "Leo", "Zoe", "Finn", "Ella", "Max", "Lily", "Toby", "Amelia", "Sam", "Jade", "Ari", "Nikau",
         "Rangi", "Tia", "Manu", "Ioane", "Talia", "Daniel", "Hannah", "Joshua", "Emma", "Caleb", "Sarah"]
LAST = ["Smith", "Wilson", "Taylor", "Brown", "Williams", "Walker", "Anderson", "Thompson", "White", "Harris",
        "Ngata", "Tamihana", "Parata", "Rewi", "Hohepa", "Walters", "Pene", "Tuipulotu", "Faleolo", "Leota",
        "Tuilagi", "Matagi", "Patel", "Singh", "Sharma", "Kumar", "Chen", "Wang", "Li", "Zhang", "Kim", "Park",
        "Lee", "Nguyen", "Tran", "Martin", "Clarke", "Hughes", "Mitchell", "Young", "King", "Scott", "Green",
        "Baker", "Adams", "Campbell", "Murray", "Reid", "Stewart", "Robertson", "Ward", "Watson", "Fraser",
        "Kereama", "Tāwhiri", "Mākea", "Pōtae", "Rātana", "Hēnare"]

DEFECT_LOG: list[dict] = []


def log(rid: str, defect_type: str, detail: str = "") -> None:
    DEFECT_LOG.append({"registration_id": rid, "defect_type": defect_type, "detail": detail})


def ascii_fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def eligible(age: int):
    return [p for p in PROGRAMMES if p[2] <= age <= p[3]]


def main() -> None:
    rng = np.random.default_rng(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    VAL.mkdir(parents=True, exist_ok=True)

    # ---------------- associations ----------------
    assoc_rows, code = [], 0
    for region, (w, n) in REGIONS.items():
        for _ in range(n):
            code += 1
            assoc_rows.append({"association_code": f"ASSOC-{code:02d}", "region": region,
                               "size_w": w / n * rng.lognormal(0, 0.35)})
    assoc = pd.DataFrame(assoc_rows)
    poor = set(rng.choice(assoc["association_code"], size=8, replace=False))
    assoc["data_entry_risk"] = np.where(assoc["association_code"].isin(poor), 3.0, 1.0)
    assoc["association_name"] = "Synthetic Association " + assoc["association_code"].str[-2:] + " (" + assoc["region"] + ")"
    assoc[["association_code", "association_name", "region"]].to_csv(OUT / "dim_association.csv", index=False)
    assoc_p = (assoc["size_w"] / assoc["size_w"].sum()).to_numpy()
    codes = assoc["association_code"].to_numpy()
    region_of = dict(zip(assoc["association_code"], assoc["region"]))
    risk_of = dict(zip(assoc["association_code"], assoc["data_entry_risk"]))

    pd.DataFrame(PROGRAMMES, columns=["programme_id", "programme_name", "min_age", "max_age",
                                      "standard_fee_nzd", "share"]).drop(columns="share").to_csv(OUT / "dim_programme.csv", index=False)

    # ---------------- people and seasons ----------------
    new_per_season = {2023: 5200, 2024: 4400, 2025: 4900}
    prog_ids = np.array([p[0] for p in PROGRAMMES])
    prog_share = np.array([p[5] for p in PROGRAMMES])
    prog_by_id = {p[0]: p for p in PROGRAMMES}
    gender_pool = ["Female", "Male", "Another gender", "Undisclosed"]
    gender_p = [0.41, 0.56, 0.01, 0.02]

    base = []
    pid = 0
    for first_season, n_new in new_per_season.items():
        for _ in range(n_new):
            pid += 1
            prog = int(rng.choice(prog_ids, p=prog_share))
            _, _, lo, hi, _, _ = prog_by_id[prog]
            age = int(np.clip(round(lo + (hi - lo) * rng.beta(1.6, 2.4)), lo, hi))
            birth_year = first_season - age
            dob = dt.date(birth_year, 1, 1) + dt.timedelta(days=int(rng.integers(0, 365)))
            fn, ln = rng.choice(FIRST), rng.choice(LAST)
            person = dict(pid=pid, first=fn, last=ln, dob=dob, gender=str(rng.choice(gender_pool, p=gender_p)),
                          home=str(rng.choice(codes, p=assoc_p)),
                          email=f"{ascii_fold(fn).lower()}.{ascii_fold(ln).lower()}{pid}@example.org")
            cur_prog = prog
            for season in SEASONS:
                if season < first_season:
                    continue
                age_s = season - birth_year
                if season > first_season:
                    if rng.random() > PROG_RETENTION[cur_prog]:
                        break
                    if not (prog_by_id[cur_prog][2] <= age_s <= prog_by_id[cur_prog][3]):
                        el = eligible(age_s)
                        if not el:
                            break
                        w = np.array([p[5] for p in el])
                        cur_prog = int(rng.choice([p[0] for p in el], p=w / w.sum()))
                assoc_code = person["home"] if rng.random() > 0.03 else str(rng.choice(codes, p=assoc_p))
                std_fee = prog_by_id[cur_prog][4]
                fee = round(std_fee * float(rng.choice([1.0, 0.5, 0.0, 1.1], p=[0.82, 0.10, 0.03, 0.05])), 2)
                reg_date = dt.date(season, 1, 1) + dt.timedelta(days=int(rng.beta(2, 3) * 225))
                base.append(dict(
                    association_code=assoc_code, season=season, programme_id=cur_prog,
                    programme=prog_by_id[cur_prog][1], first_name=person["first"], last_name=person["last"],
                    dob=person["dob"].isoformat(), gender=person["gender"], region_text=region_of[assoc_code],
                    email=person["email"], consent_marketing=str(rng.choice(["Y", "N"], p=[0.65, 0.35])),
                    registration_date=reg_date.isoformat(), fee_paid=fee,
                    status=str(rng.choice(["Active", "Withdrawn", "Pending"], p=[0.94, 0.04, 0.02])),
                    _std_fee=std_fee, _min_age=prog_by_id[cur_prog][2], _max_age=prog_by_id[cur_prog][3]))

    df = pd.DataFrame(base).sample(frac=1, random_state=SEED).reset_index(drop=True)
    df["registration_id"] = [f"R{i:06d}" for i in range(1, len(df) + 1)]
    n_base = len(df)

    # ---------------- duplicates (copies get later IDs) ----------------
    def typo(s: str) -> str:
        s = list(s)
        k = int(rng.integers(0, 3))
        i = int(rng.integers(1, max(2, len(s) - 1)))
        if k == 0 and len(s) > 3:
            del s[i]
        elif k == 1 and len(s) > 3:
            s[i - 1], s[i] = s[i], s[i - 1]
        else:
            s[i] = str(rng.choice(list("aeioun")))
        return "".join(s)

    copies = []
    next_id = n_base + 1

    def make_copy(row: pd.Series, kind: str) -> dict:
        nonlocal next_id
        c = row.to_dict()
        c["registration_id"] = f"R{next_id:06d}"
        next_id += 1
        d0 = dt.date.fromisoformat(c["registration_date"])
        c["registration_date"] = (d0 + dt.timedelta(days=int(rng.integers(0, 15)))).isoformat()
        if kind in ("DUP_CROSS_ASSOC",) or (kind == "DUP_FUZZY" and rng.random() < 0.5):
            others = [a for a in codes if a != c["association_code"]]
            c["association_code"] = str(rng.choice(others))
            c["region_text"] = region_of[c["association_code"]]
        if kind == "DUP_FUZZY":
            full0 = f"{c['first_name']} {c['last_name']}"
            for _ in range(10):
                if rng.random() < 0.7:
                    nf, nl = c["first_name"], typo(c["last_name"])
                else:
                    nf, nl = typo(c["first_name"]), c["last_name"]
                if difflib.SequenceMatcher(None, ascii_fold(full0).lower(), ascii_fold(f"{nf} {nl}").lower()).ratio() >= 0.88:
                    c["first_name"], c["last_name"] = nf, nl
                    break
            else:
                return {}
        log(c["registration_id"], kind, f"copy of {row['registration_id']}")
        return c

    for kind, rate in [("DUP_SAME_ASSOC", 0.015), ("DUP_CROSS_ASSOC", 0.008), ("DUP_FUZZY", 0.010)]:
        pick = rng.choice(n_base, size=int(n_base * rate), replace=False)
        for i in pick:
            c = make_copy(df.iloc[i], kind)
            if c:
                copies.append(c)
    df = pd.concat([df, pd.DataFrame(copies)], ignore_index=True)

    # ---------------- row-level defects ----------------
    n = len(df)
    q = df["association_code"].map(risk_of).to_numpy()

    # DOB defects: one categorical draw per row so they are mutually exclusive
    u = rng.random(n)
    r_missing, r_imposs, r_format, r_mismatch = 0.035 * q, 0.005 * q, 0.015 * q, 0.008 * q
    cut = np.cumsum(np.vstack([r_missing, r_imposs, r_format, r_mismatch]), axis=0)
    dob_new = df["dob"].copy()
    for i in range(n):
        rid = df.at[i, "registration_id"]
        if u[i] < cut[0, i]:
            dob_new.iat[i] = ""
            log(rid, "DOB_MISSING")
        elif u[i] < cut[1, i]:
            y = int(rng.choice([1900, 1901, 1905, df.at[i, "season"] + 2]))
            dob_new.iat[i] = f"{y}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 28)):02d}"
            log(rid, "DOB_IMPOSSIBLE", dob_new.iat[i])
        elif u[i] < cut[2, i]:
            d = dt.date.fromisoformat(df.at[i, "dob"])
            if d.day > 12:
                dob_new.iat[i] = f"{d.day:02d}/{d.month:02d}/{d.year}"
                log(rid, "DOB_FORMAT", dob_new.iat[i])
        elif u[i] < cut[3, i]:
            age_bad = int(df.at[i, "_max_age"]) + int(rng.integers(4, 10))
            d = dt.date.fromisoformat(df.at[i, "dob"])
            dob_new.iat[i] = dt.date(int(df.at[i, "season"]) - age_bad, d.month, min(d.day, 28)).isoformat()
            log(rid, "AGE_PROGRAMME_MISMATCH", f"age {age_bad} in {df.at[i, 'programme']}")
    df["dob"] = dob_new

    # region defects (exclusive): non-standard text vs wrong region
    u = rng.random(n)
    r_var, r_mis = np.where(q > 1, 0.12, 0.03), 0.005 * q
    for i in range(n):
        rid, reg = df.at[i, "registration_id"], df.at[i, "region_text"]
        if u[i] < r_var[i]:
            options = [reg.lower(), reg.upper(), reg + " ", reg + " Region", ascii_fold(reg)] + REGION_ABBREV.get(reg, [])
            options = [o for o in options if o != reg]
            df.at[i, "region_text"] = str(rng.choice(options))
            log(rid, "REGION_NONSTANDARD", df.at[i, "region_text"])
        elif u[i] < r_var[i] + r_mis[i]:
            df.at[i, "region_text"] = str(rng.choice([r for r in REGIONS if r != reg]))
            log(rid, "REGION_MISMATCH", df.at[i, "region_text"])

    def flag(rate_base, defect, apply):
        pr = np.minimum(rate_base * q, 0.5)
        hit = rng.random(n) < pr
        for i in np.where(hit)[0]:
            apply(i)
            log(df.at[i, "registration_id"], defect)

    def bad_email(i):
        e = df.at[i, "email"]
        df.at[i, "email"] = str(rng.choice([e.replace("@", ""), e.replace(".org", ""), "", e.replace("@", "@@")]))
    flag(0.012, "EMAIL_INVALID", bad_email)

    def blank_consent(i):
        df.at[i, "consent_marketing"] = ""
    flag(0.025, "CONSENT_MISSING", blank_consent)

    def out_of_season(i):
        d = dt.date.fromisoformat(df.at[i, "registration_date"])
        df.at[i, "registration_date"] = d.replace(year=d.year + int(rng.choice([-1, 1]))).isoformat()
    flag(0.004, "DATE_OUT_OF_SEASON", out_of_season)

    gmap = {"Female": ["F", "female", "FEMALE", "Fem"], "Male": ["M", "male", "MALE"],
            "Another gender": ["Other"], "Undisclosed": ["", "N/A"]}
    def odd_gender(i):
        g = df.at[i, "gender"]
        df.at[i, "gender"] = str(rng.choice(gmap[g]))
    flag(0.03, "GENDER_NONSTANDARD", odd_gender)

    def fee_outlier(i):
        df.at[i, "fee_paid"] = round(float(df.at[i, "_std_fee"]) * float(rng.choice([5.0, -1.0])), 2)
    flag(0.003, "FEE_OUTLIER", fee_outlier)

    # shuffle copies in with originals; drop helper columns
    df = df.sample(frac=1, random_state=SEED + 1).reset_index(drop=True)
    cols = ["registration_id", "association_code", "season", "programme", "first_name", "last_name", "dob", "gender",
            "region_text", "email", "consent_marketing", "registration_date", "fee_paid", "status"]
    df[cols].to_csv(OUT / "registrations_export_raw.csv", index=False)
    pd.DataFrame(DEFECT_LOG).to_csv(VAL / "defect_log_groundtruth.csv", index=False)

    # ---------------- campaigns ----------------
    ch = {  # ctr, click->registration, cost per 1000 impressions, weekly impressions base
        "Email": (0.035, 0.085, 3.0, 18000), "Instagram": (0.009, 0.030, 14.0, 140000),
        "Facebook": (0.007, 0.035, 11.0, 90000), "Google Ads": (0.024, 0.050, 22.0, 60000),
        "School outreach": (0.070, 0.110, 0.0, 350), "Club newsletters": (0.050, 0.100, 1.0, 9000),
    }
    audiences = ["Parents of juniors", "Secondary students", "Adults 18-34", "Existing members", "Lapsed members"]
    camp, weekly, cid = [], [], 0
    for _ in range(28):
        cid += 1
        c = str(rng.choice(list(ch)))
        start = dt.date(2025, 1, 6) + dt.timedelta(weeks=int(rng.integers(0, 46)))
        weeks = int(rng.integers(2, 7))
        aud = str(rng.choice(audiences))
        camp.append(dict(campaign_id=f"CMP-{cid:03d}", campaign_name=f"{c} - {aud} ({start:%b})", channel=c,
                         audience=aud, objective=str(rng.choice(["Registration", "Re-engagement"], p=[0.7, 0.3])),
                         start_date=start.isoformat(), end_date=(start + dt.timedelta(weeks=weeks)).isoformat()))
        ctr, cvr, cpm, base_imp = ch[c]
        for w in range(weeks):
            imp = int(base_imp * rng.lognormal(0, 0.3) * (0.92 ** w))
            clicks = int(rng.binomial(imp, min(0.5, ctr * rng.lognormal(0, 0.15))))
            conv = int(rng.binomial(clicks, min(0.9, cvr * rng.lognormal(0, 0.2))))
            spend = round(imp / 1000 * cpm + (250 if c == "School outreach" else 0) + (60 if c == "Email" else 40 if c == "Club newsletters" else 0), 2)
            weekly.append(dict(campaign_id=f"CMP-{cid:03d}", week_start=(start + dt.timedelta(weeks=w)).isoformat(),
                               impressions=imp, clicks=clicks, conversions=conv, spend_nzd=spend))
    pd.DataFrame(camp).assign(data_origin="synthetic").to_csv(OUT / "campaigns.csv", index=False)
    pd.DataFrame(weekly).assign(data_origin="synthetic").to_csv(OUT / "campaign_weekly.csv", index=False)

    # ---------------- web analytics (GA4-style daily export) ----------------
    days = pd.date_range("2025-01-01", "2025-12-31")
    chan_base = {"Organic Search": 700, "Direct": 450, "Paid Search": 150, "Social": 260, "Email": 120, "Referral": 90}
    chan_mobile = {"Organic Search": 0.55, "Direct": 0.45, "Paid Search": 0.60, "Social": 0.82, "Email": 0.62, "Referral": 0.40}
    chan_eng = {"Organic Search": 0.62, "Direct": 0.70, "Paid Search": 0.55, "Social": 0.48, "Email": 0.72, "Referral": 0.60}
    chan_start = {"Organic Search": 1.0, "Direct": 1.0, "Paid Search": 1.2, "Social": 0.6, "Email": 1.5, "Referral": 0.9}
    complete_rate = {"desktop": 0.72, "tablet": 0.60, "mobile": 0.52}
    web = []
    for d in days:
        doy = d.dayofyear
        season_mult = 1 + 0.6 * np.exp(-((doy - 40) / 20) ** 2) + 0.5 * np.exp(-((doy - 150) / 18) ** 2)
        dow = 0.9 if d.dayofweek >= 5 else 1.05
        for chn, bs in chan_base.items():
            tot = max(0, int(rng.poisson(bs * season_mult * dow * rng.lognormal(0, 0.08))))
            m = chan_mobile[chn]
            split = {"mobile": m, "desktop": (1 - m) * 0.92, "tablet": (1 - m) * 0.08}
            for dev, share in split.items():
                s = int(rng.binomial(tot, share))
                eng = int(rng.binomial(s, chan_eng[chn]))
                users = int(s * rng.uniform(0.78, 0.9))
                starts = int(rng.binomial(s, min(0.5, 0.055 * chan_start[chn] * (1 + 0.4 * (season_mult - 1)))))
                done = int(rng.binomial(starts, complete_rate[dev]))
                web.append(dict(date=d.date().isoformat(), channel_group=chn, device=dev, sessions=s,
                                engaged_sessions=eng, active_users=users, registration_starts=starts,
                                registration_completes=done, data_origin="synthetic"))
    pd.DataFrame(web).to_csv(OUT / "web_daily.csv", index=False)

    # ---------------- events and ticketing ----------------
    etypes = {  # n, capacity, sell-through range, (general, student, family) price, online share
        "Secondary Schools Tournament": (6, 1200, (0.55, 0.80), (12, 6, 30), 0.35),
        "National Club Championship": (5, 1800, (0.45, 0.70), (18, 10, 45), 0.50),
        "National League Round": (14, 2200, (0.35, 0.75), (22, 12, 55), 0.55),
        "International Test (home)": (5, 5000, (0.65, 0.95), (35, 20, 90), 0.75),
        "Junior Festival": (6, 800, (0.60, 0.85), (8, 5, 20), 0.30),
    }
    events, tickets, eid = [], [], 0
    for et, (cnt, cap, st, prices, online) in etypes.items():
        for k in range(cnt):
            eid += 1
            date = dt.date(2025, 1, 1) + dt.timedelta(days=int(rng.integers(20, 340)))
            sold_target = int(cap * rng.uniform(*st))
            events.append(dict(event_id=f"EVT-{eid:03d}", event_name=f"{et} #{k + 1}", event_type=et,
                               venue_region=str(rng.choice(list(REGIONS), p=np.array([v[0] for v in REGIONS.values()]) / sum(v[0] for v in REGIONS.values()))),
                               event_date=date.isoformat(), capacity=cap, data_origin="synthetic"))
            for ttype, share, price in [("General", 0.50, prices[0]), ("Student", 0.25, prices[1]),
                                        ("Family", 0.15, prices[2]), ("Complimentary", 0.10, 0)]:
                qty_total = int(sold_target * share * rng.uniform(0.9, 1.1))
                online_q = int(rng.binomial(qty_total, online))
                for chnl, qty in [("Online", online_q), ("Door", qty_total - online_q)]:
                    tickets.append(dict(event_id=f"EVT-{eid:03d}", ticket_type=ttype, sales_channel=chnl,
                                        quantity=qty, unit_price_nzd=price, revenue_nzd=round(qty * price, 2),
                                        data_origin="synthetic"))
    pd.DataFrame(events).to_csv(OUT / "events.csv", index=False)
    tk = pd.DataFrame(tickets)
    tk.to_csv(OUT / "ticket_sales.csv", index=False)

    # ---------------- fan survey ----------------
    ns = 640
    att = rng.choice(["0", "1-2", "3-5", "6+"], size=ns, p=[0.34, 0.31, 0.22, 0.13])
    nps_mu = {"0": 6.1, "1-2": 7.0, "3-5": 7.9, "6+": 8.6}
    reg_names = list(REGIONS)
    reg_p = np.array([v[0] for v in REGIONS.values()]); reg_p = reg_p / reg_p.sum()
    sreg = rng.choice(reg_names, size=ns, p=reg_p)
    remote = {"Southland", "West Coast", "Gisborne", "Northland", "Taranaki", "Nelson-Marlborough"}
    survey = []
    for i in range(ns):
        pr = [0.30, 0.18, 0.18, 0.12, 0.12, 0.10] if sreg[i] not in remote else [0.20, 0.35, 0.15, 0.10, 0.10, 0.10]
        age_band = str(rng.choice(["13-17", "18-24", "25-34", "35-44", "45+"], p=[0.18, 0.22, 0.22, 0.24, 0.14]))
        ch_pref = {"13-17": [0.10, 0.02, 0.05, 0.60, 0.23], "18-24": [0.15, 0.05, 0.10, 0.45, 0.25],
                   "25-34": [0.25, 0.20, 0.25, 0.20, 0.10], "35-44": [0.20, 0.35, 0.30, 0.05, 0.10],
                   "45+": [0.20, 0.40, 0.30, 0.02, 0.08]}[age_band]
        survey.append(dict(
            respondent_id=f"S{i + 1:04d}", survey_date=(dt.date(2025, 6, 1) + dt.timedelta(days=int(rng.integers(0, 90)))).isoformat(),
            region=sreg[i], age_band=age_band, games_attended_last_season=att[i],
            ticket_type=("No ticket" if att[i] == "0" else str(rng.choice(["General", "Student", "Family"], p=[0.5, 0.25, 0.25]))),
            nps_score=int(np.clip(round(rng.normal(nps_mu[att[i]], 1.9)), 0, 10)),
            main_barrier=str(rng.choice(["Cost", "Travel distance", "Time", "Not sure when games are", "Venue facilities", "No barrier"], p=pr)),
            preferred_channel=str(rng.choice(["Facebook", "Email", "Website", "TikTok", "Instagram"], p=ch_pref)),
            data_origin="synthetic"))
    pd.DataFrame(survey).to_csv(OUT / "fan_survey.csv", index=False)

    # ---------------- finance (monthly, calendar 2025, NZD) ----------------
    cats = [
        ("R1", "Government & partner funding", "Revenue", 2_300_000), ("R2", "Sponsorship", "Revenue", 1_100_000),
        ("R3", "Participation levies & fees", "Revenue", 950_000), ("R4", "Ticketing", "Revenue", 0),
        ("R5", "Merchandise", "Revenue", 180_000), ("R6", "Other income", "Revenue", 120_000),
        ("E1", "Staffing", "Expense", 2_100_000), ("E2", "Events delivery", "Expense", 1_050_000),
        ("E3", "High performance programmes", "Expense", 1_300_000), ("E4", "Marketing & digital", "Expense", 550_000),
        ("E5", "Technology & platforms", "Expense", 420_000), ("E6", "Admin & governance", "Expense", 380_000),
    ]
    pd.DataFrame(cats, columns=["category_id", "category_name", "category_type", "annual_budget_nzd"]).drop(columns="annual_budget_nzd") \
        .to_csv(OUT / "dim_finance_category.csv", index=False)
    ev = pd.DataFrame(events)
    ev["month"] = ev["event_date"].str[:7]
    tk_m = tk.merge(ev[["event_id", "month"]], on="event_id").groupby("month")["revenue_nzd"].sum()
    months = [f"2025-{m:02d}" for m in range(1, 13)]
    season_w = np.array([1.5, 1.6, 1.2, 0.9, 1.0, 1.1, 0.8, 0.7, 0.7, 0.6, 0.5, 0.4]); season_w = season_w / season_w.sum()
    q_w = np.array([0.0, 0.0, 0.45, 0, 0, 0.0, 0.4, 0, 0, 0.15, 0, 0])
    fin = []
    for cid_, cname, ctype, annual in cats:
        for mi, m in enumerate(months):
            if cid_ == "R2":
                budget = annual * [0.30, 0.0, 0.0, 0.25, 0.0, 0.0, 0.25, 0.0, 0.0, 0.20, 0.0, 0.0][mi]
                actual = budget * 0.92 * rng.uniform(0.97, 1.03)
            elif cid_ == "R3":
                budget = annual * season_w[mi]
                actual = budget * 1.05 * rng.uniform(0.95, 1.05)
            elif cid_ == "R4":
                act = float(tk_m.get(m, 0.0))
                budget = act * 1.12 if act else 0.0
                actual = act
            elif cid_ == "R5":
                budget = annual / 12 * (1.4 if mi in (1, 5, 11) else 0.85)
                actual = budget * rng.uniform(0.85, 1.05)
            elif cid_ == "E2":
                budget = annual * season_w[mi]
                actual = budget * (1.12 if mi in (6, 7, 8) else 1.0) * rng.uniform(0.97, 1.03)
            elif cid_ == "E4":
                budget = annual * season_w[mi] * 0.5 + annual / 12 * 0.5
                actual = budget * 0.90 * rng.uniform(0.95, 1.05)
            elif cid_ == "E5":
                budget = annual / 12
                actual = budget * (1.35 if mi == 4 else 1.04) * rng.uniform(0.98, 1.02)
            else:
                budget = annual / 12
                actual = budget * rng.uniform(0.97, 1.03)
            fin.append(dict(month=m, category_id=cid_, budget_nzd=round(budget, 2), actual_nzd=round(actual, 2), data_origin="synthetic"))
    pd.DataFrame(fin).to_csv(OUT / "finance_monthly.csv", index=False)

    print(f"registrations_export_raw.csv: {len(df):,} rows (incl. {len(copies)} duplicate copies)")
    print(f"defect log: {len(DEFECT_LOG):,} injected defects")
    print(f"campaign_weekly: {len(weekly)} rows | web_daily: {len(web):,} rows | tickets: {len(tk)} lines | survey: {ns}")


if __name__ == "__main__":
    main()
