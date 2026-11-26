#!/usr/bin/env python3
"""Archive a Health Connect export and rebuild a person's daily summaries from all archived exports.

    python3 .agents/skills/health-connect-import/hc.py <Name> <export.json> [--dry-run]
    python3 .agents/skills/health-connect-import/hc.py <Name> --rebuild [--dry-run]

Contacts no hosts. Standard library only; run from the repo root.

An export is the JSON file argusRemote's `health-data` tool writes (format
`argus-remote health_data 1`, ~/projects/argusRemote/docs/health-data.md). The script copies it,
read-only, to the protected drive and symlinks it into people/<Name>/data/health-connect/ with its
checksum in SHA256SUMS (DATA.md). An export already archived (same SHA-256) isn't copied again.

It then rebuilds people/<Name>/data/activity.csv, heart.csv, exercise.csv, weight.csv and sleep.csv
(each documented in docs/people/data/) from every archived export: records are merged by Health
Connect `id` (the latest `lastModified` wins), and a day (or workout) is written only when the
exports of its type together cover all of it. --dry-run archives nothing and prints the tables
instead of writing them.
"""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import protected as drive  # noqa: E402  (where and how exports are kept on the protected drive)

FORMAT = "argus-remote health_data 1"
WEIGHT_COLUMNS = ["time", "kg", "app", "method"]
ACTIVITY_COLUMNS = ["date", "steps", "watch_steps", "phone_steps", "watch_hours", "total_kcal", "utc_offset"]
HEART_COLUMNS = ["date", "resting_hr", "hrv_rmssd", "hrv_samples", "hr_min", "hr_max", "hr_minutes",
                 "max_hr", "moderate_min", "vigorous_min", "utc_offset"]
EXERCISE_COLUMNS = ["date", "start", "duration_min", "type", "title", "avg_hr", "max_hr", "hr_minutes",
                    "watch_steps", "utc_offset"]
SLEEP_COLUMNS = ["date", "bedtime", "waketime", "in_bed_min", "asleep_min", "awake_min",
                 "light_min", "deep_min", "rem_min", "sessions"]

# Which source each app that writes steps counts as. A new app stops the import: add it here.
WATCH_APPS = {"com.fitbit.FitbitMobile"}
PHONE_APP_PREFIX = "com.android.healthconnect.phone"
# Apps whose sleep records are summarised. A new app stops the import: decide how it combines
# with these (two apps tracking the same night would double the totals), then add it.
SLEEP_APPS = {"com.fitbit.FitbitMobile"}
# Health Connect sleep stages -> sleep.csv column. "sleeping" (asleep, stage unknown) counts only
# toward asleep_min; "unknown" counts only toward in_bed_min.
STAGE_COLUMN = {"awake": "awake_min", "awake_in_bed": "awake_min", "out_of_bed": "awake_min",
                "light": "light_min", "deep": "deep_min", "rem": "rem_min"}


