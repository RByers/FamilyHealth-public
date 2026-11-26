---
applies_to: people/*/data/heart.csv
columns: [date, resting_hr, hrv_rmssd, hrv_samples, hr_min, hr_max, hr_minutes, max_hr, moderate_min, vigorous_min, utc_offset]
required_columns: [date]
date_columns: [date]
---
Documents the `people/*/data/heart.csv` file, the person's daily heart rate summary from their watch, one row per day, oldest first.

It is generated from the raw Health Connect exports in [`data/health-connect/`](health-connect.md) by the `health-connect-import` skill (`.agents/skills/health-connect-import/`), which rewrites the whole file each time. Don't edit it by hand. A day appears only when the exports of `heart_rate` together cover all of it; the resting and HRV columns are blank on days no export of their type covers.

Columns:

- `date`: the local calendar day, cut at midnight in the time zone each record was made in
- `resting_hr`: the watch's resting heart rate for the day (beats per minute), as the watch reports it
- `hrv_rmssd`: heart rate variability during the night that ended that morning (RMSSD, milliseconds), the median of the values the watch wrote for it. Values from 18:00 local time on count for the next day
- `hrv_samples`: how many values `hrv_rmssd` comes from. Fitbit has written one nightly figure per day since late October 2026, and a value every 5 minutes of sleep before that, so 1 means the watch's own nightly figure and more means the median of the 5-minute values. The two aren't strictly comparable
- `hr_min`, `hr_max`: the lowest and highest heart rate sample of the day
- `hr_minutes`: minutes of the day with at least one heart rate sample: how long the watch was worn (1440 is all day). Low values make the other columns less reliable
- `max_hr`: the estimated maximum heart rate used for the zones, 220 minus the person's age that day (age from `dob` in `info.md`). Blank, with the zones, when there is no date of birth or no resting heart rate that day
- `moderate_min`: minutes whose average heart rate was 50% to 70% of heart rate reserve, that is from `resting_hr + 0.5 × (max_hr − resting_hr)` up to the vigorous threshold
- `vigorous_min`: minutes at 70% of heart rate reserve or more
- `utc_offset`: the time zone offset(s) of the day's records, space-separated when more than one

220 minus age is a rough population estimate; an individual's true maximum can differ by 10 to 20 beats, so the zone minutes are approximate. What the numbers mean (fitness trends, links to symptoms or illness) is research, not record: it goes in the person's `research/` folder.
