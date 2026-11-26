Documents the `people/*/research/` directory, the working memory for agent research about the person.

```
research/                                                    documented in
  queue.md         open questions, most important first      queue.md
  watchlist.md     trials and topics to re-check later       watchlist.md
  inbox.md         findings awaiting the family's review     inbox.md
  hypotheses/      candidate explanations, kept current      hypotheses.md
  treatments/      candidate treatments and experiments      treatments.md
  log/             one file per investigation, never edited  log.md
```

How they fit together: an agent takes an unblocked question from `queue.md`, investigates, and writes a log entry. It then updates the `hypotheses/` (candidate causes) and `treatments/` (candidate interventions) pages the findings bear on, adds new immediate questions to `queue.md` and future re-checks to `watchlist.md`, and puts what the family should see in `inbox.md`. The log is the record of what was done; `hypotheses/` and `treatments/` are the current synthesis. The full protocol is in [AGENTS.md](../../../AGENTS.md).

Knowledge that isn't about one person (a condition, a drug, an interaction) goes in the shared `knowledge/` folder ([../../knowledge.md](../../knowledge.md)).
