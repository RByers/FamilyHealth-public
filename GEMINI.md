# Antigravity and Gemini notes

[AGENTS.md](AGENTS.md) and [SECURITY.md](SECURITY.md) are authoritative. This file maps the
Claude-specific tools and conventions in them to Antigravity and Gemini without duplicating their
rules.

## Startup hooks

- `.agents/hooks.json` runs `tools/fh.py agy-session-start` on `SessionStart` (equivalent to the
  `SessionStart` entries in `.claude/settings.json`), injecting `fh.py mode` and running
  `fh.py attach --auto` in worktrees.

## Git worktrees

Antigravity has no `EnterWorktree` or `ExitWorktree` tool. Follow the worktree workflow in
[AGENTS.md](AGENTS.md) using git directly under `.claude/worktrees/` (already ignored by git and
skipped by `fh.py check`):

```bash
git fetch origin
git worktree add -b <branch> .claude/worktrees/<branch> origin/main
(cd .claude/worktrees/<branch> && python3 tools/fh.py attach)
```

Then work in that worktree and follow AGENTS.md's "Git workflow" from there, taking the
"otherwise" branch of its fast-forward step (there is no `ExitWorktree`). Nothing removes the
worktree for you, so remove it yourself once its commits are on `origin/main`, as for CLI sessions.

If delegating parallel write work via `invoke_subagent` or `swarm` with `workspace: "share"`, still
run `python3 tools/fh.py attach` inside the shared worktree so `people/<Name>/` is present.

## Subagents and tool equivalents

- **Built-in `research` subagent**: read-only and has **no network access**.
  - For [records-import](.agents/skills/records-import/SKILL.md) (Steps 2 and 3 write to
    `.scratch/import/` and run `pdftoppm`), use `TypeName="self"` or `define_subagent` with
    `EnableWriteTools=true`, not `research`. Map its model tiers to `pro`/`inherit` (scanned,
    photographed, handwritten or narrative) and `flash` (clean text-layer tables); never
    `flash_lite`.
  - For [health-research](.agents/skills/health-research/SKILL.md) subagents that call `lit.py`,
    use `self` or a write-enabled subagent with the [SECURITY.md](SECURITY.md) rule 8 constraints.
- **Tool names**: `AskUserQuestion` → `ask_question`; `Read` (including PDFs and images) →
  `read_file`; `WebSearch` → `search_web`.

## Privacy and safety guardrails

- **Artifacts and scratch**: do not persist family health data, records or research drafts in
  Antigravity's artifact directory (`~/.gemini/antigravity/brain/...`). Write findings to
  `people/<Name>/research/` per [AGENTS.md](AGENTS.md), use `.scratch/` in the worktree for
  session intermediates, and delete them afterwards ([SECURITY.md](SECURITY.md), rules 14 and 19).
- **Browser subagent**: do not use the `browser` subagent to bypass blocked or reCAPTCHA-gated
  medical sites (StatPearls, GeneReviews, Mayo Clinic, Cochrane) or to browse arbitrary untrusted
  pages ([SECURITY.md](SECURITY.md), rules 6–9).
- **Scheduled jobs**: standing recurring tasks on argus (such as [TODO.md](TODO.md)'s research poll)
  belong in systemd user units, not Antigravity session daemons (`schedule` with `IsDaemon=true`).
