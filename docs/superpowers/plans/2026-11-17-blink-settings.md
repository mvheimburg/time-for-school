# School alert blinking implementation plan

**Goal:** Configure blinking in the integration and reliably restore its lights.
**Architecture:** Extend existing config/options forms and persist blink settings
in entry options, falling back to restored state for existing installations.
Capture light states before any commands and join all blink work before cleanup.
**Tech stack:** Python, Home Assistant config flows, pytest, Ruff, hassfest.
**Spec:** ../specs/2026-11-17-blink-settings-design.md

## Constraints and review focus

Keep service keys and entity IDs stable; no card changes or new dependencies.
Preserve current settings on upgrade, unknown light states, and cancellation
ordering. One failed light must not strand the others. Save/abort must preserve
Home Assistant's configuration flow semantics.

### Task 1: Integration blink settings

- [x] Add failing flow and runtime tests for count/interval defaults, validation,
  save, abort, reload, legacy restore and public service persistence.
- [x] Extend `config_flow.py` number selectors and translations (`en`, `nb`).
  Load options after restored state; persist service blink changes to options.
- [x] Run new tests and the existing alert tests; expect all to pass.

### Task 2: Restore light state reliably

- [x] Add failing behavior tests using stateful delayed services for overlap,
  completion, stop, reload, retrigger, failed commands and unavailable lights.
- [x] Update `alert.py`: snapshot valid light states before turn-off, await
  commands, join blink work, and restore from a single cleanup path.
- [x] Run all tests, Ruff and hassfest; inspect final diff.
- [x] Document configuration location/timing and restoration behavior in README;
  bump project/manifest together. Commit component and umbrella gitlink locally.

## Verification and review

- Baseline: 20 tests passed. New flow tests first failed on missing fields and
  persistence; fixed forms/runtime passed the then-complete 30-test suite.
- Running the light regression tests against the original `alert.py` reproduced
  9 failures, including wrong final state, slow-command ordering, reload,
  retrigger, stop with pending I/O, and unavailable lights.
- Final restoration is shielded and awaited so a late or repeated stop cannot
  interrupt it. The corresponding test failed before this protection.
- Independent review found that unchanged saved service options canceled the
  timer without causing a reload. Three new tests reproduced this; unchanged
  settings now follow ordinary runtime rescheduling.
- Final full suite: `python -m pytest -q` — 49 passed.
- `ruff check custom_components tests` and `git diff --check` passed.
- hassfest from Home Assistant 2026.2.3: `Invalid integrations: 0`.
- Project and manifest versions agree at 0.5.0. No hardware test or publication.
