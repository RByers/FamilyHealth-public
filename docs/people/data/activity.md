---
applies_to: people/*/data/activity.csv
columns: [date, steps, watch_steps, phone_steps, watch_hours, total_kcal, utc_offset]
required_columns: [date, steps]
date_columns: [date]
---
Documents the `people/*/data/activity.csv` file, the person's daily step counts and calories burned from their watch and phone, one row per day, oldest first.

It is generated from the raw Health Connect exports in [`data/health-connect/`](health-connect.md) by the `health-connect-import` skill (`.agents/skills/health-connect-import/`), which rewrites the whole file each time. Don't edit it by hand; a correction goes in a new export.

A day appears only when the exports of steps together cover all of it, so the first and last day of an export (and the day still in progress) are left out until a later export covers them.

Columns:

- `date`: the local calendar day, cut at midnight in the time zone each record was made in
- `steps`: the day's steps, counting each step once. The watch and the phone both count the same walking, so their totals can't be added. For each clock hour the larger of the two is taken, then the hours are added up: that keeps the phone's steps while the watch is off, and the watch's while the phone is left behind
- `watch_steps`: what the watch (Fitbit) counted that day
- `phone_steps`: what the phone counted that day
- `watch_hours`: how many hours of the day had any watch steps: a rough measure of how long the watch was worn. A low value means `steps` rests mostly on the phone, which misses steps when it isn't carried
- `total_kcal`: the watch's (Fitbit's) estimate of all calories burned that day, resting metabolism included. Blank when no export of `total_calories` covers the day. The phone's `active_calories` are archived but not used: they are a second, cruder estimate from phone movement alone
- `utc_offset`: the time zone offset(s) the day's records were made in (`-05:00`); more than one, space-separated, on a day the clocks changed or the person travelled

Distance isn't summarised: the watch and phone work it out from steps and an estimated stride, so it adds nothing to `steps`. It stays in the archived exports.

What the counts mean (activity trends, links to symptoms) is research, not record: it goes in the person's `research/` folder.
