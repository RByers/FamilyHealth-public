---
applies_to: people/*/data/sleep.csv
columns: [date, bedtime, waketime, in_bed_min, asleep_min, awake_min, light_min, deep_min, rem_min, sessions]
required_columns: [date, bedtime, waketime, in_bed_min, sessions]
date_columns: [date]
---
Documents the `people/*/data/sleep.csv` file, the person's sleep as their watch tracked it (Fitbit), one row per day, oldest first, with the minutes spent in each sleep stage.

It is generated from the raw Health Connect exports in [`data/health-connect/`](health-connect.md) by the `health-connect-import` skill (`.agents/skills/health-connect-import/`), which rewrites the whole file each time. Don't edit it by hand; a correction goes in a new export. The stage-by-stage timeline of each night stays in those exports.

A night belongs to the local day it ends on, so the night of Monday into Tuesday is Tuesday's row. Every sleep session ending that day (a nap as well as the night) is added into the row; `sessions` says how many there were. A day with no sleep recorded (the watch not worn, or not synced) has no row. A day appears only when the exports cover it from noon the day before to its end, so the day still in progress is left out until a later export covers it.

Columns:

- `date`: the local calendar day the sleep ended on
- `bedtime`: when the day's first session started, local time with its UTC offset (`2026-11-21T22:58-05:00`)
- `waketime`: when the day's last session ended, the same way
- `in_bed_min`: minutes from the start to the end of each session, added up over the day's sessions
- `asleep_min`: minutes asleep: light, deep and REM sleep, plus any time the watch marked asleep without a stage
- `awake_min`: minutes awake during the sessions (including out of bed and awake in bed)
- `light_min`, `deep_min`, `rem_min`: minutes in each sleep stage. Left empty when any of the day's sessions has no stage detail (only "asleep", as some devices and short naps record), because the stages would then be incomplete. `asleep_min` and `awake_min` are empty only when no session has any detail at all
- `sessions`: how many sleep sessions the row adds together; usually 1

Health Connect's stage names and the record format: `~/projects/argusRemote/docs/health-data.md`. Stage minutes come from a wrist device's estimate, not a sleep study.

What the numbers mean (sleep trends, links to symptoms, jet lag) is research, not record: it goes in the person's `research/` folder.
