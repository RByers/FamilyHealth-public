---
applies_to: people/*/data/exercise.csv
columns: [date, start, duration_min, type, title, avg_hr, max_hr, hr_minutes, watch_steps, utc_offset]
required_columns: [date, start, duration_min]
date_columns: [date]
---
Documents the `people/*/data/exercise.csv` file, the workouts the person's watch recorded (detected automatically or started by the person), one row per workout, oldest first.

It is generated from the raw Health Connect exports in [`data/health-connect/`](health-connect.md) by the `health-connect-import` skill (`.agents/skills/health-connect-import/`), which rewrites the whole file each time. Don't edit it by hand. A workout appears once an export of `exercise` covers all of it; the heart rate and step columns are blank where no export of `heart_rate` or `steps` covers it.

Columns:

- `date`, `start`: local date and time (`HH:MM`) the workout started, in the time zone it was recorded in
- `duration_min`: its length in minutes
- `type`: Health Connect's exercise type code (`ExerciseSessionRecord.EXERCISE_TYPE_*`; 79 walking, 25 elliptical, 70 strength training, 74 swimming in a pool, 0 other)
- `title`: the name the app gave it (`Walk`, `Elliptical`, `Chores`)
- `avg_hr`, `max_hr`: average and highest per-minute heart rate during it
- `hr_minutes`: minutes of it with heart rate samples; less than `duration_min` means gaps (for example the watch loosened, or was off in water)
- `watch_steps`: steps the watch counted during it
- `utc_offset`: the time zone offset it was recorded in

How hard each workout was, against the person's zones, can be judged from `avg_hr` with the thresholds in [heart.md](heart.md). What the workouts mean is research, not record: it goes in the person's `research/` folder.
