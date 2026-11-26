---
applies_to: people/*/data/health-connect/*
filename: any
---
Documents the people/*/data/health-connect/ directory, which holds raw exports of the person's Android Health Connect data: what their watch, phone, scale and other apps recorded (steps, weight, heart rate, sleep and so on).

Each export is a JSON file written by argusRemote's `health-data` tool, in the format described in `~/projects/argusRemote/docs/health-data.md`, and named for when the phone made it (`2026-11-23T034441Z.json`, UTC). The files are symlinks to read-only copies on argus's protected drive, not in git, and `SHA256SUMS` holds their checksums: see [DATA.md](../../../DATA.md). They are kept whole as an archive to go back to later; exports overlap, and Health Connect's record `id` says which records are the same.

There is one file per export, not per data type: a request for several types (steps, weight, sleep) gives one file whose `records` object holds a list per type, with `counts` saying how many of each. Which types are summarised in the repository, and how to add one, is in the skill's `SKILL.md`.

Don't read these files for everyday questions. The `health-connect-import` skill (`.agents/skills/health-connect-import/`) archives each export here and generates the summaries that are committed:

- [activity.md](activity.md): `data/activity.csv`, daily steps and calories burned
- [heart.md](heart.md): `data/heart.csv`, daily resting heart rate, heart rate variability and zone minutes
- [exercise.md](exercise.md): `data/exercise.csv`, one row per workout
- [weight.md](weight.md): `data/weight.csv`, weight readings
- [sleep.md](sleep.md): `data/sleep.csv`, nightly sleep and stage minutes
