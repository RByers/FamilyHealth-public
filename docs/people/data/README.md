Documents the `people/*/data/` directory, which holds measurements and raw data.

- `labs/`: laboratory test results (blood, urine and others), one CSV file per marker, and a generated `summary.md` ([labs.md](labs.md), [labs-summary.md](labs-summary.md))
- `microbiome/`: the microbes a gut microbiome (stool) test detected, one CSV file per test ([microbiome.md](microbiome.md))
- `assessments.csv`: scores on psychological, cognitive and academic tests ([assessments.md](assessments.md))
- `genome/`: raw genome sequencing results ([genome.md](genome.md))
- `documents/`: original reports and letters, as received ([documents.md](documents.md))
- `documents.csv`: the index of those documents: what each is, what it found and where its content was written ([documents-index.md](documents-index.md))
- `immunizations.csv`: vaccine doses ([immunizations.md](immunizations.md))
- `health-connect/`: raw exports of the phone's Health Connect data (watch, phone, scale), archived on the protected drive ([health-connect.md](health-connect.md))
- `activity.csv`: daily steps and calories burned, generated from those exports ([activity.md](activity.md))
- `heart.csv`: daily resting heart rate, heart rate variability and minutes in heart rate zones, generated from those exports ([heart.md](heart.md))
- `exercise.csv`: workouts the watch recorded, with heart rate during each, generated from those exports ([exercise.md](exercise.md))
- `weight.csv`: body weight readings, one per weighing, generated from those exports ([weight.md](weight.md))
- `sleep.csv`: nightly sleep times and minutes per sleep stage, one row per day, generated from those exports ([sleep.md](sleep.md))
- `vitals.csv`: height, weight, blood pressure, pulse, temperature, breathing rate and oxygen saturation measured at clinic and hospital visits, copied from the documents ([vitals.md](vitals.md))
- `infections.csv`: respiratory swabs PCR-tested in the family's lab and what was found in them ([infections.md](infections.md))
- `surveys/`: the person's answers to the phone surveys in `surveys/`, one CSV file per survey ([surveys.md](surveys.md))

Each new kind of data file needs a doc file here giving its columns, or the checker rejects it.
