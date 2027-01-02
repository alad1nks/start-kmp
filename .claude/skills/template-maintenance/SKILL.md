---
name: template-maintenance
description: Maintain setup.sh, generated project contents or platform selection when changing modules, resources, languages, instructions or CI in start-kmp.
---

<!-- Copy of .agents/skills/template-maintenance/SKILL.md. Edit that file, then run python3 .github/ci/agent_mirrors.py. -->

# Maintain standalone output

1. Trace the changed input through the [maintenance map](../../../README.md#maintaining-the-template)
   and [project_init.py](../../../tools/project_init.py). Compare a full app with the smallest affected
   platform and language subsets. Include both sides of any conditional.
2. Update the explicit inputs, substitutions and selected jobs together. Register a new module in
   `Project.modules`. For a module it does not list, `source_patterns` copies `commonMain` only,
   so list other source sets and tests there. For a new setting add its raw key to `PREFERENCE_KEYS`.
   Keep unrelated local files out. Preserve the offline plan, dry run, identifier scan and rejection
   of unsafe sources and existing destinations.
3. `gradle` and `render` edit some template lines by pattern and fail with an error when a pattern
   stops matching. Keep those lines in shape or change the pattern in the same edit. Portable Markdown
   has platform and template conditions only, so keep language codes and names out of it.
4. Extend [setup tests](../../../tools/test_project_init.py) for expected output and omissions. They pick up
   a new module by themselves, so assert only what some selections get and others omit.
   For CI changes check [job selection](../../../.github/ci/affected_checks.py) and the
   [final verdict](../../../.github/workflows/pr-checks.yml). Keep the direct needs list complete.
5. The setup tests copy only tracked files, so have the lead stage new inputs with `git add <paths>`
   first. Run `python3 -m unittest discover -s tools`. Generate an example outside the checkout with
   `./setup.sh`, inspect its diff against expectations and run `sh .agents/prepare-checks.sh` there.
   PR checks do the same for the four projects of `generated-projects`. Report selections, files,
   checks and unbuilt targets.
