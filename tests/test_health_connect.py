"""Offline tests for the Health Connect importer (synthetic records only)."""
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "health-connect-import"))
import hc  # noqa: E402

WATCH = "com.fitbit.FitbitMobile"
PHONE = "com.android.healthconnect.phone.abc123"


def rec(id, start, end, count, origin=WATCH, zone="-05:00", modified="2026-01-01T00:00:00Z"):
    return {"id": id, "start": start, "end": end, "count": count, "origin": origin,
            "zoneOffset": zone, "recordingMethod": "automatic", "lastModified": modified}


def export(start, end, steps, exported="2026-01-03T00:00:00Z", **other):
    records = {"steps": steps, **other}
    return {"format": hc.FORMAT, "source": "Health Connect", "start": start, "end": end,
            "exportedAt": exported, "historyGranted": True, "records": records,
            "counts": {k: len(v) for k, v in records.items()}, "notGranted": [], "unsupported": []}


def steps_rows(exports):
    by_type, covered = hc.merge(exports)
    return hc.daily_activity(by_type["steps"].values(), [], covered["steps"])


# Two full local days (UTC-5): 2026-01-01 05:00Z to 2026-01-03 05:00Z, plus a partial third.
FULL = ("2026-01-01T05:00:00Z", "2026-01-03T05:00:00Z")


class DailySteps(unittest.TestCase):
    def rows(self, steps, covered=FULL):
        return {r["date"]: r for r in steps_rows([export(*covered, steps)])}

    def test_hourly_max_counts_each_step_once(self):
        rows = self.rows([
            rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 100),            # watch hour 14
            rec("b", "2026-01-01T14:10:00Z", "2026-01-01T14:11:00Z", 90, PHONE),      # same walk
            rec("c", "2026-01-01T15:00:00Z", "2026-01-01T15:01:00Z", 40, PHONE),      # watch off
        ])
        r = rows["2026-01-01"]
        self.assertEqual((r["steps"], r["watch_steps"], r["phone_steps"], r["watch_hours"]), (140, 100, 130, 1))

    def test_local_day_boundary(self):
        rows = self.rows([rec("a", "2026-01-02T04:30:00Z", "2026-01-02T04:31:00Z", 7)])  # 23:30 local
        self.assertEqual(list(rows), ["2026-01-01"])

    def test_partial_days_left_out(self):
        rows = self.rows([rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 5),
                          rec("b", "2026-01-03T14:00:00Z", "2026-01-03T14:01:00Z", 5)])
        self.assertEqual(list(rows), ["2026-01-01"])

    def test_offset_change_keeps_hours_apart(self):
        # 10:00 local in two zones is two different real hours; both count.
        rows = self.rows([rec("a", "2026-01-01T10:00:00Z", "2026-01-01T10:01:00Z", 10, zone="+00:00"),
                          rec("b", "2026-01-01T15:00:00Z", "2026-01-01T15:01:00Z", 20, zone="-05:00")],
                         covered=("2025-12-31T00:00:00Z", "2026-01-03T00:00:00Z"))
        r = rows["2026-01-01"]
        self.assertEqual((r["steps"], r["utc_offset"]), (30, "-05:00 +00:00"))

    def test_merge_by_id_latest_wins(self):
        one = export(*FULL, [rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 5)])
        two = export(*FULL, [rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 8,
                                 modified="2026-01-02T00:00:00Z")])
        self.assertEqual(steps_rows([two, one])[0]["steps"], 8)

    def test_exports_together_cover_a_day(self):
        a = export("2026-01-01T05:00:00Z", "2026-01-01T12:00:00Z", [])
        b = export("2026-01-01T11:00:00Z", "2026-01-02T05:00:00Z",
                   [rec("x", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 3)])
        self.assertEqual([r["date"] for r in steps_rows([a, b])], ["2026-01-01"])

    def test_unknown_app_stops(self):
        with self.assertRaises(ValueError):
            self.rows([rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 5, origin="com.example")])


def weight(id, time, kg, origin="com.example.scale", zone="-05:00", method="unknown"):
    return {"id": id, "time": time, "zoneOffset": zone, "kg": kg, "origin": origin,
            "recordingMethod": method, "lastModified": "2026-01-01T00:00:00Z"}


