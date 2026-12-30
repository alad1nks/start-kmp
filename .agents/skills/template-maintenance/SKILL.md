---
name: template-maintenance
description: Maintain setup.sh, generated project contents or platform selection when changing modules, resources, instructions or CI in start-kmp.
---

# Maintain standalone output

1. Trace the changed input through the [maintenance map](../../../README.md#maintaining-the-template)
   and [project_init.py](../../../tools/project_init.py). Compare a full app with the smallest affected
   platform and language subsets. Include both sides of any conditional.
2. Update the explicit inputs, substitutions and selected jobs together. For a new setting add
   its raw key to `PREFERENCE_KEYS`. Keep unrelated local files out. Preserve the offline plan,
   dry run, identifier scan and rejection of unsafe sources and existing destinations.
3. Extend [setup tests](../../../tools/test_project_init.py) for expected output and omissions.
   For CI changes check [job selection](../../../.github/ci/affected_checks.py) and the
   [final verdict](../../../.github/workflows/pr-checks.yml). Keep the direct needs list complete.
4. Have the lead confirm new inputs appear in `git ls-files`. Run `python3 -m unittest discover -s tools`.
   Generate an example outside the checkout with `./setup.sh`, inspect its diff against expectations
   and run affected builds from that directory. Report selections, files, checks and unbuilt targets.
