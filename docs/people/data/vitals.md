---
applies_to: people/*/data/vitals.csv
columns: [date, height_cm, weight_kg, bmi, bp_systolic, bp_diastolic, pulse, temp_c, resp_rate, spo2, source, document, notes]
required_columns: [date, source, document]
date_columns: [date]
---
Documents the `people/*/data/vitals.csv` file: height, weight, blood pressure, pulse, temperature, breathing rate and oxygen saturation measured by a clinic or hospital and printed in one of the person's documents, one row per occasion, oldest first. Readings from the person's own scale and watch are in [weight.csv](weight.md) and [heart.csv](heart.md), which are generated from Health Connect and can't take these.

Copy each value as the document prints it. Leave a column empty when it doesn't give that value; never calculate one (a BMI from height and weight) to fill it.

- `date`: when the measurement was taken, `YYYY-MM-DD`; the visit date when the document doesn't give one
- `height_cm`, `weight_kg`: in centimetres and kilograms, converted only if the document uses other units (say so in `notes`)
- `bmi`: the BMI the document prints
- `bp_systolic`, `bp_diastolic`: blood pressure in mmHg (`114/74` is 114 and 74)
- `pulse`: beats per minute
- `temp_c`: body temperature in °C; say in `notes` where it was taken (oral, tympanic) when the document does
- `resp_rate`: breaths per minute
- `spo2`: oxygen saturation in %, without the sign; say in `notes` if it wasn't on room air
- `source`: who measured it, as in [documents.csv](documents-index.md) (`Dr. Jane Smith, Example Clinic`)
- `document`: the file in `data/documents/` it comes from, with the page (`2024-03-21-clinic-note.pdf p.1`)
- `notes`: anything else the document says about the reading (position, a measurement date printed apart from the visit date)

What the readings mean (trends, links to symptoms or medications) is research, not record: it goes in the person's `research/` folder.