class WeightReadings(unittest.TestCase):
    def test_one_row_per_reading_sources_apart(self):
        rows = hc.weight_readings([
            weight("b", "2026-01-02T12:00:00Z", 80.123, WATCH, method="manual"),
            weight("a", "2026-01-02T12:00:00Z", 80.5),
            weight("c", "2026-01-01T04:30:00Z", 81),
        ])
        self.assertEqual(rows, [
            {"time": "2025-12-31T23:30:00-05:00", "kg": 81, "app": "com.example.scale", "method": "unknown"},
            {"time": "2026-01-02T07:00:00-05:00", "kg": 80.5, "app": "com.example.scale", "method": "unknown"},
            {"time": "2026-01-02T07:00:00-05:00", "kg": 80.12, "app": WATCH, "method": "manual"},
        ])


def sleep(id, start, end, stages, origin=WATCH, zone="-05:00"):
    return {"id": id, "start": start, "end": end, "zoneOffset": zone, "origin": origin,
            "recordingMethod": "unknown", "lastModified": "2026-01-01T00:00:00Z",
            "stages": [{"start": a, "end": b, "stage": k} for a, b, k in stages]}


def night(id, day="2026-01-02"):
    """23:00 to 07:00 local (UTC-5) ending on `day`: 30 min awake, 4 h light, 2 h deep, 1.5 h REM."""
    return sleep(id, f"{day}T04:00:00Z", f"{day}T12:00:00Z", [
        (f"{day}T04:00:00Z", f"{day}T04:30:00Z", "awake"),
        (f"{day}T04:30:00Z", f"{day}T08:30:00Z", "light"),
        (f"{day}T08:30:00Z", f"{day}T10:30:00Z", "deep"),
        (f"{day}T10:30:00Z", f"{day}T12:00:00Z", "rem")])


class DailySleep(unittest.TestCase):
    COVER = ("2026-01-01T00:00:00Z", "2026-01-04T05:00:00Z")

    def rows(self, records, covered=COVER):
        e = export(*covered, [])
        e["records"] = {"sleep": records}
        by_type, merged = hc.merge([e])
        return {r["date"]: r for r in hc.daily_sleep(by_type["sleep"].values(), merged["sleep"])}

    def test_night_counts_on_the_day_it_ends(self):
        r = self.rows([night("a")])["2026-01-02"]
        self.assertEqual(r, {"date": "2026-01-02", "bedtime": "2026-01-01T23:00-05:00",
                             "waketime": "2026-01-02T07:00-05:00", "in_bed_min": 480, "asleep_min": 450,
                             "awake_min": 30, "light_min": 240, "deep_min": 120, "rem_min": 90, "sessions": 1})

    def test_nap_is_added_in(self):
        nap = sleep("n", "2026-01-02T19:00:00Z", "2026-01-02T19:20:00Z",
                    [("2026-01-02T19:00:00Z", "2026-01-02T19:20:00Z", "light")])
        r = self.rows([night("a"), nap])["2026-01-02"]
        self.assertEqual((r["sessions"], r["in_bed_min"], r["light_min"], r["waketime"]),
                         (2, 500, 260, "2026-01-02T14:20-05:00"))

    def test_unstaged_session_blanks_stage_columns(self):
        nap = sleep("n", "2026-01-02T19:00:00Z", "2026-01-02T19:20:00Z",
                    [("2026-01-02T19:00:00Z", "2026-01-02T19:20:00Z", "sleeping")])
        r = self.rows([night("a"), nap])["2026-01-02"]
        self.assertEqual((r["asleep_min"], r["light_min"], r["deep_min"], r["rem_min"]), (470, "", "", ""))

    def test_no_stages_at_all(self):
        r = self.rows([sleep("a", "2026-01-02T04:00:00Z", "2026-01-02T12:00:00Z", [])])["2026-01-02"]
        self.assertEqual((r["in_bed_min"], r["asleep_min"], r["awake_min"], r["light_min"]), (480, "", "", ""))

    def test_day_needs_noon_the_day_before_covered(self):
        # 2026-01-02 needs coverage from 2026-01-01 12:00 local (17:00Z).
        rows = self.rows([night("a"), night("b", day="2026-01-03")],
                         covered=("2026-01-01T18:00:00Z", "2026-01-04T05:00:00Z"))
        self.assertEqual(list(rows), ["2026-01-03"])

    def test_unknown_app_stops(self):
        with self.assertRaises(ValueError):
            self.rows([dict(night("a"), origin="com.example.sleep")])


