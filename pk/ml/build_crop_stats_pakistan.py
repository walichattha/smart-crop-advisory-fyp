"""
Build the Pakistan district crop-statistics dataset from the transcribed MNFSR tables
and validate it against the published provincial / national totals.

Run from the project root:  python ml/build_crop_stats_pakistan.py
Input : data/raw/mnfsr_2023_24_part1.txt, part2.txt
Output: data/processed/01_crop_statistics_pakistan.csv (long format)
        data/processed/01_validation_report.txt
Source: Ministry of National Food Security & Research, "Crops Area & Production (District wise) 2023-24".
Nothing is estimated. Values are as published; suspicious values are FLAGGED, never changed.
"""
from pathlib import Path
import numpy as np
import pandas as pd

RAW, OUT = Path("data/raw"), Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)
FILES = ["mnfsr_2023_24_part1.txt", "mnfsr_2023_24_part2.txt"]
YEARS = ["2022-23", "2023-24"]
LINT_KG_PER_BALE = 170  # as stated in the CRS tables ("1 bale = 170 kg lint")

# published short names -> full district names (anything not listed is kept as published)
NAMES = {
    "M.B. Din": "Mandi Bahauddin", "M. Garh": "Muzaffargarh", "D.G. Khan": "Dera Ghazi Khan",
    "D.Ikhan": "Dera Ismail Khan", "T.M.Khan": "Tando Muhammad Khan", "N. Feroze": "Naushahro Feroze",
    "Rahimyar Khan": "Rahim Yar Khan", "Muree": "Murree", "Sawabi": "Swabi", "Bunir": "Buner",
    "Charsada": "Charsadda", "Bajour": "Bajaur", "Muhmand": "Mohmand", "Oriakzai": "Orakzai",
    "Torgar": "Torghar", "Nushki": "Nushki", "K. Abdullah": "Killa Abdullah", "Musa Khail": "Musakhel",
    "Kambar Shahdat Kot": "Kambar Shahdadkot", "Shaheed Benazir Abad": "Shaheed Benazirabad",
    "Panjgoor": "Panjgur", "N. Waziristan": "North Waziristan", "S. Waziristan": "South Waziristan",
    "SD Bannu": "Sub-Division Bannu", "SD D.I. Khan": "Sub-Division D.I. Khan",
    "SD Hassan Khel": "Sub-Division Hassan Khel", "SD Kohat": "Sub-Division Kohat",
}
# plausible yield ranges used only to FLAG rows (t/ha; cotton = kg lint/ha)
RANGE = {"wheat": (0.3, 6.0), "rice": (0.3, 7.0), "maize": (0.5, 12.0),
         "sugarcane": (20.0, 120.0), "cotton": (50.0, 1500.0)}


def parse():
    rows, totals = [], []
    crop = prov = None
    for f in FILES:
        for line in (RAW / f).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("@crop"):
                crop = line.split()[1]
            elif line.startswith("@prov"):
                prov = line[len("@prov "):]
            elif line.startswith("@zero"):
                for n in line[len("@zero "):].split(";"):
                    rows.append((crop, prov, n.strip(), 0.0, 0.0, 0.0, 0.0, True))
            elif line.startswith("@total"):
                totals.append((crop, prov, *map(float, line.split()[1:])))
            elif line.startswith("@pakistan"):
                totals.append((crop, "PAKISTAN", *map(float, line.split()[1:])))
            else:
                parts = line.split()
                name, nums = " ".join(parts[:-4]), list(map(float, parts[-4:]))
                rows.append((crop, prov, name, *nums, False))
    wide = pd.DataFrame(rows, columns=["crop", "province", "district_source",
                                       "a22", "a23", "p22", "p23", "published_zero"])
    tot = pd.DataFrame(totals, columns=["crop", "province", "a22", "a23", "p22", "p23"])
    return wide, tot


