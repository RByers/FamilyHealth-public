---
applies_to: people/*/research/watchlist.md
---
Documents the `people/*/research/watchlist.md` file, which tracks topics, registered clinical trials, upcoming guideline revisions and ongoing wearable/data trends to re-check later, keeping them out of the active `research/queue.md` ([queue.md](queue.md)).

Start with a one-line summary paragraph, then one bullet per watched item:

```markdown
- **Example trial of drug X for condition Y (NCT00000000)** (last checked 2026-11-17; re-check quarterly): ages 18-50, not yet recruiting. Update [treatments/drug-x.md](treatments/drug-x.md) if recruitment or results post.
```

Name what is being watched, when it was last checked, when or why to check again, and which `hypotheses/`, `treatments/` or `knowledge/` page to update. When a watched event happens, write a `research/log/` entry as usual, update the synthesis page and `last checked` date (or remove the bullet once settled), and notify the family in `research/inbox.md` if it changes anything actionable.