def kcal(id, start, value, origin=WATCH, zone="-05:00"):
    return {"id": id, "start": start, "end": start, "kcal": value, "origin": origin, "zoneOffset": zone}


def hr(id, samples, zone="-05:00"):
    """samples: [(UTC time, bpm)]"""
    return {"id": id, "start": samples[0][0], "end": samples[-1][0], "zoneOffset": zone, "origin": WATCH,
            "samples": [{"time": t, "bpm": b} for t, b in samples]}


def reading(id, time, zone="-05:00", **values):
    return {"id": id, "time": time, "zoneOffset": zone, "origin": WATCH, **values}


class Coverage(unittest.TestCase):
    def test_export_covers_only_its_types(self):
        weight = export("2025-12-01T00:00:00Z", "2026-02-01T00:00:00Z", [], weight=[])
        del weight["records"]["steps"]
        steps = export("2026-01-01T05:00:00Z", "2026-01-02T05:00:00Z", [])
        _, covered = hc.merge([weight, steps])
        self.assertEqual(covered["steps"], [(hc.utc("2026-01-01T05:00:00Z"), hc.utc("2026-01-02T05:00:00Z"))])

    def test_kcal_blank_where_not_exported(self):
        by_type, covered = hc.merge([export(*FULL, [rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 5)])])
        rows = hc.daily_activity(by_type["steps"].values(), [], covered["steps"], covered.get("total_calories", []))
        self.assertEqual((rows[0]["steps"], rows[0]["total_kcal"]), (5, ""))


class DailyActivity(unittest.TestCase):
    def test_total_kcal_summed_per_local_day(self):
        rows = hc.daily_activity([], [kcal("a", "2026-01-01T14:00:00Z", 1.4),
                                      kcal("b", "2026-01-02T04:59:00Z", 2.2),     # 23:59 local
                                      kcal("c", "2026-01-02T05:00:00Z", 9.0)],   # next day
                                 [(hc.utc(FULL[0]), hc.utc(FULL[1]))])
        self.assertEqual([(r["date"], r["total_kcal"], r["steps"]) for r in rows],
                         [("2026-01-01", 4, 0), ("2026-01-02", 9, 0)])

    def test_calories_from_other_apps_stop(self):
        with self.assertRaises(ValueError):
            hc.daily_activity([], [kcal("a", "2026-01-01T14:00:00Z", 1, origin="com.example")], [])


COVER = [(hc.utc(FULL[0]), hc.utc(FULL[1]))]


class DailyHeart(unittest.TestCase):
    def test_day_summary_and_zones(self):
        # Age 40 on the day: max 180. Resting 60: moderate from 120, vigorous from 144 bpm.
        samples = [("2026-01-01T14:00:00Z", 100), ("2026-01-01T14:00:30Z", 140),  # one minute, mean 120
                   ("2026-01-01T14:01:00Z", 150), ("2026-01-01T14:02:00Z", 119)]
        rows = hc.daily_heart([hr("h", samples)], [reading("r", "2026-01-01T12:00:00Z", bpm=60)],
                              [], COVER, dob=hc.dt.date(1985, 6, 1))
        r = rows[0]
        self.assertEqual((r["date"], r["resting_hr"], r["hr_min"], r["hr_max"], r["hr_minutes"]),
                         ("2026-01-01", 60, 100, 150, 3))
        self.assertEqual((r["max_hr"], r["moderate_min"], r["vigorous_min"]), (180, 1, 1))

    def test_no_zones_without_date_of_birth(self):
        rows = hc.daily_heart([hr("h", [("2026-01-01T14:00:00Z", 150)])],
                              [reading("r", "2026-01-01T12:00:00Z", bpm=60)], [], COVER)
        self.assertEqual((rows[0]["max_hr"], rows[0]["vigorous_min"]), ("", ""))

    def test_night_hrv_counts_for_the_morning(self):
        hrv = [reading("a", "2026-01-02T04:00:00Z", rmssdMs=30),   # 23:00 local Jan 1: night ending Jan 2
               reading("b", "2026-01-01T09:00:00Z", rmssdMs=40),   # 04:00 local Jan 1
               reading("c", "2026-01-01T10:00:00Z", rmssdMs=50),
               reading("d", "2026-01-02T05:00:00Z", rmssdMs=20)]   # 00:00 local Jan 2
        rows = {r["date"]: r for r in hc.daily_heart([], [], hrv, COVER)}
        self.assertEqual((rows["2026-01-01"]["hrv_rmssd"], rows["2026-01-01"]["hrv_samples"]), (45, 2))
        self.assertEqual((rows["2026-01-02"]["hrv_rmssd"], rows["2026-01-02"]["hrv_samples"]), (25, 2))


