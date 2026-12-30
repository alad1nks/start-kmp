---
name: code-review
description: Review a proposed change or branch for regressions, platform risks, module boundaries and missing tests.
---

# Review the complete change

1. Confirm the intended base and scope. Inspect `git diff <base>...HEAD`, `git diff HEAD`
   and new files in `git status --short`. Stay on the current branch and leave files untouched.
2. Trace changed behavior through [module boundaries](../../../docs/architecture.md), callers,
   Koin bindings, source sets and affected targets. Check state restoration, stored values,
   localized fallback and error paths where relevant. Check direct output, exceptions and
   release logging against [AGENTS.md](../../../AGENTS.md).
<!-- if template -->
3. Check [generated variants](../template-maintenance/SKILL.md) for missing inputs and stale
   instructions. Confirm CI still exercises affected paths and rejects unexpected skips.
<!-- endif -->

Compare the available test evidence with the changed paths and [PR checks](../../../.github/workflows/pr-checks.yml).
Report actionable findings in severity order. For each give file and line, triggering scenario,
expected behavior, actual consequence and a reproducing check. If none, say so. List remaining
coverage gaps and uncertain assumptions separately.
