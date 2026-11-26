---
applies_to: people/*/info.md
fields:
  name: string
  dob: date
  sex?: string
  blood_type?: string
---
Documents the `people/*/info.md` file, which stores general basic information about the person.

The frontmatter fields appear at the top of the generated summary. Anything else (allergies, family history, height and weight, practitioners and their contact details) goes in the body as bullets or `## ` sections.