class ExerciseSessions(unittest.TestCase):
    def test_heart_rate_and_steps_during_session(self):
        session = {"id": "e", "start": "2026-01-01T14:00:00Z", "end": "2026-01-01T14:30:00Z",
                   "zoneOffset": "-05:00", "exerciseType": 79, "title": "Walk", "origin": WATCH}
        heart = hr("h", [("2026-01-01T13:59:00Z", 200), ("2026-01-01T14:00:00Z", 100),
                         ("2026-01-01T14:10:00Z", 120), ("2026-01-01T14:30:00Z", 200)])
        steps = [rec("s1", "2026-01-01T14:05:00Z", "2026-01-01T14:06:00Z", 90),
                 rec("s2", "2026-01-01T14:05:00Z", "2026-01-01T14:06:00Z", 80, PHONE),  # phone: not counted
                 rec("s3", "2026-01-01T14:40:00Z", "2026-01-01T14:41:00Z", 50)]
        (row,) = hc.exercise_sessions([session], [heart], steps, COVER)
        self.assertEqual(row, {"date": "2026-01-01", "start": "09:00", "duration_min": 30, "type": 79,
                               "title": "Walk", "avg_hr": 110, "max_hr": 120, "hr_minutes": 2,
                               "watch_steps": 90, "utc_offset": "-05:00"})

    def test_uncovered_session_left_out(self):
        session = {"id": "e", "start": "2026-01-05T14:00:00Z", "end": "2026-01-05T14:30:00Z",
                   "zoneOffset": "-05:00", "origin": WATCH}
        self.assertEqual(hc.exercise_sessions([session], [], [], COVER), [])


class Archive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(self.cleanup)
        self.root = os.path.join(self.tmp, "repo")
        self.protected = os.path.join(self.tmp, "protected")
        os.makedirs(os.path.join(self.root, "people", "Testperson", "data"))
        p = mock.patch.object(hc, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.src = os.path.join(self.tmp, "export.json")
        with open(self.src, "w") as f:
            json.dump(export(*FULL, [rec("a", "2026-01-01T14:00:00Z", "2026-01-01T14:01:00Z", 5)]), f)

    def cleanup(self):
        for d, _, _ in os.walk(self.tmp):
            os.chmod(d, stat.S_IRWXU)
        shutil.rmtree(self.tmp)

    def test_archive_once_then_rebuild(self):
        rel, new = hc.archive("Testperson", self.src, self.protected)
        self.assertTrue(new)
        link = os.path.join(self.root, rel)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(stat.S_IMODE(os.stat(link).st_mode), 0o444)
        self.assertEqual(hc.archive("Testperson", self.src, self.protected), (rel, False))
        self.assertEqual([r["steps"] for r in hc.rebuild("Testperson")["activity.csv"]], [5])

    def test_rejects_other_files(self):
        with open(self.src, "w") as f:
            json.dump({"format": "something else"}, f)
        with self.assertRaises(ValueError):
            hc.archive("Testperson", self.src, self.protected)


if __name__ == "__main__":
    unittest.main()