def utc(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def offset(text):
    """'-05:00' -> timedelta."""
    sign = -1 if text.startswith("-") else 1
    hours, minutes = text.lstrip("+-").split(":")
    return sign * dt.timedelta(hours=int(hours), minutes=int(minutes))


def source_of(origin):
    if origin in WATCH_APPS:
        return "watch"
    if origin.startswith(PHONE_APP_PREFIX):
        return "phone"
    raise ValueError(f"unknown steps source app {origin!r}: add it to WATCH_APPS or the phone prefix in hc.py")


def load(path):
    with open(path, encoding="utf-8") as f:
        export = json.load(f)
    if export.get("format") != FORMAT:
        raise ValueError(f"{path}: not a Health Connect export (format {export.get('format')!r})")
    return export


def archive_dir(person):
    return os.path.join("people", person, "data", "health-connect")


def archive(person, src, protected=None):
    """Copy src read-only to the protected drive, symlink it into the repo. Returns the repo path.

    protected is the FamilyHealth folder on the drive; by default the one of the account that
    owns the person's repository (tools/protected.py)."""
    export = load(src)
    with open(src, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    rel = archive_dir(person)
    links = os.path.join(ROOT, rel)
    sums = os.path.join(links, "SHA256SUMS")
    known = {}
    if os.path.exists(sums):
        with open(sums) as f:
            known = dict(line.split() for line in f if line.strip())
    if digest in known:
        return os.path.join(rel, known[digest]), False
    name = utc(export["exportedAt"]).strftime("%Y-%m-%dT%H%M%SZ") + ".json"
    target_dir = os.path.join(protected or drive.root(person), rel)
    if os.path.lexists(os.path.join(target_dir, name)) or os.path.lexists(os.path.join(links, name)):
        raise ValueError(f"{name} is already archived with different content; not overwriting")
    target = drive.keep(src, target_dir, name)
    os.makedirs(links, exist_ok=True)
    os.symlink(target, os.path.join(links, name))
    with open(sums, "a") as f:
        f.write(f"{digest}  {name}\n")
    return os.path.join(rel, name), True


def archived(person):
    rel = archive_dir(person)
    folder = os.path.join(ROOT, rel)
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.endswith(".json")]


def join(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def merge(exports):
    """Return (records by type merged by id, covered (start, end) UTC intervals by type).

    An export covers only the types it was asked for (the keys of its `records`), so a weight-only
    export says nothing about steps on the days it spans."""
    by_type = collections.defaultdict(dict)
    covered = collections.defaultdict(list)
    for export in exports:
        for kind, records in export["records"].items():
            covered[kind].append((utc(export["start"]), utc(export["end"])))
            for r in records:
                old = by_type[kind].get(r["id"])
                if old is None or r.get("lastModified", "") >= old.get("lastModified", ""):
                    by_type[kind][r["id"]] = r
    return by_type, {kind: join(spans) for kind, spans in covered.items()}


def day_covered(day, zones, covered):
    """Whether the exports together cover all of a local day (zones: the offsets seen that day)."""
    zones = sorted(zones, key=offset) or ["+00:00"]
    # The day runs from midnight at its latest offset to midnight at its earliest.
    midnight = dt.datetime.combine(day, dt.time(), dt.timezone.utc)
    first = midnight - offset(zones[-1])
    last = midnight + dt.timedelta(days=1) - offset(zones[0])
    return any(s <= first and last <= e for s, e in covered)


def local_time(r, field="start"):
    """(local datetime, zone) of a record's start or time."""
    zone = r.get("zoneOffset") or "+00:00"
    return utc(r[field]) + offset(zone), zone


def check_watch(records, kind):
    for r in records:
        if r["origin"] not in WATCH_APPS:
            raise ValueError(f"unknown {kind} source app {r['origin']!r}: only the watch is expected; "
                             "decide how to combine it (SKILL.md) and add it to hc.py")


def daily_activity(steps, calories, covered, kcal_covered=None):
    """Rows for activity.csv. Steps: per day and UTC hour, the larger of the watch and phone counts.
    total_kcal: the watch's total calories for the day, blank where no export of total_calories
    covers the day. covered: the steps coverage, which decides which days are written."""
    kcal_covered = covered if kcal_covered is None else kcal_covered
    hours = collections.defaultdict(collections.Counter)  # (local date, UTC hour) -> source -> count
    offsets = collections.defaultdict(set)
    for r in steps:
        start = utc(r["start"])
        day, zone = local_time(r)
        day = day.date()
        hours[(day, start.replace(minute=0, second=0, microsecond=0))][source_of(r["origin"])] += r["count"]
        offsets[day].add(zone)
    days = collections.defaultdict(lambda: {"steps": 0, "watch": 0, "phone": 0, "watch_hours": 0, "kcal": None})
    for (day, _), counts in hours.items():
        d = days[day]
        d["steps"] += max(counts["watch"], counts["phone"])
        d["watch"] += counts["watch"]
        d["phone"] += counts["phone"]
        d["watch_hours"] += counts["watch"] > 0
    calories = list(calories)
    check_watch(calories, "total_calories")
    for r in calories:
        day, zone = local_time(r)
        d = days[day.date()]
        d["kcal"] = (d["kcal"] or 0) + r["kcal"]
        offsets[day.date()].add(zone)
    rows = []
    for day in sorted(days):
        if not day_covered(day, offsets[day], covered):
            continue
        d = days[day]
        kcal = round(d["kcal"] or 0) if day_covered(day, offsets[day], kcal_covered) else ""
        rows.append({"date": day.isoformat(), "steps": d["steps"], "watch_steps": d["watch"],
                     "phone_steps": d["phone"], "watch_hours": d["watch_hours"], "total_kcal": kcal,
                     "utc_offset": " ".join(sorted(offsets[day], key=offset))})
    return rows


def hr_minutes(heart_rate):
    """{UTC minute: (mean bpm, zone)} from heart_rate records' samples."""
    sums = collections.defaultdict(lambda: [0, 0, "+00:00"])
    for r in heart_rate:
        zone = r.get("zoneOffset") or "+00:00"
        for s in r["samples"]:
            m = sums[utc(s["time"]).replace(second=0, microsecond=0)]
            m[0] += s["bpm"]
            m[1] += 1
            m[2] = zone
    return {t: (total / n, zone) for t, (total, n, zone) in sums.items()}


def age_on(dob, day):
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def daily_heart(heart_rate, resting, hrv, covered, dob=None):
    """Rows for heart.csv (docs/people/data/heart.md). covered: {type: intervals}; a day is written
    when heart_rate covers it, and the resting and HRV columns are blank where theirs doesn't."""
    if not isinstance(covered, dict):
        covered = {k: covered for k in ("heart_rate", "resting_heart_rate", "hrv")}
    for kind, records in (("heart_rate", heart_rate), ("resting_heart_rate", resting), ("hrv", hrv)):
        check_watch(records, kind)
    days = collections.defaultdict(lambda: {"rest": None, "hrv": [], "bpm": [], "minutes": []})
    offsets = collections.defaultdict(set)
    for r in sorted(resting, key=lambda r: r["time"]):
        t, zone = local_time(r, "time")
        days[t.date()]["rest"] = r["bpm"]  # the latest of the day, if there are several
        offsets[t.date()].add(zone)
    for r in hrv:
        t, zone = local_time(r, "time")
        # A night's samples belong to the morning it ends: evening samples count for the next day.
        day = (t + dt.timedelta(hours=6)).date()
        days[day]["hrv"].append(r["rmssdMs"])
        offsets[day].add(zone)
    for t, (bpm, zone) in hr_minutes(heart_rate).items():
        day = (t + offset(zone)).date()
        days[day]["minutes"].append(bpm)
        offsets[day].add(zone)
    for r in heart_rate:
        day = local_time(r)[0].date()
        days[day]["bpm"].extend(s["bpm"] for s in r["samples"])
    rows = []
    for day in sorted(days):
        if not day_covered(day, offsets[day], covered.get("heart_rate", [])):
            continue
        d = days[day]
        has_rest = day_covered(day, offsets[day], covered.get("resting_heart_rate", []))
        has_hrv = day_covered(day, offsets[day], covered.get("hrv", []))
        if not has_rest:
            d["rest"] = None
        row = {"date": day.isoformat(), "resting_hr": "" if d["rest"] is None else d["rest"],
               "hrv_rmssd": round(statistics.median(d["hrv"]), 1) if d["hrv"] and has_hrv else "",
               "hrv_samples": len(d["hrv"]) if has_hrv else "",
               "hr_min": min(d["bpm"]) if d["bpm"] else "", "hr_max": max(d["bpm"]) if d["bpm"] else "",
               "hr_minutes": len(d["minutes"]), "max_hr": "", "moderate_min": "", "vigorous_min": "",
               "utc_offset": " ".join(sorted(offsets[day], key=offset))}
        if dob and d["rest"] is not None and d["minutes"]:
            top = 220 - age_on(dob, day)
            reserve = top - d["rest"]
            moderate = d["rest"] + 0.5 * reserve
            vigorous = d["rest"] + 0.7 * reserve
            row["max_hr"] = top
            row["moderate_min"] = sum(moderate <= b < vigorous for b in d["minutes"])
            row["vigorous_min"] = sum(b >= vigorous for b in d["minutes"])
        rows.append(row)
    return rows


def exercise_sessions(exercise, heart_rate, steps, covered):
    """Rows for exercise.csv, one per recorded workout, with heart rate and watch steps during it.
    covered: {type: intervals}; a workout is written when exercise covers it, and the heart rate and
    step columns are blank where those types don't."""
    if not isinstance(covered, dict):
        covered = {k: covered for k in ("exercise", "heart_rate", "steps")}
    inside = lambda kind, a, b: any(s <= a and b <= e for s, e in covered.get(kind, []))
    exercise = list(exercise)
    check_watch(exercise, "exercise")
    minutes = hr_minutes(heart_rate)
    watch_steps = [(utc(r["start"]), r["count"]) for r in steps if r["origin"] in WATCH_APPS]
    rows = []
    for r in sorted(exercise, key=lambda r: r["start"]):
        start, end = utc(r["start"]), utc(r["end"])
        if not inside("exercise", start, end):
            continue
        t, zone = local_time(r)
        has_hr = inside("heart_rate", start, end)
        bpm = [b for m, (b, _) in minutes.items() if start <= m < end] if has_hr else []
        rows.append({"date": t.date().isoformat(), "start": t.strftime("%H:%M"),
                     "duration_min": round((end - start).total_seconds() / 60),
                     "type": r.get("exerciseType", ""), "title": r.get("title") or "",
                     "avg_hr": round(statistics.mean(bpm)) if bpm else "",
                     "max_hr": round(max(bpm)) if bpm else "", "hr_minutes": len(bpm) if has_hr else "",
                     "watch_steps": sum(c for s, c in watch_steps if start <= s < end)
                     if inside("steps", start, end) else "",
                     "utc_offset": zone})
    return rows


def weight_readings(records):
    """Rows for weight.csv: every reading, oldest first, each app's kept apart (none combined)."""
    rows = []
    for r in records:
        zone = r.get("zoneOffset") or "+00:00"
        local = utc(r["time"]).astimezone(dt.timezone(offset(zone)))
        rows.append({"time": local.isoformat(timespec="seconds"), "kg": round(r["kg"], 2),
                     "app": r["origin"], "method": r.get("recordingMethod", "unknown"), "_utc": utc(r["time"])})
    rows.sort(key=lambda row: (row["_utc"], row["app"]))
    for row in rows:
        del row["_utc"]
    return rows


def minutes(start, end):
    return (utc(end) - utc(start)).total_seconds() / 60


def daily_sleep(records, covered):
    """Rows for sleep.csv, one per local day a sleep session ends on, its sessions added together.

    A day is written only when the exports cover it from noon the day before to its end, so a
    night that began the evening before can't be half missing.
    """
    days = collections.defaultdict(list)
    for r in records:
        if r["origin"] not in SLEEP_APPS:
            raise ValueError(f"unknown sleep source app {r['origin']!r}: add it to SLEEP_APPS in hc.py")
        zone = dt.timezone(offset(r.get("zoneOffset") or "+00:00"))
        days[utc(r["end"]).astimezone(zone).date()].append((r, zone))
    rows = []
    for day in sorted(days):
        sessions = sorted(days[day], key=lambda rz: utc(rz[0]["start"]))
        zones = {z.utcoffset(None) for _, z in sessions}
        midnight = dt.datetime.combine(day, dt.time(), dt.timezone.utc)
        first = midnight - dt.timedelta(hours=12) - max(zones)
        last = midnight + dt.timedelta(days=1) - min(zones)
        if not any(s <= first and last <= e for s, e in covered):
            continue
        totals = collections.Counter()
        staged = True  # every session has light/deep/REM detail
        for r, _ in sessions:
            totals["in_bed_min"] += minutes(r["start"], r["end"])
            stages = r.get("stages") or []
            kinds = {x["stage"] for x in stages}
            if not stages or "sleeping" in kinds or "unknown" in kinds:
                staged = False
            for x in stages:
                m = minutes(x["start"], x["end"])
                if x["stage"] in STAGE_COLUMN:
                    totals[STAGE_COLUMN[x["stage"]]] += m
                if x["stage"] in ("light", "deep", "rem", "sleeping"):
                    totals["asleep_min"] += m
        r0, z0 = sessions[0]
        r1, z1 = max(days[day], key=lambda rz: utc(rz[0]["end"]))
        row = {"date": day.isoformat(),
               "bedtime": utc(r0["start"]).astimezone(z0).isoformat(timespec="minutes"),
               "waketime": utc(r1["end"]).astimezone(z1).isoformat(timespec="minutes"),
               "sessions": len(sessions)}
        for col in ("in_bed_min", "asleep_min", "awake_min", "light_min", "deep_min", "rem_min"):
            row[col] = round(totals[col])
        if not staged:
            for col in ("light_min", "deep_min", "rem_min"):
                row[col] = ""
        if not any(r.get("stages") for r, _ in sessions):
            row["asleep_min"] = row["awake_min"] = ""
        rows.append(row)
    return rows


SUMMARIES = [("activity.csv", ACTIVITY_COLUMNS), ("heart.csv", HEART_COLUMNS), ("exercise.csv", EXERCISE_COLUMNS),
             ("weight.csv", WEIGHT_COLUMNS), ("sleep.csv", SLEEP_COLUMNS)]


def write_csv(rows, columns, out):
    w = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


def date_of_birth(person):
    """The dob field of people/<Name>/info.md's frontmatter, or None."""
    try:
        with open(os.path.join(ROOT, "people", person, "info.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    found = m and re.search(r"^dob:\s*['\"]?(\d{4}-\d{2}-\d{2})", m.group(1), re.M)
    return dt.date.fromisoformat(found.group(1)) if found else None


def rebuild(person, extra=None):
    """{file: rows} from every archived export (plus an unarchived one, for --dry-run)."""
    exports = [load(p) for p in archived(person)] + ([load(extra)] if extra else [])
    by_type, covered = merge(exports)
    get = lambda kind: list(by_type.get(kind, {}).values())
    return {
        "activity.csv": daily_activity(get("steps"), get("total_calories"), covered.get("steps", []),
                                       covered.get("total_calories", [])),
        "heart.csv": daily_heart(get("heart_rate"), get("resting_heart_rate"), get("hrv"), covered,
                                 date_of_birth(person)),
        "exercise.csv": exercise_sessions(get("exercise"), get("heart_rate"), get("steps"), covered),
        "weight.csv": weight_readings(get("weight")),
        "sleep.csv": daily_sleep(get("sleep"), covered.get("sleep", [])),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("person")
    p.add_argument("export", nargs="?")
    p.add_argument("--rebuild", action="store_true", help="rebuild summaries from archived exports only")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    if bool(a.export) == a.rebuild:
        p.error("give an export file or --rebuild")
    if not os.path.isdir(os.path.join(ROOT, "people", a.person)):
        p.error(f"no people/{a.person} in this checkout")
    try:
        if a.dry_run:
            tables = rebuild(a.person, a.export)
            for name, columns in SUMMARIES:
                print(f"# {name}")
                write_csv(tables[name], columns, sys.stdout)
            return 0
        if a.export:
            rel, new = archive(a.person, a.export)
            print(f"{'archived' if new else 'already archived'}: {rel}")
        tables = rebuild(a.person)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for name, columns in SUMMARIES:
        rows = tables[name]
        if not rows and not os.path.exists(os.path.join(ROOT, "people", a.person, "data", name)):
            continue  # no records of this type yet: don't create an empty file
        buf = io.StringIO()
        write_csv(rows, columns, buf)
        with open(os.path.join(ROOT, "people", a.person, "data", name), "w", encoding="utf-8") as f:
            f.write(buf.getvalue())
        key = columns[0]
        print(f"wrote people/{a.person}/data/{name}: {len(rows)} rows"
              + (f", {rows[0][key][:10]} to {rows[-1][key][:10]}" if rows else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
