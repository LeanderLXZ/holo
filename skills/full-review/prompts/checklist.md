**Checklist** — what to look for, in one place:

*Surface — do the layers that describe the project agree with each other and with the code?*

- `ai_context/` ↔ `docs/` ↔ implementation, and `docs/requirements.md` ↔ `docs/architecture/*`: conflicts, ambiguities, stale descriptions, promises the code does not keep, "doc says A, code does B, sample says C".
- **Decisions pair**: every `#N` in the `ai_context/decisions.md` index has a matching `#N` in the `docs/decisions.md` archive and vice versa, under the same section (skip when the project has no `docs/decisions.md`); no `decisions.md #N` citation anywhere in the repo points at a number absent from the index.
- **Data contracts** (schema / proto / OpenAPI / Pydantic / SQL DDL …) cover the core data structures the docs promise; no field-name drift between schema, code and docs.
- **Prompt templates** do not reference stale fields, old flows or removed files.
- **Committed samples** under `## Example artifact directories` match the spec, `ai_context/handoff.md §Current State`, README and docs.
- **`.gitignore` versus reality**: ignored paths that are tracked, local artifacts that are neither ignored nor meant to be committed.
- **Unsupported "done" claims**: anything stated as done / verified (handoff, README, docs) that the repo state does not back up.

*Code — does it hook up, and is what it does correct?*

- **Wiring**: names, fields, params, return values, gates still coherent across modules and with the docs.
- **Correctness**: edge cases, null / None, exception paths, concurrency, retry / rollback, error handling that hides bugs; data-loss, security and performance risks in new or long-unreviewed code; uncovered state-machine / gate / invariant branches; gaps in phase / recovery / commit-gate logic.
- **Core components**: each component named in `## Core component keywords` actually delivers the gating and validation the docs promise — look for "doc claims it will block, code does not block".
- **Hollow checks**: programmatic validations that are no-ops, empty or missing.
- **Leftovers**: legacy logic, half-migrated state, dead code.
