"""Keep the environment preparation script, its host list and the workflows that run it aligned with the build."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/prepare-checks.sh"
WORKFLOW = ROOT / ".github/workflows/copilot-setup-steps.yml"
CHECKS = ROOT / ".github/workflows/pr-checks.yml"
sys.path[:0] = [str(ROOT / ".github/ci"), str(ROOT / "tools")]
import pr_results
import project_init


class PrepareChecksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SCRIPT.read_text()
        lines = cls.text.splitlines()
        end = next(i for i, line in enumerate(lines) if not line.startswith("#"))
        cls.header = "\n".join(lines[:end])
        # Commands only: no comment lines, trailing comments or the embedded Gradle init script.
        code = re.sub(r"<< 'EOF'.*?^EOF$", "", "\n".join(lines[end:]), flags=re.S | re.M)
        cls.code = re.sub(r"(^|\s)#.*$", "", code, flags=re.M)

    def test_posix_shell_accepts_the_script(self):
        result = subprocess.run(["sh", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.text.startswith("#!/bin/sh\n"))
        self.assertNotRegex(self.code, r"\b(sudo|curl|wget|apt-get|brew|sdkmanager)\b")

    def test_preparation_never_renders_screenshots(self):
        # The variable is removed once and never assigned, exported or passed to a command.
        self.assertEqual(re.findall(r".*GITHUB_ACTIONS.*", self.code), ["unset GITHUB_ACTIONS"])
        self.assertLess(self.code.index("unset GITHUB_ACTIONS"), self.code.index("gradle help"))
        self.assertNotRegex(self.text, r"(?i)roborazzi")
        self.assertNotRegex(WORKFLOW.read_text(), r"(?i)roborazzi|GITHUB_ACTIONS")

    def test_header_names_every_host_of_the_wrapper_and_daemon_jvm(self):
        hosts = set()
        for path in ("gradle/gradle-daemon-jvm.properties", "gradle/wrapper/gradle-wrapper.properties"):
            found = set(re.findall(r"https\\?://([^/\s]+)", (ROOT / path).read_text()))
            self.assertTrue(found, path)
            hosts |= found
        repositories = {"google": "dl.google.com", "mavenCentral": "repo.maven.apache.org",
                        "gradlePluginPortal": "plugins.gradle.org"}
        settings = (ROOT / "settings.gradle.kts").read_text()
        self.assertEqual(set(re.findall(r"^ {8}(\w+)(?:\(\)| \{)$", settings, re.M)), set(repositories))
        # No file of the build names this one: the portal redirects the plugin files there.
        hosts.add("plugins-artifacts.gradle.org")
        for host in sorted(hosts | set(repositories.values())):
            self.assertRegex(self.header, rf"(?m)^#\s+{re.escape(host)}\s", host)
        criteria = (ROOT / "gradle/gradle-daemon-jvm.properties").read_text()
        vendor = re.search(r"^toolchainVendor=(\w+)$", criteria, re.M)[1]
        version = re.search(r"^toolchainVersion=(\d+)$", criteria, re.M)[1]
        self.assertIn(f"vendor {vendor.capitalize()}, version {version}", self.header)
        # Code repeats no host: the mirror address lives only in the generated init script.
        self.assertNotRegex(self.code, r"https?://")

    def test_every_task_is_a_documented_check(self):
        # Every build goes through gradle(), which prints the command first.
        self.assertIn('gradle() { echo "+ ./gradlew $*"; ./gradlew "$@"; }', self.code)
        self.assertEqual(self.code.count("./gradlew"), 2)
        runs = re.findall(r"\b(?:run \w+|gradle) ([:\w]+(?: [:\w]+)*)", self.code)
        tasks = [task for arguments in runs for task in arguments.split()]
        self.assertEqual(tasks[:2], ["help", "detekt"])
        agents = (ROOT / "AGENTS.md").read_text()
        checks = re.search(r"^## Choose checks from the root\n(.*?)(?=^## |\Z)", agents, re.S | re.M)[1]
        documented = set(re.findall(r"[:\w]+", " ".join(re.findall(r"`\./gradlew ([^`]+)`", checks))))
        for task in tasks[1:]:
            self.assertIn(task, documented, f"{task} is not a check in AGENTS.md")
        for platform in ("desktop", "android", "web"):
            self.assertRegex(self.code, rf"selected {platform}; then")
            self.assertTrue((ROOT / f"{platform}App").is_dir())

    def test_copilot_hook_runs_the_script_with_the_pr_check_setup(self):
        workflow = WORKFLOW.read_text()
        self.assertEqual(re.findall(r"^  ([\w-]+):\n    runs-on: (.+)$", workflow, re.M),
                         [("copilot-setup-steps", "ubuntu-latest")])
        timeouts = [int(value) for value in re.findall(r"timeout-minutes: (\d+)", workflow)]
        self.assertEqual(len(timeouts), 1)
        self.assertLessEqual(timeouts[0], 59)
        # GitHub documents only the permissions of the job for Copilot. Other runs also honor the first block.
        self.assertIn("\npermissions:\n  contents: read\n", workflow)
        self.assertIn("\n    permissions:\n      contents: read\n    steps:\n", workflow)
        self.assertEqual(workflow.count("permissions:"), 2)
        self.assertEqual(re.findall(r"^\s+- run: (.+)$|^\s+run: (.+)$", workflow, re.M),
                         [("sh .agents/prepare-checks.sh", "")])
        self.assertNotIn("${{", workflow)
        self.assertEqual(workflow.count("persist-credentials: false"), workflow.count("actions/checkout@"))
        self.assertRegex(workflow, r"java-version: '21'\n\s+distribution: 'corretto'")
        # Dependabot then raises the same actions in both workflows together.
        checks = (ROOT / ".github/workflows/pr-checks.yml").read_text()
        actions = set(re.findall(r"uses: (\S+)", workflow))
        self.assertEqual(len(actions), 2)
        self.assertLessEqual(actions, set(re.findall(r"uses: (\S+)", checks)))
        for path in (".github/workflows/copilot-setup-steps.yml", ".agents/prepare-checks.sh"):
            self.assertIn(f"      - {path}\n", workflow)


class PrepareChecksRunTest(unittest.TestCase):
    """Run the script in a bare project whose wrapper and sleep are stubs. No build starts."""

    def prepare(self, *arguments, modules=("desktopApp", "androidApp", "webApp"), files=(), **variables):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / ".agents").mkdir()
        shutil.copy(SCRIPT, root / ".agents")
        for module in modules:
            (root / module).mkdir()
        for file in files:
            (root / file).touch()
        (root / "bin").mkdir()
        (root / "bin/sleep").write_text("#!/bin/sh\n")
        # The stub records what it sees and fails the first FAIL_TIMES runs of FAIL_TASK.
        (root / "gradlew").write_text(
            "#!/bin/sh\necho \"${GITHUB_ACTIONS:-unset} $*\" >> calls\n[ \"$1\" = \"${FAIL_TASK:-}\" ] || exit 0\n"
            "[ \"$(grep -c \" $1\" calls)\" -gt \"${FAIL_TIMES:-9}\" ]\n")
        for stub in ("bin/sleep", "gradlew"):
            (root / stub).chmod(0o755)
        env = {"PATH": f"{root / 'bin'}:{os.environ['PATH']}", "HOME": str(root / "home"),
               "GITHUB_ACTIONS": "true", **variables}
        result = subprocess.run(["sh", str(root / ".agents/prepare-checks.sh"), *arguments], env=env,
                                cwd=root / "bin", capture_output=True, text=True)
        calls = (root / "calls").read_text().splitlines() if (root / "calls").exists() else []
        self.assertFalse(set(p.name for p in root.iterdir()) - {".agents", "bin", "gradlew", "calls", "home",
                                                                *modules, *files})
        return root, result, calls

    def test_a_failing_group_does_not_stop_the_others(self):
        _, result, calls = self.prepare(FAIL_TASK="jvmTest", ANDROID_HOME="/sdk")
        self.assertEqual(calls, ["unset help", "unset detekt", "unset jvmTest :desktopApp:jar",
                                 "unset testAndroidHostTest :androidApp:assembleDebug",
                                 "unset :webApp:jsBrowserDistribution"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("+ ./gradlew jvmTest :desktopApp:jar\n", result.stdout)
        self.assertEqual(result.stdout.splitlines()[-1],
                         "prepare-checks: passed: detekt android web; failed: desktop; skipped: none")

    def test_platforms_follow_modules_arguments_and_the_sdk(self):
        _, result, calls = self.prepare()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(calls, ["unset help", "unset detekt", "unset jvmTest :desktopApp:jar",
                                 "unset :webApp:jsBrowserDistribution"])
        self.assertIn("skipped: android (no Android SDK configured)", result.stdout)
        _, result, calls = self.prepare(modules=("webApp",), ANDROID_SDK_ROOT="/sdk")
        self.assertEqual(calls, ["unset help", "unset detekt", "unset :webApp:jsBrowserDistribution"])
        self.assertTrue(result.stdout.endswith("passed: detekt web; failed: none; skipped: none\n"))
        _, result, calls = self.prepare("web", "desktop", ANDROID_HOME="/sdk")
        self.assertEqual([call.split()[1] for call in calls],
                         ["help", "detekt", "jvmTest", ":webApp:jsBrowserDistribution"])
        for sdk in ({"ANDROID_HOME": "/sdk"}, {"ANDROID_SDK_ROOT": "/sdk"}, {"files": ("local.properties",)}):
            with self.subTest(sdk=sdk):
                self.assertEqual(self.prepare("android", **sdk)[2][2:],
                                 ["unset testAndroidHostTest :androidApp:assembleDebug"])
        _, result, calls = self.prepare("desktop", "web", modules=("webApp",))
        self.assertEqual(calls, ["unset help", "unset detekt", "unset :webApp:jsBrowserDistribution"])
        self.assertTrue(result.stdout.endswith("failed: none; skipped: desktop (not in this project)\n"))
        self.assertEqual(self.prepare("ios")[1].returncode, 2)

    def test_startup_is_retried_before_giving_up(self):
        _, result, calls = self.prepare(FAIL_TASK="help", FAIL_TIMES="2")
        self.assertEqual((result.returncode, calls[:4]), (0, ["unset help"] * 3 + ["unset detekt"]))
        _, result, calls = self.prepare(FAIL_TASK="help")
        self.assertEqual((result.returncode, calls), (1, ["unset help"] * 3))
        self.assertIn("Gradle cannot start", result.stdout)

    def test_mirror_is_written_only_on_request_into_the_gradle_user_home(self):
        root, _, _ = self.prepare("desktop")
        self.assertFalse((root / "home").exists())
        root, result, _ = self.prepare("--maven-central-mirror", "desktop")
        written = root / "home/.gradle/init.d/maven-central-mirror.init.gradle"
        self.assertIn("https://maven-central.storage-download.googleapis.com/maven2/", written.read_text())
        self.assertIn(f"Wrote {written}\n", result.stdout)
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        root, _, _ = self.prepare("--maven-central-mirror", GRADLE_USER_HOME=other.name)
        self.assertTrue(Path(other.name, "init.d/maven-central-mirror.init.gradle").is_file())
        self.assertFalse((root / "home").exists())


class GeneratedProjectsTest(unittest.TestCase):
    """The PR job that generates one project per matrix value and runs the script inside it. No build starts."""

    @classmethod
    def setUpClass(cls):
        jobs = dict(re.findall(r"^  ([\w-]+):\n((?:    .*\n|\n)*)", CHECKS.read_text(), re.M))
        cls.job, cls.lint = jobs["generated-projects"], jobs["lint"]
        cls.projects = re.search(r"^        project: \[(.+)\]$", cls.job, re.M)[1].split(", ")
        cls.generate, cls.check = map(textwrap.dedent, re.findall(r"^        run: \|\n((?: {10}.*\n)+)", cls.job, re.M))

    def options(self, project):
        """Run the generation step against a stub generator and return the options it received."""
        with tempfile.TemporaryDirectory() as temp:
            stub = Path(temp, "setup.sh")
            stub.write_text('#!/bin/sh\nprintf "%s\\0" "$@" > arguments\n')
            stub.chmod(0o755)
            subprocess.run(["bash", "-e", "-c", self.generate], cwd=temp, check=True,
                           env={**os.environ, "PROJECT": project, "RUNNER_TEMP": temp})
            arguments = Path(temp, "arguments").read_text().split("\0")[:-1]
        self.assertEqual((arguments[0], arguments[-2:]), ("--non-interactive", ["--output", f"{temp}/project"]))
        return dict(zip(arguments[1:-2:2], arguments[2:-2:2]))

    def plan(self, options):
        """Let the generator validate the options and plan the project without writing it."""
        with tempfile.TemporaryDirectory() as temp:
            command = ["./setup.sh", "--non-interactive", "--dry-run", "--output", Path(temp, "project")]
            return subprocess.run(command + [word for option in options.items() for word in option],
                                  cwd=ROOT, capture_output=True, text=True)

    def test_job_runs_the_script_with_the_setup_of_the_other_gradle_jobs(self):
        steps = re.split(r"(?m)^(?=      - )", self.job)
        self.assertEqual(steps[1:3], re.split(r"(?m)^(?=      - )", self.lint)[1:3])
        self.assertIn("persist-credentials: false", steps[1])
        self.assertRegex(steps[2], r"java-version: '21'\n\s+distribution: 'corretto'")
        for line in ("    runs-on: ubuntu-latest\n", "      fail-fast: false\n"):
            self.assertIn(line, self.job)
        self.assertLessEqual(int(re.search(r"^    timeout-minutes: (\d+)$", self.job, re.M)[1]), 59)
        self.assertNotRegex(self.job, r"(?i)permissions:|secrets|roborazzi|GITHUB_ACTIONS")
        # Expressions stay out of the scripts. The matrix value arrives through the environment.
        self.assertEqual(re.findall(r"^.*\$\{\{.*$", self.job, re.M),
                         [re.search(r"^    if: .+$", self.lint, re.M)[0], "          PROJECT: ${{ matrix.project }}"])
        # Without arguments the script checks every platform that the project has.
        self.assertEqual(self.check.splitlines()[0],
                         'sh "$RUNNER_TEMP/project/.agents/prepare-checks.sh" | tee "$RUNNER_TEMP/checks.log"')

    def test_job_fails_when_the_script_fails_or_skips_a_platform(self):
        # The pipe hides the status of the script unless the step names the shell, which sets pipefail.
        self.assertIn("      - name: Check the project\n        shell: bash\n", self.job)
        for summary, status, passes in (("passed: detekt android; failed: none; skipped: none", 0, True),
                                        ("passed: detekt; failed: android; skipped: none", 1, False),
                                        ("passed: detekt; failed: none; skipped: android (no Android SDK configured)",
                                         0, False)):
            with self.subTest(summary=summary), tempfile.TemporaryDirectory() as temp:
                stub = Path(temp, "project/.agents/prepare-checks.sh")
                stub.parent.mkdir(parents=True)
                stub.write_text(f'echo "+ ./gradlew help"\necho "prepare-checks: {summary}"\nexit {status}\n')
                shell = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"]
                result = subprocess.run(shell + [self.check], cwd=temp, capture_output=True, text=True,
                                        env={**os.environ, "RUNNER_TEMP": temp})
                self.assertEqual(result.returncode == 0, passes, result.stderr)
                self.assertIn(f"prepare-checks: {summary}\n", result.stdout)

    def test_job_runs_the_browser_tests_of_a_project_with_web(self):
        for modules, status, output, passes in ((("webApp",), 0, ":core:storage:js:jsBrowserTest\n", True),
                                                (("webApp",), 1, ":core:storage:js:jsBrowserTest\n", False),
                                                ((), 1, "", True)):
            with self.subTest(modules=modules, status=status), tempfile.TemporaryDirectory() as temp:
                project = Path(temp, "project")
                for folder in (".agents", *modules):
                    (project / folder).mkdir(parents=True)
                (project / ".agents/prepare-checks.sh").write_text("echo 'skipped: none'\n")
                (project / "gradlew").write_text(f'#!/bin/sh\necho "$*"\nexit {status}\n')
                (project / "gradlew").chmod(0o755)
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", self.check], cwd=temp, text=True,
                                        capture_output=True, env={**os.environ, "RUNNER_TEMP": temp})
                self.assertEqual((result.returncode == 0, result.stdout), (passes, "skipped: none\n" + output))

    def test_projects_cover_every_platform_and_each_default_language(self):
        chosen = {project: self.options(project) for project in self.projects}
        self.assertEqual({project: (options["--platforms"], options["--languages"])
                          for project, options in chosen.items()},
                         {"android": ("android", "kk"), "desktop": ("desktop", "kk,ru"),
                          "ios-web": ("ios,web", "en,ru"), "limits": ("all", "all")})
        defaults = {next(code for code in project_init.LANGUAGES
                         if options["--languages"] == "all" or code in options["--languages"].split(","))
                    for options in chosen.values()}
        self.assertEqual(len(defaults), min(len(project_init.LANGUAGES), len(chosen)),
                         "Give each project in generated-projects of pr-checks.yml its own default language.")
        for project, options in chosen.items():
            with self.subTest(project=project):
                self.assertEqual(len(options), 5)
                planned = self.plan(options)
                self.assertEqual(planned.returncode, 0, planned.stderr)
                # PR results prints the job name unchanged.
                name = f"generated-projects ({project})"
                self.assertIn(f"[`{name}`]", pr_results.job_table([{"name": name, "id": 1}], "https://example.org"))
        # A name that needs escaping in Kotlin, XML and HTML reaches a project of every platform.
        for project in ("android", "desktop", "ios-web"):
            self.assertTrue(set('"$&') < set(chosen[project]["--app-name"]), project)
            self.assertFalse(chosen[project]["--app-name"].isascii(), project)

    def test_one_project_has_the_longest_names_the_generator_accepts(self):
        options = self.options("limits")
        for option in ("--app-name", "--project-name", "--package"):
            with self.subTest(option=option):
                planned = self.plan({**options, option: options[option] + "x"})
                self.assertEqual(planned.returncode, 2, "Lengthen the name in pr-checks.yml: the limit has grown.")
                self.assertIn(f"shorten {option}\n", planned.stderr)


if __name__ == "__main__":
    unittest.main()
