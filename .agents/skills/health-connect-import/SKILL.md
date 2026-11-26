---
name: health-connect-import
description: Import a family member's phone and watch data (Android Health Connect: Fitbit steps, heart rate, workouts and sleep, scale weight) into their records. hc.py archives the raw export read-only on the protected drive and rebuilds, from every export archived so far, people/<Name>/data/activity.csv (daily steps, watch and phone counted once, and calories), heart.csv (daily resting heart rate, HRV, minutes in heart rate zones), exercise.csv (one row per workout, with its heart rate), weight.csv (one row per reading) and sleep.csv (one row per day, minutes per sleep stage). Use after fetching data with the health-data tool, or when asked to update, import or summarise steps, activity, exercise, cardio, heart rate, weight or sleep from the phone or watch.
---

Fetch the data with the `health-data` skill (argusRemote's tool; it needs the person to approve on
their phone). The tool writes only inside the project, so write the export to the ignored
`.scratch/` folder of your worktree, not into `people/`:

```
SCRATCH="$PWD/.scratch"; mkdir -p "$SCRATCH"
~/projects/argusRemote/server/argus-remote-tool health-data \
    --types steps,total_calories,exercise,heart_rate,resting_heart_rate,hrv,sleep,weight \
    --since 30d --note "Activity, workouts, heart rate, sleep and weight for FamilyHealth" \
    --wait 600 "$SCRATCH/export.json"
python3 .agents/skills/health-connect-import/hc.py Alex "$SCRATCH/export.json" --dry-run
python3 .agents/skills/health-connect-import/hc.py Alex "$SCRATCH/export.json"
python3 tools/fh.py build && python3 tools/fh.py check
```

Then delete the scratch folder (`rm -r "$SCRATCH"`) and commit, in the person's repository, the new
symlink and `SHA256SUMS` line in `data/health-connect/` and the regenerated CSVs (`activity.csv`,
`heart.csv`, `exercise.csv`, `weight.csv`, `sleep.csv`; a file is created only once its type has data).

- **Raw exports are kept whole**, read-only, on the protected drive under the account that owns
  the person's repository, with a symlink in the repo (DATA.md, docs/people/data/health-connect.md). Running the same export again
  archives nothing. `hc.py <Name> --rebuild` regenerates the summaries from the archive alone.
- **Summaries are rebuilt from every archived export**, records merged by Health Connect `id`, so
  overlapping exports never double-count, and a day is written only once some export covers it
  completely. To fill a gap, request a range that spans it.
- **Steps**: watch and phone count the same walking; per hour the larger is kept
  (docs/people/data/activity.md). A new app writing steps stops the import with `unknown steps source
  app`: add it to `WATCH_APPS` (or the phone prefix) in `hc.py` and the docs, then rerun.
- **One archived file per export**, whatever types it holds (`records.<type>` inside). Request
  several types in one go if that's convenient; repeated or overlapping requests are harmless.
- **Sleep**: one row per local day a night ends on, naps added in, minutes per stage
  (docs/people/data/sleep.md). Only `SLEEP_APPS` in `hc.py` are read; a new app stops the import
  with `unknown sleep source app`: decide with the operator how it combines with the others
  (two trackers on one night would double the totals), then add it.
- **Summarised so far**: `steps` and `total_calories` (`activity.csv`), `heart_rate`,
  `resting_heart_rate` and `hrv` (`heart.csv`), `exercise` (`exercise.csv`, with heart rate and
  steps during each workout), `weight` (`weight.csv`, one row per reading, apps kept apart) and
  `sleep` (`sleep.csv`). Their pages in `docs/people/data/` say how each column is computed. Other
  types are archived with the export but nothing reads them yet. `distance` and the phone's
  `active_calories` are left out on purpose (activity.md says why).
- **Time zones come from each record**, and the watch and phone don't always agree: while
  travelling, one may stamp `-04:00` and the other `+01:00` on the same day. A day's span then runs
  from midnight at its latest offset to midnight at its earliest (over 24 hours), so the first and
  last days of an export, and travel days, can be left out until a wider export covers them.
  `utc_offset` in each CSV shows the offsets a day used.
- **Coverage is per type**: an export covers only the types it asked for, so a weight-only export
  doesn't make steps look like zero. Each table's rows need its main type (steps, heart_rate,
  exercise, sleep) covered; its other columns are blank where their own type isn't.
- **Only the watch** may write total calories, heart rate, HRV and workouts: another app stops the
  import with `unknown <type> source app`, to be decided like a new steps source.
- **Fitbit blood oxygen (SpO2) never reaches Health Connect.** The Google Health (Fitbit) app
  only reads `oxygen_saturation` from Health Connect, it doesn't write it (its Health Connect
  table, https://support.google.com/fitbit/answer/14506680, checked 2026-11-22), so requests
  return none. It does write `respiratory_rate`. Don't request SpO2 here; see TODO.md, "Google
  Health API", for another route.
- **`heart_rate` is large** (a sample every few seconds, about 2 MB of export a day). Fine to
  archive; ask for it over the range needed, not years at once.

## Adding a summary for a new type

The pattern: raw data stays in the archive; the repo gets a small, generated CSV, normally one row
per local day, that a later session can read without opening the raw files.

1. Fetch a short range of the type (a week; `heart_rate` holds many samples per record and is
   large) and archive it with `hc.py`. Look at a few records and their `origin`, `device` and
   `recordingMethod`: which apps write it, whether two sources overlap (as watch and phone do for
   steps), whether there are manual entries. Field names per type:
   `~/projects/argusRemote/docs/health-data.md`, "Format".
2. Decide the daily form with the operator: which value(s) per day, how overlapping sources are
   combined, which day a span crossing midnight belongs to (sleep: the day it ends), and what
   marks a day as unreliable. Readings like weight may be kept one row per reading instead.
3. In `hc.py`: a function like `daily_activity` taking the merged records of the type and the
   covered intervals (only fully covered days are written), its columns, and a call in `main`
   and `rebuild` writing `people/<Name>/data/<type>.csv`. Unknown source apps should stop the
   import, as for steps.
4. A docs page `docs/people/data/<type>.md` (copy `activity.md`: frontmatter `columns`, how the
   value is computed), a line for it in `docs/people/data/README.md` and in
   `docs/people/data/health-connect.md`'s list, and synthetic tests in
   `tests/test_health_connect.py`.
5. `hc.py <Name> --rebuild`, then `build` and `check`; commit the shared repo (skill, docs,
   tests), then the person repo (the CSV).
- If the phone answers `historyGranted: false`, Health Connect returns nothing older than 30 days
  before access was first granted; say so to the operator rather than treating it as no data.

Tests: `nice -n 5 python3 -m unittest discover -s tests` (`tests/test_health_connect.py`, synthetic
records only).
