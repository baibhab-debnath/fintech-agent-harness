# Analyst Desk — Skill + Memory

## Purpose

Extend the existing Analyst Desk lead agent (`agent.py`) with two more
`deepagents` capabilities that the current build doesn't demonstrate yet:
a **Skill** (progressive-disclosure domain knowledge) and **Memory**
(persistent learnings across runs). Both plug into `create_deep_agent`
alongside the existing subagents, filesystem backend, and `publish_memo`
interrupt — nothing about the existing architecture changes except the
backend and the lead's system prompt.

This also gives the demo a second live-audience moment beyond the
approval interrupt: reject a memo with feedback, then `git diff
memory/AGENTS.md` to show the lesson persisted to disk.

## Non-goals

- No `StoreBackend` / LangGraph `Store`-based cross-thread memory — the
  git-tracked `memory/AGENTS.md` file already satisfies "long-term memory"
  for this demo's purposes (confirmed with the user).
- No new subagents, no changes to `publish_memo`, `tools.py`, or `run.py`'s
  CLI flow beyond what falls out of enabling memory.
- No skills beyond the one memo-house-style skill.

## Backend routing

Replace the single `FilesystemBackend(root_dir="workspace")` with a
`CompositeBackend`. Confirmed against the installed `deepagents` source
(`CompositeBackend._get_backend_and_key`): a matched route prefix is
**stripped** before the remaining path is resolved against that route's
backend — e.g. with route `"/skills/"` → `FilesystemBackend(root_dir="skills")`,
the virtual path `/skills/memo-house-style/SKILL.md` resolves to
`skills/memo-house-style/SKILL.md` on disk (not
`skills/skills/memo-house-style/SKILL.md`). Each tracked directory
therefore needs its own backend instance rooted directly at that
directory:

```python
backend = CompositeBackend(
    default=FilesystemBackend(root_dir="workspace", virtual_mode=True),
    routes={
        "/skills/": FilesystemBackend(root_dir="skills", virtual_mode=True),
        "/memory/": FilesystemBackend(root_dir="memory", virtual_mode=True),
    },
)
```

- Default route — unchanged, still ephemeral/gitignored, still where
  `/findings/*.md` goes.
- `/skills/` and `/memory/` — each routed to its own tracked repo
  directory as shown above.

`publish_memo` is unaffected — it's a plain Python tool that writes to
`memo/`, not routed through any backend.

## Skill

`skills/memo-house-style/SKILL.md` (tracked in git) — a skill file with a
name/description header (per `deepagents`' skill format) and a body
holding everything currently hardcoded in `LEAD_SYSTEM_PROMPT` about memo
shape:

- The six required sections: Summary, Business Overview, Financial
  Health, Recent News, Risks, one-line stance.
- The exact disclaimer line: `Demo output for illustration only — not
  investment advice.`
- The tone rule: this is a research summary, not a buy/sell
  recommendation.

`create_deep_agent(..., skills=["/skills/"])` makes `deepagents` list this
skill's name and description in the system prompt up front (progressive
disclosure); the lead only pulls the full file via `read_file` when it's
actually drafting. Confirmed against the installed source
(`deepagents/middleware/skills.py`'s `_list_skills_with_errors`): each
entry in `skills=[...]` must be a *container* directory that holds one or
more skill subdirectories (`source_path/skill-name/SKILL.md`) — not the
path to a single skill's own directory. `/skills/` is the container (routed
to the tracked `skills/` dir); `memo-house-style/` is the one skill inside
it.

`LEAD_SYSTEM_PROMPT` step 4 changes from spelling out the format inline to:
"Read the memo-house-style skill, then synthesize the memo accordingly."

## Memory

`memory/AGENTS.md` (tracked in git), seeded with two baseline house
preferences:

```markdown
# Analyst Desk house preferences

- Quantify risk in concrete terms (numbers, ranges), not just adjectives
  like "significant" or "notable".
- Never use definitive buy/sell language — this is a research summary,
  not a recommendation.
```

Wired via `create_deep_agent(..., memory=["/memory/AGENTS.md"])`. No new
prompt engineering is needed: `deepagents`' built-in `MemoryMiddleware`
system prompt already instructs the agent to call `edit_file` on the
memory source when the user gives feedback on its work. Since `run.py`'s
existing reject path already sends `{"type": "reject", "message":
<feedback>}` back into the conversation, turning memory on should be
enough to make the lead persist that feedback on its own — this is a
default-behavior bet the smoke test below verifies.

## Permissions

One addition to `create_deep_agent(..., permissions=[...])`: deny writes
to `/skills/**`. The agent only ever needs to read the skill; there's no
reason it should be able to edit the tracked skill file, accidentally or
otherwise.

```python
from deepagents.middleware.filesystem import FilesystemPermission

permissions=[
    FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny"),
]
```

(`FilesystemPermission` is a `@dataclass`, not a plain dict — confirmed
against the installed source after a first attempt with a dict literal
raised `AttributeError: 'dict' object has no attribute 'mode'` inside
`deepagents`' own permission-to-interrupt conversion.)

## Demo script addition

After Task 3 (fan-out) and before the interrupt approval:

6. Reject the memo once with feedback, e.g. "hedge the stance more."
   Watch the lead retry and re-request approval.
7. After approving, run `git diff memory/AGENTS.md` in a terminal next to
   Studio/CLI — show the new line the lead saved.
8. Before the next take: `git checkout memory/AGENTS.md` to reset to the
   seeded baseline.

README gets a note about the reset step so repeated demo runs don't
compound each other's learned preferences.

## Testing

- Unit test: `skills/memo-house-style/SKILL.md` and `memory/AGENTS.md`
  both exist and are non-empty (no LLM call — pure file checks).
- Integration smoke test (same `OPENAI_API_KEY`-`skipif` pattern as
  `test_agent_smoke.py`): run the graph for one ticker, reject the first
  `publish_memo` interrupt with a specific feedback string (e.g. "always
  mention regulatory risk explicitly"), approve the retry, then assert
  `memory/AGENTS.md`'s content grew longer than the seeded baseline and
  is still valid markdown. Exact wording can't be asserted (model-
  generated), so the check is: file changed, file is non-trivially
  longer, seeded lines are still present (memory is additive, not
  replaced).
- Reset `memory/AGENTS.md` to its seeded content at the end of the test
  (or run it against a `tmp_path`-copied working directory) so the test
  doesn't leave the repo's tracked file dirty.

## Project structure changes

```
Fin-DA/
  agent.py                            # CompositeBackend, skills=, memory=, permissions=
  skills/
    memo-house-style/
      SKILL.md                        # new, tracked
  memory/
    AGENTS.md                         # new, tracked, seeded baseline
  tests/
    test_skill_and_memory_files.py    # new, pure file checks
    test_agent_smoke.py               # extended with a reject-then-remember case
  README.md                           # demo script + reset-between-takes note
```
