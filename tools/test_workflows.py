"""Workflow invariants. No YAML parser is available, so these rely on the plain layout used here."""

import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"
PNG = b"\x89PNG\r\n\x1a\n"
# Values a branch, PR or caller controls. They reach scripts only through env.
UNTRUSTED = r"github\.event\b|github\.(?:head_ref|base_ref|ref_name|ref)\b|\binputs\."
SAMPLE = """\
name: Sample

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    environment: release
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          persist-credentials: false
      - env:
          KEY: ${{ secrets.KEY }}
          TITLE: ${{ github.event.pull_request.title }}
        run: |
          ./gradlew build
          echo "$TITLE"
"""


def parse(text):
    """Split a workflow into its header and jobs. Fail rather than lose a line."""
    header, body = text.split("\njobs:\n", 1)
    jobs = dict(re.findall(r"^  ([\w-]+):\n((?:    .*\n|\n)*)", body, flags=re.M))
    kept = "".join(f"  {name}:\n{job}" for name, job in jobs.items())
    if kept != body:
        lost = next((line for line, same in zip_longest(body.splitlines(), kept.splitlines()) if line != same), None)
        raise ValueError(f"Unexpected workflow layout at: {(lost or '').strip()}")
    return header + "\n", jobs


def permissions(block, indent):
    """Return the permissions declared at this indentation, or None without one. Fail rather than misread a value."""
    match = re.search(rf"^{indent}permissions:(.*)\n((?:{indent}  .*\n)*)", block, flags=re.M)
    if not match:
        return None
    if match[1].strip():
        if match[1].strip() != "{}":
            raise ValueError("List each permission")
        return {}
    granted = {}
    for line in match[2].splitlines():
        entry = re.fullmatch(r" *([\w-]+): (read|write|none)", line)
        if not entry:
            raise ValueError(f"Unsupported permission line: {line.strip()}")
        granted[entry[1]] = entry[2]
    return granted


def secret_names(text):
    return set(re.findall(r"\bsecrets\.([A-Za-z_]\w*)", text)) - {"GITHUB_TOKEN"}


def steps(job):
    return re.split(r"(?m)^(?=      - )", job)[1:]


def run_blocks(text):
    """Yield every run script, written inline or as a block."""
    lines = text.splitlines()
    for number, line in enumerate(lines):
        match = re.match(r"( *(?:- )?)run: (.*)", line)
        if not match:
            continue
        if match[2][0] not in "|>":
            yield match[2]
            continue
        block = []
        for following in lines[number + 1:]:
            if following.strip() and len(following) - len(following.lstrip()) <= len(match[1]):
                break
            block.append(following)
        yield textwrap.dedent("\n".join(block)) + "\n"


def violations(text):
    header, jobs = parse(text)
    default = permissions(header, "")
    found = []
    if re.search(r"secrets\s*\[|\(\s*secrets\s*\)|secrets: inherit", text) or secret_names(header):
        found.append("secrets must be read by name inside a job")
    for name, job in jobs.items():
        own = permissions(job, "    ")
        granted = default if own is None else own
        if granted is None:
            found.append(f"{name}: no permissions")
        if secret_names(job) and not re.search(r"^    environment:", job, flags=re.M):
            found.append(f"{name}: secrets without an environment")
        # prepare-checks.sh runs Gradle as well.
        if re.search(r"gradlew|prepare-checks\.sh", job):
            if granted is None or "write" in granted.values():
                found.append(f"{name}: Gradle with a write token")
            if "- *" in job or any("uses: actions/checkout@" in step and "persist-credentials: false" not in step
                                   for step in steps(job)):
                found.append(f"{name}: Gradle with stored checkout credentials")
    for script in run_blocks(text):
        if any(re.search(UNTRUSTED, expression) for expression in re.findall(r"\$\{\{.*?\}\}", script, flags=re.S)):
            found.append("untrusted value in a run script")
    return found