def validate(wide, tot, report):
    report.append("CHECK 1: sum of districts vs published provincial total (tolerance 1% or 0.5 units)")
    bad = 0
    for _, t in tot[tot.province != "PAKISTAN"].iterrows():
        s = wide[(wide.crop == t.crop) & (wide.province == t.province)][["a22", "a23", "p22", "p23"]].sum()
        for c in ["a22", "a23", "p22", "p23"]:
            diff = s[c] - t[c]
            if abs(diff) > max(0.5, 0.01 * abs(t[c])):
                bad += 1
                report.append(f"  MISMATCH {t.crop:9s} {t.province:18s} {c}: districts={s[c]:10.2f} published={t[c]:10.2f} diff={diff:+.2f}")
    report.append(f"  -> {bad} mismatch(es)")
    report.append("CHECK 2: sum of provincial totals vs published Pakistan total")
    bad = 0
    for _, t in tot[tot.province == "PAKISTAN"].iterrows():
        s = tot[(tot.crop == t.crop) & (tot.province != "PAKISTAN")][["a22", "a23", "p22", "p23"]].sum()
        for c in ["a22", "a23", "p22", "p23"]:
            diff = s[c] - t[c]
            if abs(diff) > max(0.5, 0.01 * abs(t[c])):
                bad += 1
                report.append(f"  MISMATCH {t.crop:9s} PAKISTAN {c}: provinces={s[c]:10.2f} published={t[c]:10.2f} diff={diff:+.2f}")
    report.append(f"  -> {bad} mismatch(es)")


def main():
    wide, tot = parse()
    report = ["Pakistan crop statistics - build report", f"rows parsed (district x crop): {len(wide)}"]
    validate(wide, tot, report)

    long = []
    for y, (a, p) in zip(YEARS, [("a22", "p22"), ("a23", "p23")]):
        d = wide[["crop", "province", "district_source", "published_zero"]].copy()
        d["district"] = d.district_source.map(NAMES).fillna(d.district_source)
        d["year"] = y
        d["area_000ha"] = wide[a]
        d["production"] = wide[p]
        long.append(d)
    df = pd.concat(long, ignore_index=True)
    df["production_unit"] = np.where(df.crop == "cotton", "000 bales", "000 tonnes")
    area = df.area_000ha.where(df.area_000ha > 0)
    df["yield"] = np.where(df.crop == "cotton", df.production * LINT_KG_PER_BALE / area, df.production / area)
    df["yield"] = df["yield"].round(3)
    df["yield_unit"] = np.where(df.crop == "cotton", "kg lint/ha (computed)", "t/ha (computed)")
    lo = df.crop.map(lambda c: RANGE[c][0]); hi = df.crop.map(lambda c: RANGE[c][1])
    df["flag_yield_range"] = (df["yield"] < lo) | (df["yield"] > hi)
    df["flag_area_prod_inconsistent"] = ((df.area_000ha == 0) & (df.production > 0)) | ((df.area_000ha > 0) & (df.production == 0))
    df["source"] = "MNFSR Crops Area & Production (District wise) 2023-24"
    df = df.sort_values(["crop", "province", "district", "year"]).reset_index(drop=True)
    df.to_csv(OUT / "01_crop_statistics_pakistan.csv", index=False)

    report.append(f"output rows: {len(df)}  | districts: {df.district.nunique()}  | crops: {sorted(df.crop.unique())}")
    report.append(f"rows published as zero (crop not grown / negligible): {int(df.published_zero.sum())}")
    f1 = df[df.flag_yield_range & ~df.published_zero]
    report.append(f"FLAG yield outside plausible range: {len(f1)}")
    for _, r in f1.iterrows():
        report.append(f"  {r.crop:9s} {r.province:18s} {r.district:22s} {r.year}  area={r.area_000ha:8.2f}  prod={r.production:9.2f}  yield={r['yield']:8.2f}")
    f2 = df[df.flag_area_prod_inconsistent]
    report.append(f"FLAG area/production inconsistent (one is zero): {len(f2)}")
    for _, r in f2.iterrows():
        report.append(f"  {r.crop:9s} {r.province:18s} {r.district:22s} {r.year}  area={r.area_000ha:8.2f}  prod={r.production:9.2f}")
    report.append("NOTE: Cotton production is in thousand bales; yield is computed as kg lint/ha with 170 kg per bale.")
    (OUT / "01_validation_report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
