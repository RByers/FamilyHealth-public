---
applies_to: people/*/surveys/*.json
---
Documents the `people/*/surveys/` directory: the questionnaires the person's phone asks on a schedule (a pain check-in three times a day, say), one JSON file per survey, named for the survey's id (`pain.json`).

The format, scheduling and how a survey is registered with the phone are argusRemote's: `~/projects/argusRemote/docs/surveys.md`, and the `surveys` skill. Each file's `csv` field names where the answers go, which is the person's [data/surveys/](data/surveys.md) folder.

A survey is registered from the account whose phone should ask it (usually the person's own), not necessarily the one that wrote the file. Change a survey by editing its file and registering it again; a question's `id` is its column in the answers, so don't reuse one with a different meaning.