class WorkflowInvariantTest(unittest.TestCase):
    def test_template_workflows(self):
        paths = sorted(WORKFLOWS.iterdir())
        self.assertLessEqual({"build-and-deploy.yml", "create-release-mobile.yml", "generate-screenshots.yml",
                              "pr-checks.yml", "pr-results.yml", "release-mobile.yml"}, {p.name for p in paths})
        for path in paths:
            with self.subTest(workflow=path.name):
                self.assertEqual(path.suffix, ".yml")
                self.assertEqual(violations(path.read_text()), [])

    def test_violations_are_detected(self):
        self.assertEqual(violations(SAMPLE), [])
        title = "${{ github.event.pull_request.title }}"
        for old, new, expected in (
            ("    environment: release\n", "", "build: secrets without an environment"),
            ("secrets.KEY", "secrets['KEY']", "secrets must be read by name inside a job"),
            ("secrets.KEY", "toJSON(secrets)", "secrets must be read by name inside a job"),
            ("permissions:\n", "env:\n  KEY: ${{ secrets.KEY }}\n\npermissions:\n",
             "secrets must be read by name inside a job"),
            ("permissions:\n  contents: read\n\n", "", "build: no permissions"),
            ("permissions:\n  contents: read\n\n", "", "build: Gradle with a write token"),
            ("  contents: read\n", "  contents: write\n", "build: Gradle with a write token"),
            ("    steps:\n", "    permissions:\n      actions: write\n    steps:\n", "build: Gradle with a write token"),
            ("        with:\n          persist-credentials: false\n", "",
             "build: Gradle with stored checkout credentials"),
            ("persist-credentials: false", "persist-credentials: true", "build: Gradle with stored checkout credentials"),
            ('echo "$TITLE"', f'echo "{title}"', "untrusted value in a run script"),
            ('echo "$TITLE"', "echo ${{ github.head_ref }}", "untrusted value in a run script"),
            ('echo "$TITLE"', "echo ${{ format('{0}', inputs.name) }}", "untrusted value in a run script"),
            ('        run: |\n          ./gradlew build\n          echo "$TITLE"\n',
             "        run: ./gradlew ${{ github.ref_name }}\n", "untrusted value in a run script"),
        ):
            with self.subTest(new=new, expected=expected):
                changed = SAMPLE.replace(old, new)
                self.assertNotEqual(changed, SAMPLE)
                self.assertIn(expected, violations(changed))
        # The preparation script starts Gradle without naming the wrapper in the workflow.
        script = SAMPLE.replace("./gradlew build", "sh .agents/prepare-checks.sh")
        self.assertEqual(violations(script), [])
        self.assertIn("build: Gradle with a write token", violations(script.replace("contents: read", "contents: write")))
        with self.assertRaisesRegex(ValueError, "^Unexpected workflow layout at: # note$"):
            parse(SAMPLE.replace("    runs-on", "  # note\n    runs-on"))
        with self.assertRaises(ValueError):
            violations(SAMPLE.replace("permissions:\n  contents: read\n", "permissions: write-all\n"))
        # A value that is not read exactly could hide a write token.
        for line in ("contents: write # push", "contents: 'write'", "contents:  write", "contents: admin", "# note"):
            for old, new in (("  contents: read\n", f"  {line}\n"),
                             ("    steps:\n", f"    permissions:\n      {line}\n    steps:\n")):
                with self.subTest(new=new), self.assertRaisesRegex(
                        ValueError, f"^Unsupported permission line: {re.escape(line)}$"):
                    violations(SAMPLE.replace(old, new))

    def test_secrets_use_documented_environments(self):
        readme = (ROOT / "README.md").read_text()
        for environment in ("release", "pr-previews"):
            self.assertIn(f"create `{environment}`", readme)
        users = set()
        for path in WORKFLOWS.iterdir():
            for name, job in parse(path.read_text())[1].items():
                secrets = secret_names(job)
                if not secrets:
                    continue
                users.add((path.name, name))
                declared = re.search(r"^    environment:(?: (\S+)|\n      name: (\S+))$", job, flags=re.M)
                self.assertEqual(declared[1] or declared[2],
                                 "pr-previews" if secrets == {"NETLIFY_AUTH_TOKEN"} else "release", name)
                for secret in secrets:
                    self.assertIn(f"`{secret}`", readme)
        self.assertEqual(users, {("build-and-deploy.yml", "build"), ("build-and-deploy.yml", "post-build"),
                                 ("release-mobile.yml", "build"), ("release-mobile.yml", "ios-release"),
                                 ("release-mobile.yml", "post-build"), ("pr-results.yml", "results")})

    def test_only_pushing_jobs_keep_checkout_credentials(self):
        keep = {(path.name, name) for path in WORKFLOWS.iterdir() for name, job in parse(path.read_text())[1].items()
                if any("uses: actions/checkout@" in step and "persist-credentials: false" not in step
                       for step in steps(job))}
        self.assertEqual(keep, {("build-and-deploy.yml", "post-build"), ("release-mobile.yml", "post-build"),
                                ("create-release-mobile.yml", "create"), ("generate-screenshots.yml", "publish")})
        for workflow, name in keep:
            job = parse((WORKFLOWS / workflow).read_text())[1][name]
            self.assertRegex(job, r"      # Keeps the .+ token for the .*push below\.", workflow)
            self.assertRegex(job, r"\bgit push\b", workflow)

    def test_only_listed_jobs_get_a_write_token(self):
        writers = set()
        for path in WORKFLOWS.iterdir():
            header, jobs = parse(path.read_text())
            for name, job in jobs.items():
                own = permissions(job, "    ")
                if "write" in ((permissions(header, "") if own is None else own) or {}).values():
                    writers.add((path.name, name))
        # create pushes the release branch and starts the release, publish pushes the references, recheck starts
        # PR checks and results edits the PR comment. None of them runs code from a feature branch or a PR.
        self.assertEqual(writers, {("create-release-mobile.yml", "create"), ("generate-screenshots.yml", "publish"),
                                   ("generate-screenshots.yml", "recheck"), ("pr-results.yml", "results")},
                         "A job with a write permission must need it and run no code from a feature branch or a PR.")

    def test_generated_workflows(self):
        with tempfile.TemporaryDirectory() as temp:
            for name, platforms in (("one", "desktop"), ("all", "android,ios,desktop,web")):
                with self.subTest(platforms=platforms):
                    out = Path(temp, name)
                    subprocess.run(["./setup.sh", "--non-interactive", "--app-name", "Demo", "--project-name", "demo",
                                    "--package", "com.example.demo", "--platforms", platforms, "--output", out],
                                   cwd=ROOT, check=True, capture_output=True)
                    workflows = {path.name: path.read_text() for path in (out / ".github/workflows").iterdir()}
                    for workflow, text in workflows.items():
                        self.assertEqual(violations(text), [], workflow)
                    # Generate screenshots dispatches PR checks, which every generated project keeps.
                    self.assertIn("gh workflow run pr-checks.yml ", workflows["generate-screenshots.yml"])
                    self.assertRegex(parse(workflows["pr-checks.yml"])[0], r"(?m)^  workflow_dispatch:$")


class ScreenshotWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header, cls.jobs = parse((WORKFLOWS / "generate-screenshots.yml").read_text())

    def test_write_access_is_separate_from_branch_code(self):
        self.assertEqual(list(self.jobs), ["validate-branch", "generate", "publish", "recheck"])
        self.assertEqual(permissions(self.header, ""), {"contents": "read"})
        self.assertIn("group: generate-screenshots-${{ github.ref }}", self.header)
        generate, publish, recheck = (self.jobs[name] for name in ("generate", "publish", "recheck"))
        self.assertIsNone(permissions(generate, "    "))
        self.assertIn("    needs: validate-branch\n", generate)
        for command in ("./gradlew :shared:recordRoborazziJvm -Proborazzi.cleanupOldScreenshots=true",
                        "./gradlew :shared:verifyRoborazziJvm"):
            self.assertIn(command, generate)
        self.assertIn("          name: generated-screenshots\n          path: shared/src/jvmTest/screenshots/\n", generate)
        self.assertIn("        if: always()\n", generate)
        self.assertIn("          name: generated-screenshot-reports\n", generate)

        self.assertEqual(permissions(publish, "    "), {"contents": "write"})
        self.assertIn("    needs: generate\n", publish)
        self.assertEqual(re.findall(r"uses: (\S+)@", publish), ["actions/checkout", "actions/download-artifact"])
        validate, push = run_blocks(publish)
        for script in (validate, push):
            self.assertNotRegex(script, r"gradle|\.github/|\./|\b(?:bash|sh|python3?|eval)\b")
        self.assertRegex(publish, r"shell: python\n        run: \|\n          import os\n")
        for line in ("git config user.name 'github-actions[bot]'\n",
                     "git config user.email '41898282+github-actions[bot]@users.noreply.github.com'\n",
                     'git commit -m "Update screenshot references on Ubuntu" -- "$screenshots"\n',
                     'git push origin "HEAD:refs/heads/$TARGET_BRANCH"\necho \'pushed=true\' >> "$GITHUB_OUTPUT"\n'):
            self.assertIn(line, push)
        self.assertLess(push.index("exit 0"), push.index("git push"))

        self.assertEqual(permissions(recheck, "    "), {"actions": "write", "pull-requests": "read"})
        self.assertIn("    needs: publish\n    if: needs.publish.outputs.pushed == 'true'\n", recheck)
        self.assertIn("      pushed: ${{ steps.push.outputs.pushed }}\n", publish)
        self.assertNotIn("uses:", recheck)
        start, = run_blocks(recheck)
        self.assertIn('-f "head=$GITHUB_REPOSITORY_OWNER:$TARGET_BRANCH"', start)
        self.assertRegex(start, r'(?s)if \[\[ "\$pulls" == 0 \]\]; then\n.*?exit 0\nfi\n'
                                r'gh workflow run pr-checks\.yml --repo "\$GITHUB_REPOSITORY" --ref "\$TARGET_BRANCH"\n')

    def test_only_plain_png_files_replace_references(self):
        script = next(script for script in run_blocks(self.jobs["publish"]) if script.startswith("import "))

        def write(path, data=PNG + b"new"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        def publish(change=None, references=True, link=False):
            with tempfile.TemporaryDirectory() as temp:
                generated = Path(temp, "runner/generated-screenshots")
                target = Path(temp, "repo/shared/src/jvmTest/screenshots")
                write(generated / "kept.png")
                write(generated / "added-1.0_wide.png")
                Path(temp, "repo").mkdir()
                if references:
                    write(target / "kept.png", PNG + b"old")
                    write(target / "obsolete.png", PNG + b"old")
                    write(target / "notes.txt", b"kept")
                if link:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    Path(temp, "elsewhere").mkdir()
                    target.symlink_to(Path(temp, "elsewhere"))
                if change:
                    change(generated)
                before = {path.name: path.read_bytes() for path in target.iterdir()} if target.is_dir() else None
                result = subprocess.run([sys.executable, "-c", script], cwd=Path(temp, "repo"), capture_output=True,
                                        env={**os.environ, "RUNNER_TEMP": str(Path(temp, "runner"))})
                after = {path.name: path.read_bytes() for path in target.iterdir()} if target.is_dir() else None
                return result.returncode == 0, before, after

        accepted = {"kept.png": PNG + b"new", "added-1.0_wide.png": PNG + b"new"}
        self.assertEqual(publish()[::2], (True, {**accepted, "notes.txt": b"kept"}))
        self.assertEqual(publish(references=False)[::2], (True, accepted))
        self.assertEqual(publish(references=False, link=True), (False, {}, {}))
        for name, change in {
            "no files": lambda generated: [path.unlink() for path in generated.iterdir()],
            "another type": lambda generated: write(generated / "notes.txt"),
            "no signature": lambda generated: write(generated / "fake.png", b"GIF89a" + PNG),
            "short file": lambda generated: write(generated / "short.png", PNG[:7]),
            "nested file": lambda generated: write(generated / "nested/inner.png"),
            "directory": lambda generated: (generated / "directory.png").mkdir(),
            "link": lambda generated: (generated / "link.png").symlink_to(generated / "kept.png"),
            "outside link": lambda generated: (generated / "outside").symlink_to(generated.parent),
            "hidden name": lambda generated: write(generated / ".hidden.png"),
            "option name": lambda generated: write(generated / "-rf.png"),
            "space": lambda generated: write(generated / "a b.png"),
            "command": lambda generated: write(generated / "::error::.png"),
            "suffix case": lambda generated: write(generated / "upper.PNG"),
            "trailing suffix": lambda generated: write(generated / "kept.png.sh"),
            "long name": lambda generated: write(generated / ("a" * 121 + ".png")),
        }.items():
            with self.subTest(name):
                passed, before, after = publish(change)
                self.assertFalse(passed)
                self.assertEqual(before, after)

    def test_publish_commits_additions_changes_and_deletions(self):
        validate, push = run_blocks(self.jobs["publish"])
        folder = "shared/src/jvmTest/screenshots"
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp, "output")
            env = {**os.environ, "RUNNER_TEMP": temp, "TARGET_BRANCH": "feature/screens", "GITHUB_OUTPUT": str(output),
                   "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}

            def run(*command, cwd="repo"):
                return subprocess.run(command, cwd=Path(temp, cwd), env=env, check=True, capture_output=True,
                                      text=True).stdout

            for name, data in (("kept.png", b"old"), ("same.png", b"same"), ("obsolete.png", b"old")):
                path = Path(temp, "repo", folder, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(PNG + data)
            run("git", "init", "--bare", "origin.git", cwd="")
            run("git", "init")
            run("git", "add", ".")
            run("git", "-c", "user.name=Lead", "-c", "user.email=lead@example.com", "commit", "-m", "Start")
            run("git", "remote", "add", "origin", str(Path(temp, "origin.git")))
            run("git", "push", "origin", "HEAD:refs/heads/feature/screens")
            Path(temp, "repo/untracked.txt").write_text("local")
            Path(temp, "generated-screenshots").mkdir()
            for name, data in (("kept.png", b"new"), ("same.png", b"same"), ("added.png", b"new")):
                Path(temp, "generated-screenshots", name).write_bytes(PNG + data)

            def publish():
                run(sys.executable, "-c", validate)
                run("bash", "-eo", "pipefail", "-c", push)
                return run("git", "rev-parse", "feature/screens", cwd="origin.git")

            first = publish()
            self.assertEqual(output.read_text(), "pushed=true\n")
            self.assertEqual(run("git", "log", "-1", "--format=%an <%ae> %s", first.strip()),
                             "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com> "
                             "Update screenshot references on Ubuntu\n")
            self.assertEqual(run("git", "diff", "--no-renames", "--name-status", "HEAD~1", "HEAD"),
                             f"A\t{folder}/added.png\nM\t{folder}/kept.png\nD\t{folder}/obsolete.png\n")
            output.unlink()
            self.assertEqual(publish(), first)
            self.assertFalse(output.exists())

    def test_recheck_starts_checks_only_for_an_open_pull_request(self):
        script, = run_blocks(self.jobs["recheck"])
        with tempfile.TemporaryDirectory() as temp:
            gh = Path(temp, "bin/gh")
            gh.parent.mkdir()
            gh.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$GH_LOG"\n'
                          'if [ "$1" = api ]; then [ "$GH_PULLS" != error ] || exit 1; echo "$GH_PULLS"\n'
                          'else [ "$GH_DISPATCH" != error ]; fi\n')
            gh.chmod(0o755)

            def recheck(pulls, dispatch="ok"):
                log, summary = Path(temp, "log"), Path(temp, "summary")
                for path in (log, summary):
                    path.write_text("")
                result = subprocess.run(
                    ["bash", "-eo", "pipefail", "-c", script], cwd=temp, capture_output=True, text=True,
                    env={**os.environ, "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}", "GH_LOG": str(log),
                         "GH_PULLS": pulls, "GH_DISPATCH": dispatch, "TARGET_BRANCH": "feature/screens",
                         "GITHUB_REPOSITORY": "owner/app", "GITHUB_REPOSITORY_OWNER": "owner",
                         "GITHUB_SERVER_URL": "https://github.example", "GITHUB_STEP_SUMMARY": str(summary)})
                return result, log.read_text().splitlines(), summary.read_text()

            query = "api --method GET repos/owner/app/pulls -f state=open -f head=owner:feature/screens --jq "
            dispatch = "workflow run pr-checks.yml --repo owner/app --ref feature/screens"
            result, calls, summary = recheck("0")
            self.assertEqual((result.returncode, len(calls), summary), (0, 1, ""))
            self.assertTrue(calls[0].startswith(query))
            self.assertIn('select(.base.ref == "main" or .base.ref == "master")', calls[0])
            result, calls, summary = recheck("1")
            self.assertEqual((result.returncode, calls[1:]), (0, [dispatch]))
            self.assertIn("(https://github.example/owner/app/actions/workflows/pr-checks.yml)", summary)
            for pulls, failed, expected in (("error", "ok", 1), ("1", "error", 2)):
                result, calls, summary = recheck(pulls, failed)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((len(calls), summary), (expected, ""))
                self.assertIn("::error::Screenshot references were pushed, but PR checks did not start.", result.stdout)


class ManualChecksTest(unittest.TestCase):
    def test_dispatch_runs_every_check(self):
        text = (WORKFLOWS / "pr-checks.yml").read_text()
        header, jobs = parse(text)
        self.assertRegex(header, r"(?m)^  workflow_dispatch:$")
        self.assertIn("  group: pr-checks-${{ github.event.pull_request.number || github.ref }}\n", header)
        # A manual run has no PR. Only the SHAs checked by the selection script may be empty.
        for expression in re.findall(r"\$\{\{(.*?)\}\}", text):
            if re.search(r"github\.event\b", expression) and "||" not in expression:
                self.assertRegex(expression, r"^ github\.event\.pull_request\.(?:base|head)\.sha $")
        script, = run_blocks(jobs["changes"])
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp, "output")
            subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=temp, check=True, capture_output=True,
                           env={**os.environ, "BASE_SHA": "", "HEAD_SHA": "", "RUNNER_TEMP": temp,
                                "GITHUB_OUTPUT": str(output)})
            self.assertEqual(output.read_text(), "skip=[]\n")

    def test_results_ignore_manual_runs(self):
        jobs = parse((WORKFLOWS / "pr-results.yml").read_text())[1]
        self.assertIn("      github.event.workflow_run.event == 'pull_request' &&\n", jobs["report"])
        self.assertIn("        (github.event_name == 'workflow_run' && needs.report.result != 'skipped') ||\n",
                      jobs["results"])


if __name__ == "__main__":
    unittest.main()
