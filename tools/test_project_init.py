"""Black-box setup tests. Never run Gradle or render screenshots here."""

import itertools
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

if sys.version_info >= (3, 11):
    import tomllib

ROOT = Path(__file__).resolve().parents[1]
APP = 'Дала & "Tea" $5'
OPTIONS = ["--non-interactive", "--app-name", APP, "--project-name", "Dala-App", "--package", "kz.example.dala"]
PLATFORMS = {"android": "android", "ios": "ios", "desktop": "jvm", "web": "js"}
RESOURCES = Path("resources/src/commonMain/composeResources")
CATALOGS = ((RESOURCES, "strings.xml"), ("androidApp/src/debug/res", "catalog.xml"))
LANGUAGES = {"en": "English", "ru": "Russian", "kk": "Kazakh"}
ROLES = {"explorer", "reviewer", "verifier"}
# LANGUAGES as project_init.py writes it, and the same tuple with a code that no real language uses.
CODES = "(" + ", ".join(f'"{code}"' for code in LANGUAGES) + ")"
MORE_CODES = CODES[:-1] + ', "qq")'
SOURCES = "com/alad1nks/startkmp"
# Tracked files that a full project omits. A path ending in a slash covers the directory.
TEMPLATE_ONLY = {".agents/skills/pr-workflow/", ".agents/skills/template-maintenance/", ".github/rulesets/main.json",
                 ".github/scripts/", ".github/workflows/build-and-deploy.yml",
                 ".github/workflows/create-release-mobile.yml", ".github/workflows/release-mobile.yml",
                 "setup.sh", "tools/"}
PRIVATE = (".git", "local.properties", "release-key.jks", ".env")
# Claude Code reads copies of the skills and roles. This tool writes them, in the template and in every app.
MIRRORS = ".github/ci/agent_mirrors.py"
HOOK = ".claude/hooks/block-local-screenshots.sh"
TEMPLATE_ONLY |= {path.replace(".agents", ".claude") for path in TEMPLATE_ONLY if path.startswith(".agents/skills/")}
PLATFORM_TERMS = {
    "android": r"Android\b|androidApp|androidMain|assembleDebug|HostTest|\bAGP\b|build-android",
    "ios": r"\biOS\b|iosApp|iosMain|iosSimulator|Xcode|build-ios",
    "desktop": r"Desktop|jvm(?:Main|Test)|build-jvm|unit-tests|screenshot|roborazzi",
    "web": r"\bWeb\b|webApp|webMain|js(?:Main|Test|Browser)|localStorage|build-js|test-js|pr-results",
}


def check_jobs(workflow):
    body = workflow.split("jobs:\n", 1)[1]
    return dict(re.findall(r"^  ([\w-]+):\n((?:    .*\n|\n)*)", body, flags=re.M))


def dependencies(job):
    return re.search(r"^    needs: \[(.+)\]$", job, re.M)[1].split(", ")


class PrReadyTest(unittest.TestCase):
    def test_only_selected_skips_are_allowed(self):
        jobs = check_jobs((ROOT / ".github/workflows/pr-checks.yml").read_text())
        ready = jobs.pop("pr-ready")
        # The jobs of the template itself: one always runs and one runs whenever lint does.
        self.assertNotRegex(jobs["project-init"], r"(?m)^    (?:if|needs):")
        condition = re.compile(r"^    needs: changes\n(?:    #.*\n)*    if: (.+)$", re.M)
        self.assertEqual(condition.findall(jobs["generated-projects"]), condition.findall(jobs["lint"]))
        self.assertCountEqual(dependencies(ready), jobs)
        self.assertIn("    if: always()\n", ready)
        self.assertIn("toJSON(needs)", ready)
        self.assertIn("shell: python\n", ready)
        script = textwrap.dedent(ready.split("run: |\n", 1)[1])

        def passes(needs):
            result = subprocess.run([sys.executable, "-c", script], capture_output=True,
                                    env={**os.environ, "NEEDS": json.dumps(needs)})
            return result.returncode == 0

        success = {name: {"result": "success"} for name in jobs}
        self.assertFalse(passes(success))
        success["changes"]["outputs"] = {"skip": "[]"}
        self.assertTrue(passes(success))
        self.assertFalse(passes({}))
        for result in ("failure", "cancelled", "skipped", "unknown", None):
            with self.subTest(result=result):
                self.assertFalse(passes({**success, "screenshots": {"result": result}}))

        def selection(skip):
            return {"result": "success", "outputs": {"skip": skip}}

        docs = {name: {"result": "skipped"} for name in jobs if name not in ("changes", "project-init")}
        rules = selection(json.dumps(sorted(docs.keys() - {"generated-projects"})))
        self.assertTrue(passes({**success, **docs, "changes": rules}))
        self.assertFalse(passes({**success, **docs, "changes": rules, "generated-projects": {"result": "failure"}}))
        allowed = {**success, "changes": selection('["build-ios"]'), "build-ios": {"result": "skipped"}}
        self.assertTrue(passes(allowed))
        for result in ("failure", "cancelled"):
            self.assertFalse(passes({**allowed, "build-ios": {"result": result}}))
        for job in ("changes", "project-init", "generated-projects", "lint"):
            self.assertFalse(passes({**allowed, job: {"result": "skipped"}}))
        for invalid in ("", "null", "{}", '"build-ios"', '["changes"]', '["project-init"]', '["generated-projects"]',
                        '["unknown"]'):
            self.assertFalse(passes({**success, "changes": selection(invalid)}))

    def test_disabled_main_ruleset(self):
        config = json.loads((ROOT / ".github/rulesets/main.json").read_text())
        self.assertEqual(config["enforcement"], "disabled")
        self.assertEqual(config["target"], "branch")
        self.assertEqual(config["conditions"], {"ref_name": {"include": ["refs/heads/main"], "exclude": []}})
        self.assertEqual(config["bypass_actors"], [])
        rules = {rule["type"]: rule.get("parameters") for rule in config["rules"]}
        self.assertCountEqual(rules, ["pull_request", "required_status_checks", "non_fast_forward"])
        self.assertEqual(rules["pull_request"]["required_approving_review_count"], 0)
        self.assertFalse(rules["pull_request"]["require_code_owner_review"])
        self.assertFalse(rules["pull_request"]["require_last_push_approval"])
        self.assertEqual(rules["required_status_checks"]["required_status_checks"],
                         [{"context": "pr-ready", "integration_id": 15368}])
        self.assertFalse(rules["required_status_checks"]["strict_required_status_checks_policy"])


class SetupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "build").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.template = cls.work / "template copy"
        paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT, text=True)
        for path in set(paths.rstrip("\0").split("\0")) | {"setup.sh", "tools/project_init.py"}:
            target = cls.template / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, target)
        for path in PRIVATE:
            (cls.template / path).write_bytes(b"private\x00startkmp")

    def setup_project(self, *args, answers="", success=True):
        # Another working directory proves that the script finds its own files.
        result = subprocess.run([self.template / "setup.sh", *args], input=answers, text=True,
                                capture_output=True, cwd=self.work)
        self.assertEqual(result.returncode, 0 if success else 2, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def check_links(self, root, source, text):
        root = root.resolve()
        for link in re.findall(r"\]\(([^)\s]+)\)", text):
            url = urlsplit(link)
            if url.scheme in ("https", "http"):
                continue
            target = (source.parent / unquote(url.path) if url.path else source).resolve()
            self.assertTrue(target.is_relative_to(root) and target.exists(), f"{source}: {link}")
            if url.fragment and target.suffix == ".md":
                headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                self.assertIn(unquote(url.fragment), anchors, f"{source}: {link}")

    def check_instructions(self, root, platforms, languages=LANGUAGES):
        template = root == self.template
        skills = {"pr-workflow", "template-maintenance"} if template else set()
        if "desktop" in platforms:
            skills.add("screenshot-workflow")
        expected = {"docs/architecture.md", "docs/settings.md", ".agents/prepare-checks.sh", ".claude/settings.json"}
        if "desktop" in platforms:
            expected.add(HOOK)
        expected.update(f"{folder}/skills/{name}/SKILL.md" for name in skills for folder in (".agents", ".claude"))
        expected.update(f".codex/agents/{name}.toml" for name in ROLES)
        expected.update(f".claude/agents/{name}.md" for name in ROLES)
        actual = {p.relative_to(root).as_posix() for folder in (".agents", ".claude", ".codex", "docs")
                  for p in (root / folder).rglob("*") if p.is_file()}
        if template:
            self.assertFalse(expected - actual, f"Missing template instructions: {expected - actual}")
            for folder in (".agents", ".claude"):
                self.assertEqual({p.parent.name for p in (root / folder / "skills").glob("*/SKILL.md")}, skills)
        else:
            self.assertEqual(actual, expected)
            for folder in (".agents/skills", ".claude/skills", ".claude/hooks"):
                self.assertEqual((root / folder).exists(), "desktop" in platforms, folder)
        for path in sorted(expected | {"README.md", "AGENTS.md", MIRRORS}):
            source = root / path
            text = source.read_text()
            if source.suffix == ".md":
                self.check_links(root, source, text)
            if source.name == "SKILL.md":
                # The project uses a two-field YAML header with plain, single-line scalars.
                header = re.match(r"^---\nname: ([a-z0-9-]+)\ndescription: ([A-Za-z][^\n]*)\n---\n", text)
                self.assertIsNotNone(header, path)
                self.assertEqual(header[1], source.parent.name)
                self.assertNotRegex(header[2], r":(?:\s|$)|\s#|[<>]")
                self.assertTrue(text[header.end():].strip(), path)
            if path.startswith(".claude/skills/"):
                original = path.replace(".claude", ".agents", 1)
                head, note, body = text.partition(f"\n<!-- Copy of {original}. Edit that file, then run python3 {MIRRORS}. -->\n")
                self.assertTrue(note, path)
                self.assertEqual(head + body, (root / original).read_text(), path)
            if source.suffix == ".toml" and sys.version_info >= (3, 11):
                role = tomllib.loads(text)
                self.assertEqual(role["name"], source.stem)
                for key in ("description", "developer_instructions"):
                    self.assertTrue(role[key].strip(), path)
                self.assertNotIn("model", role)
                self.assertNotIn("sandbox_mode", role)
                self.assertNotIn("approval_policy", role)
            unchanged = source.suffix in (".toml", ".sh", ".py") or path.startswith(".claude/agents/")
            if unchanged and not template:
                self.assertEqual(source.read_bytes(), (self.template / path).read_bytes(), path)
            # The script names every platform and decides what to run from the folders present.
            if template or path == ".agents/prepare-checks.sh":
                continue
            self.assertNotRegex(text, r"(?i)<!-- (?:if|endif)|start-?kmp|alad1nks|setup\.sh|project[_-]init|"
                                      r"pr-workflow|template-maintenance|unittest discover -s tools|"
                                      r"project\.modules|source_patterns|PREFERENCE_KEYS", path)
            prose = re.sub(r"https?://\S+", "", text)
            for platform in PLATFORMS.keys() - set(platforms):
                self.assertNotRegex(prose, "(?i)" + PLATFORM_TERMS[platform], path)
            if set(platforms) == {"web"}:
                self.assertNotRegex(prose, r"(?i)DataStore", path)
            for code in LANGUAGES.keys() - set(languages):
                self.assertNotRegex(prose, rf"(?i)\b{code}\b|language_{code}\b|\b{LANGUAGES[code]}\b", path)
        if not template:
            readme = (root / "README.md").read_text()
            self.assertIn("AGENTS.md", readme)
            self.assertEqual(".agents/skills/screenshot-workflow/SKILL.md" in readme, "desktop" in platforms)
            self.assertIn("Enabled languages are " + ", ".join(languages) + ".", readme)
            for phrase in ("python3 " + MIRRORS, "(.claude/settings.json)", "sh .agents/prepare-checks.sh"):
                self.assertIn(phrase, readme)
            for phrase in ("blocks local screenshot rendering", "Generate screenshots starts PR checks"):
                self.assertEqual(phrase in readme, "desktop" in platforms, phrase)

    def check_claude(self, out, platforms):
        desktop = "desktop" in platforms
        check = subprocess.run([sys.executable, "-B", MIRRORS, "--check"], capture_output=True, text=True, cwd=out)
        self.assertEqual((check.returncode, check.stdout, check.stderr), (0, "", ""))
        settings = (out / ".claude/settings.json").read_text()
        expected = (self.template / ".claude/settings.json").read_text()
        if not desktop:
            # The same layout without the hook and the rule that guard screenshots.
            expected = re.sub(r',\n  "hooks": \{\n.*\n  \}(?=\n\}\n$)', "", expected, flags=re.S)
            expected = expected.replace(',\n      "Edit(/shared/src/jvmTest/screenshots/**)"', "")
        self.assertEqual(settings, expected)
        self.assertEqual("hooks" in json.loads(settings), desktop)
        named = re.findall(r"(?:\(/|CLAUDE_PROJECT_DIR/)([\w./-]+)", settings)
        self.assertEqual(bool(named), desktop)
        for path in named:
            self.assertTrue((out / path).exists(), path)
        self.assertEqual((out / ".gitattributes").read_bytes(), (self.template / ".gitattributes").read_bytes())
        self.assertEqual((out / HOOK).is_file(), desktop)
        if desktop:
            self.assertEqual((out / HOOK).read_bytes(), (self.template / HOOK).read_bytes())
            self.assertIn(HOOK, named)
            self.assertEqual(subprocess.run(["sh", "-n", out / HOOK], capture_output=True).returncode, 0)

    def test_template_instructions(self):
        self.check_instructions(self.template, PLATFORMS)

    def test_invalid_instruction_blocks_fail_before_writing(self):
        source = self.template / "AGENTS.md"
        original = source.read_text()
        self.addCleanup(source.write_text, original)
        target = self.work / "invalid-instructions"
        for block in ("<!-- if unknown -->\n<!-- endif -->", "<!-- endif -->", "<!-- if web -->",
                      "<!-- if web -->\n<!-- if desktop -->\n<!-- endif -->\n<!-- endif -->"):
            with self.subTest(block=block):
                source.write_text(original + "\n" + block + "\n")
                self.setup_project(*OPTIONS, "--output", target, success=False)
                self.assertFalse(target.exists())

    def test_changed_template_contracts_fail_before_writing(self):
        desktop, mobile, kazakh = ("--platforms", "desktop"), ("--platforms", "ios"), ("--languages", "kk")
        job = "  wrapper-validation:\n    runs-on: ubuntu-latest\n    steps:\n      - run: true\n\n"
        region = "\t\t\t\ten,\n"
        # Template path, its text, the edit, setup options and the reported contract. Empty text appends the edit.
        cases = (
            ("settings.gradle.kts", 'include(":core:data")', 'include(":core:data") // data', (), "one include("),
            ("settings.gradle.kts", 'include(":core:data")\n', "", (), "one include("),
            ("core/designsystem/build.gradle.kts", "    jvm()\n", "    jvm {\n    }\n", ("--platforms", "android"),
             "jvm remains without desktop"),
            ("feature/settings/build.gradle.kts", "", "\ndependencies {\n    androidRuntimeClasspath(libs.compose.uiTooling)\n}\n",
             mobile, "androidRuntimeClasspath remains without android"),
            ("core/model/build.gradle.kts", "    android {\n", "    android { // library\n", mobile,
             "android remains without android in 'android { // library'"),
            ("core/model/build.gradle.kts", "    android {\n", "    android { // library\n",
             (*mobile, "--package", "kz.android.dala"), "android remains without android in 'android { // library'"),
            ("core/model/build.gradle.kts", "    js {\n", "    js(IR) {\n", mobile, "js remains without web"),
            ("core/model/build.gradle.kts", "    iosArm64()\n", "    iosArm64()\n\n", desktop, "iosArm64 remains without ios"),
            ("shared/build.gradle.kts", "\ndependencies {\n", "\ndependencies { // debug\n", mobile, "matched 0 times"),
            ("shared/build.gradle.kts", "    listOf(\n", "    listOf( // devices\n", desktop, "matched 0 times"),
            ("shared/build.gradle.kts", '\nroborazzi {\n    outputDir.set(layout.projectDirectory.dir("src/jvmTest/screenshots"))',
             '\nval references = "src/jvm" + "Test/screenshots"\n\nroborazzi { // references\n'
             "    outputDir.set(layout.projectDirectory.dir(references))", mobile, "matched 0 times, expected 1"),
            ("resources/build.gradle.kts", '                "kk" to "values-kk",\n', "", (), '"kk" to "values-kk"'),
            ("resources/build.gradle.kts", '"en" to "values",\n                "ru"', '"en" to "values", "ru"', (),
             "mapOf"),
            ("gradle/libs.versions.toml", 'agp = "', 'androidGradlePlugin = "', mobile, "no entry starts with 'agp '"),
            ("gradle.properties", "", "\norg.gradle.parallel=true\n", (), "android.* properties after #Android"),
            ("gradle.properties", "#Android\n", "# Android\n", (), "android.* properties after #Android"),
            (".editorconfig", "max_line_length = 120", "max_line_length = off", (), "max_line_length"),
            (".github/workflows/pr-checks.yml", "  pr-ready:\n", job + "  pr-ready:\n", (), "wrapper-validation"),
            (".github/workflows/pr-checks.yml", "  project-init:\n", "  project-init: # template\n", (), "unreadable job id"),
            (".github/workflows/pr-checks.yml", "android ios desktop web", "android ios web desktop", (), "android ios desktop web"),
            ("tools/project_init.py", "LANGUAGES = " + CODES, "LANGUAGES = " + MORE_CODES, (),
             "Keep LANGUAGES and the NAME(\"code\") entries"),
            (f"core/model/src/commonMain/kotlin/{SOURCES}/core/model/Language.kt", 'KAZAKH("kk"),', 'KAZAKH("kk"),\n    OTHER("qq"),',
             (), "Keep LANGUAGES and the NAME(\"code\") entries"),
            (f"core/model/src/commonMain/kotlin/{SOURCES}/core/model/Language.kt", 'RUSSIAN("ru"),', 'RUSSIAN("ru"), // Cyrillic',
             kazakh, "Language.kt"),
            (f"feature/settings/src/commonMain/kotlin/{SOURCES}/feature/settings/SettingsScreen.kt",
             "Language.RUSSIAN to Res.string.language_ru,", "Language.RUSSIAN to\n    Res.string.language_ru,", kazakh,
             "Removed language remains"),
            (f"feature/settings/src/commonMain/kotlin/{SOURCES}/feature/settings/SettingsScreen.kt",
             "Language.RUSSIAN to Res.string.language_ru,", "Pair(Language.RUSSIAN, Res.string.language_ru),", kazakh,
             "SettingsScreen.kt"),
            (f"feature/settings/src/jvmTest/kotlin/{SOURCES}/feature/settings/NewTest.kt", None,
             "package com.alad1nks.startkmp.feature.settings\n\nval language = Language.RUSSIAN\n", (*desktop, *kazakh),
             "Removed language remains in feature/settings/src/jvmTest/kotlin/kz/example/dala/feature/settings/NewTest.kt"),
            (f"resources/src/commonMain/kotlin/{SOURCES}/resources/AppResource.kt", '"en_$key"', '"en_" + key', (), "en_$key"),
            (f"resources/src/jvmTest/kotlin/{SOURCES}/resources/AppResourceTest.kt",
             'assertEquals("Settings", getString(title.localized("xx")))',
             'assertEquals(\n    "Settings",\n    getString(title.localized("xx")),\n)', (), "AppResourceTest.kt"),
            (f"resources/src/jvmTest/kotlin/{SOURCES}/resources/AppResourceTest.kt",
             'assertEquals("Баптаулар", getString(title.localized("kk")))',
             'assertEquals(\n    "Баптаулар",\n    getString(title.localized("kk")),\n)', ("--languages", "en"),
             "Removed language remains in resources/src/jvmTest/kotlin/kz/example/dala/resources/AppResourceTest.kt"),
            (f"resources/src/jvmTest/kotlin/{SOURCES}/resources/AppResourceTest.kt", "FallsBackToEnglish", "UsesEnglish", (),
             "FallsBackToEnglish"),
            (f"shared/src/jvmTest/kotlin/{SOURCES}/ui/AppScreenshotTest.kt", "fun homeCompact", "fun homeSmall", kazakh,
             "homeCompact"),
            (f"shared/src/jvmTest/kotlin/{SOURCES}/ui/AppScreenshotTest.kt", 'systemLanguage = "en"', "systemLanguage = null",
             kazakh, "systemLanguage"),
            (f"core/storage/common/src/commonMain/kotlin/{SOURCES}/core/storage/common/StorageImpl.kt", '= "language"',
             '= "locale"', (), "StorageImpl.kt"),
            (f"desktopApp/src/main/kotlin/{SOURCES}/main.kt", 'title = "startkmp"', 'title = "Start"', (), "main.kt"),
            (str(RESOURCES / "values/languages.xml"), 'name="language_ru"', "name='language_ru'", kazakh, "languages.xml"),
            ("androidApp/src/main/res/values/strings.xml", ">startkmp<", "> startkmp <", (), "strings.xml"),
            ("webApp/src/webMain/resources/index.html", 'lang="en"', "lang='en'", (), "index.html"),
            ("webApp/src/webMain/resources/index.html", "<title>startkmp</title>", "<title>Start</title>", (), "index.html"),
            ("iosApp/Configuration/Config.xcconfig", ".startkmp$(TEAM_ID)", ".startkmp.$(TEAM_ID)", (), "Config.xcconfig"),
            ("iosApp/iosApp.xcodeproj/project.pbxproj", "developmentRegion = en;", 'developmentRegion = "en";', (),
             "developmentRegion"),
            ("iosApp/iosApp.xcodeproj/project.pbxproj", region, region.replace("en", '"en"'), (), "project.pbxproj"),
            ("iosApp/iosApp.xcodeproj/project.pbxproj", "\t\t\t\tBase,\n", "\t\t\t\tBase,\n\t\t\t\tde,\n", (), "knownRegions"),
            ("iosApp/iosApp/Info.plist", '<plist version="1.0">\n<dict>', '<plist version="1.0">\n  <dict>', (), "Info.plist"),
            ("iosApp/iosApp/Info.plist", '<plist version="1.0">\n<dict>\n', '<plist version="1.0">\n<dict>\n'
             "\t<key>CFBundleLocalizations</key>\n\t<array>\n\t\t<string>de</string>\n\t</array>\n", (),
             "the generator writes CFBundleLocalizations itself"),
            (f"shared/src/jvmTest/kotlin/{SOURCES}/ui/AppScreenshotTest.kt", "    @Test\n    fun homeCompact()",
             "    @Test\n    fun profile() = Unit\n\n    @Test\n    fun homeCompact()", kazakh, "AppScreenshotTest.kt"),
            (".claude/settings.json", "/jvmTest/screenshots/**)", "/jvmTest/**)", mobile,
             "one Edit(/shared/src/jvmTest/screenshots/**)"),
            (".claude/settings.json", '"hooks": {', '"hooks":  {', (), "layout of json.dumps"),
            (".claude/settings.json", HOOK, ".claude/hooks/guard.sh", mobile, "one hook that runs " + HOOK),
            (".codex/agents/explorer.toml", 'name = "explorer"', 'name = "guide"', mobile,
             "explorer.toml: expected name"),
        )
        target = self.work / "contracts"
        for path, old, new, options, error in cases:
            with self.subTest(path=path, new=new):
                source = self.template / path
                original = None if old is None else source.read_text()
                if old:
                    self.assertIn(old, original)
                source.write_text(original.replace(old, new) if old else (original or "") + new)
                try:
                    message = self.setup_project(*OPTIONS, *options, "--output", target, success=False)
                    preview = self.setup_project(*OPTIONS, *options, "--output", target, "--dry-run", success=False)
                finally:
                    source.unlink() if old is None else source.write_text(original)
                    shutil.rmtree(target, ignore_errors=True)
                self.assertEqual(preview, message)
                self.assertIn(error, message)
                self.assertNotIn("Traceback", message)
                self.assertEqual(message.splitlines()[-1].split(": ")[:2], ["setup.sh", "error"])
                self.assertFalse(target.exists())
        self.setup_project(*OPTIONS, "--output", target, "--dry-run")

    def test_template_edits_and_packages_that_only_resemble_leftovers_pass(self):
        # A toolchain call is not a target, and text before the first job belongs to no job.
        for path, old, new in (
            ("core/model/build.gradle.kts", "kotlin {\n", "kotlin {\n    jvmToolchain(21)\n"),
            (".github/workflows/pr-checks.yml", "jobs:\n", "jobs:\n\n  # Selection comes first.\n"),
        ):
            source = self.template / path
            original = source.read_text()
            self.assertEqual(original.count(old), 1, path)
            self.addCleanup(source.write_text, original)
            source.write_text(original.replace(old, new))
        out = self.work / "resembling"
        self.setup_project(*OPTIONS, "--platforms", "android", "--output", out)
        self.assertIn("    jvmToolchain(21)\n", (out / "core/model/build.gradle.kts").read_text())
        self.assertIn("\njobs:\n  changes:\n", (out / ".github/workflows/pr-checks.yml").read_text())
        # A package segment may equal the Gradle target of a platform the project leaves out.
        for package, platforms in (("com.example.js", "android,ios,desktop"), ("com.example.ios", "android"),
                                   ("com.example.jvm", "android,web"), ("com.example.android", "desktop"),
                                   ("com.js.app", "android"), ("io.jvm.tools", "ios"), ("js.ios.jvm", "web")):
            with self.subTest(package=package, platforms=platforms):
                self.setup_project("--non-interactive", "--app-name", "Dala", "--project-name", "dala", "--package", package,
                                   "--platforms", platforms, "--output", self.work / "segment", "--dry-run")

    def test_languages_have_one_list(self):
        source = self.template / "tools/project_init.py"
        original = source.read_text()
        self.addCleanup(source.write_text, original)
        source.write_text(original.replace("LANGUAGES = " + CODES, "LANGUAGES = " + MORE_CODES))
        self.assertIn(f"comma-separated {','.join(LANGUAGES)},qq (default all)", self.setup_project("--help"))
        self.assertIn(f"Languages ({','.join(LANGUAGES)},qq) [all]", self.setup_project(answers="A\nb\nkz.example\n\n\n", success=False))

    def test_readme_and_the_resource_test_cover_every_language(self):
        readme = (self.template / "README.md").read_text()
        *names, last = LANGUAGES.values()
        for words in (f"{', '.join(names)} and {last} translations", f"`--languages` accepts `{','.join(LANGUAGES)}`",
                      f"language in {' → '.join(LANGUAGES).upper()} order"):
            self.assertIn(words, readme)
        suite = (self.template / f"resources/src/jvmTest/kotlin/{SOURCES}/resources/AppResourceTest.kt").read_text()
        for code in LANGUAGES:
            self.assertIn(f'localized("{code}")', suite)

    def test_another_language_needs_one_line_in_each_list(self):
        # The template items of "Add a language" in docs/settings.md, applied for a made-up code.
        kotlin = f"src/commonMain/kotlin/{SOURCES}"
        screen = f"feature/settings/{kotlin}/feature/settings/SettingsScreen.kt"
        row = "                        Language.{} to Res.string.language_{},\n"
        last = list(LANGUAGES)[-1]
        for path, old, new in (
            ("tools/project_init.py", CODES, MORE_CODES),
            (f"core/model/{kotlin}/core/model/Language.kt", '    KAZAKH("kk"),\n',
             '    KAZAKH("kk"),\n    OTHER("qq"),\n'),
            ("resources/build.gradle.kts", f'"{last}" to "values-{last}",\n',
             f'"{last}" to "values-{last}",\n                "qq" to "values-qq",\n'),
            (screen, ".language_kk\n", ".language_kk\nimport com.alad1nks.startkmp.resources.language_qq\n"),
            (screen, row.format("KAZAKH", "kk"), row.format("KAZAKH", "kk") + row.format("OTHER", "qq")),
            (str(RESOURCES / "values/languages.xml"), "</resources>",
             '    <string name="language_qq">Other</string>\n</resources>'),
        ):
            source = self.template / path
            original = source.read_text()
            self.assertEqual(original.count(old), 1, path)
            self.addCleanup(source.write_text, original)
            source.write_text(original.replace(old, new))
        for folder, filename in CATALOGS:
            target = self.template / folder / "values-qq"
            target.mkdir()
            self.addCleanup(shutil.rmtree, target)
            shutil.copy(self.template / folder / "values" / filename, target)
        for codes, folders in (("all", ["values", *(f"values-{code}" for code in [*LANGUAGES, "qq"][1:])]), ("qq", ["values"])):
            with self.subTest(languages=codes):
                out = self.work / ("more-" + codes)
                self.setup_project(*OPTIONS, "--languages", codes, "--output", out)
                selected = [*LANGUAGES, "qq"][-len(folders):]
                mapping = (out / "resources/build.gradle.kts").read_text()
                self.assertEqual(re.findall(r'^ +"(\w+)" to "([\w-]+)",$', mapping, re.M), list(zip(selected, folders)))
                info = plistlib.loads((out / "iosApp/iosApp/Info.plist").read_bytes())
                self.assertEqual(info["CFBundleLocalizations"], selected)
                self.assertIn('OTHER("qq")', next(out.rglob("Language.kt")).read_text())
                self.assertIn("Res.string.language_qq", next(out.rglob("SettingsScreen.kt")).read_text())

    def test_long_names_fit_or_name_the_option_to_shorten(self):
        limit = int(re.search(r"^max_line_length = (\d+)$", (self.template / ".editorconfig").read_text(), re.M)[1])
        longest = {"--package": "kz." + "a" * 52, "--project-name": "A" * 53, "--app-name": "Ы" * 97}
        out = self.work / "long"
        self.setup_project("--non-interactive", *itertools.chain(*longest.items()), "--output", out)
        sources = [*out.rglob("*.kt"), *out.rglob("*.kts")]
        self.assertTrue(sources)
        for source in sources:
            for line in source.read_text().splitlines():
                if not line.startswith(("package ", "import ")):
                    self.assertLessEqual(len(line), limit, source)
        for option, value in longest.items():
            with self.subTest(option=option):
                names = {**longest, option: value + "a"}
                target = self.work / ("too-long" + option)
                message = self.setup_project("--non-interactive", *itertools.chain(*names.items()),
                                             "--output", target, success=False)
                self.assertRegex(message, rf"\.kts?:\d+ has {limit + 1} columns, over the limit of {limit}: shorten {option}\n")
                self.assertFalse(target.exists())
        # A character that Kotlin escapes or stores as two code units counts twice.
        for app in ("$" * 49, "\U0001f600" * 49):
            message = self.setup_project("--non-interactive", *itertools.chain(*{**longest, "--app-name": app}.items()),
                                         "--output", self.work / "too-long", success=False)
            self.assertRegex(message, r": shorten --app-name\n")
        # A name that the long line holds only as a part of the package is not blamed.
        message = self.setup_project("--non-interactive", "--app-name", "aaaaaaaaaaaa", "--project-name", "aaaaaaaaaaaaa",
                                     "--package", "kz." + "a" * 53, "--output", self.work / "too-long", success=False)
        self.assertRegex(message, r": shorten --package\n")
        # The limits that README gives for projects without Desktop.
        for platforms, option, length in (("android", "--package", 75), ("ios", "--package", 80),
                                          ("web", "--package", 80), ("web", "--project-name", 80),
                                          ("android,ios,web", "--project-name", 53)):
            for extra in (0, 1):
                with self.subTest(platforms=platforms, option=option, length=length + extra):
                    names = {"--app-name": "Dala", "--project-name": "dala", "--package": "kz.example.dala"}
                    prefix = "kz." if option == "--package" else ""
                    names[option] = prefix + "a" * (length + extra - len(prefix))
                    self.setup_project("--non-interactive", *itertools.chain(*names.items()), "--platforms", platforms,
                                       "--output", self.work / "limit", "--dry-run", success=not extra)

    def test_full_project_includes_modules_sources_and_namespaced_keys(self):
        out = self.work / "full"
        self.setup_project(*OPTIONS, "--output", out)
        modules = {p.parent.relative_to(self.template).as_posix() for p in self.template.rglob("build.gradle.kts")
                   if p.parent != self.template}
        for root in (self.template, out):
            includes = re.findall(r'^include\(":(.+)"\)$', (root / "settings.gradle.kts").read_text(), re.M)
            self.assertCountEqual([name.replace(":", "/") for name in includes], modules)
            for module in modules:
                self.assertTrue((root / module / "build.gradle.kts").is_file(), module)
        sources = {p.relative_to(self.template).as_posix() for p in self.template.rglob("*.kt")}
        self.assertEqual({p.relative_to(out).as_posix() for p in out.rglob("*.kt")},
                         {p.replace(SOURCES + "/", "kz/example/dala/") for p in sources})

        def keys(root):
            source = next((root / "core/storage/common").rglob("StorageImpl.kt")).read_text()
            block = re.search(r"^object SettingsKeys \{(.*?)^\}", source, re.M | re.S)
            self.assertIsNotNone(block)
            body = re.sub(r"/\*.*?\*/", "", block[1], flags=re.S)
            constants = re.findall(r'^\s*const\s+val\s+(\w+)\s*(?::\s*String\s*)?=\s*"([^"]+)"', body, re.M)
            self.assertTrue(constants)
            self.assertEqual(len(constants), len(re.findall(r"^\s*const\s+val\b", body, re.M)))
            return dict(constants)

        self.assertEqual(keys(out), {name: "kz.example.dala." + value for name, value in keys(self.template).items()})

    def check_omissions(self, out):
        def listed(path):
            return {e for e in TEMPLATE_ONLY if path == e or e.endswith("/") and path.startswith(e)}

        shipped = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
        omitted = {p.relative_to(self.template).as_posix() for p in self.template.rglob("*") if p.is_file()}
        omitted = {p for p in omitted if p.replace(SOURCES, "kz/example/dala") not in shipped} - set(PRIVATE)
        self.assertEqual({p for p in omitted if not listed(p)}, set(), "Ship these inputs or list them")
        self.assertEqual({p for p in shipped if listed(p)}, set(), "Shipped despite TEMPLATE_ONLY")
        self.assertEqual(TEMPLATE_ONLY - set().union(*map(listed, omitted)), set(), "Stale TEMPLATE_ONLY entry")

    def test_full_project_omits_only_template_files(self):
        out = self.work / "omissions"
        self.setup_project(*OPTIONS, "--output", out)
        self.check_omissions(out)
        for path in ("androidApp/src/main/res/values/backup_rules.xml", "webApp/src/webMain/resources/favicon.svg",
                     "docs/new.md", ".github/workflows/new.yml"):
            with self.subTest(path=path):
                extra = self.template / path
                extra.write_text("new input")
                try:
                    with self.assertRaisesRegex(AssertionError, "Ship these inputs"):
                        self.check_omissions(out)
                finally:
                    extra.unlink()

    def test_translation_keys_match_within_each_catalog(self):
        for folder, filename in CATALOGS:
            catalogs = {p.parent.name: p for p in (self.template / folder).glob("values*/" + filename)}
            self.assertEqual(set(catalogs), {"values" if c == "en" else "values-" + c for c in LANGUAGES})
            keys = {item.attrib["name"] for item in ET.parse(catalogs["values"]).findall("string")}
            self.assertTrue(keys)
            for path in catalogs.values():
                self.assertCountEqual([item.attrib["name"] for item in ET.parse(path).findall("string")],
                                      keys, str(path))

    def test_interactive_defaults_and_identifiers(self):
        for path in (".codex/config.toml", ".agents/skills/screenshot-workflow/local.md", "docs/private.md",
                     ".claude/settings.local.json", ".claude/skills/screenshot-workflow/local.md"):
            extra = self.template / path
            extra.write_text("local only")
            self.addCleanup(extra.unlink)
        before = {p: p.read_bytes() for p in self.template.rglob("*") if p.is_file()}
        self.setup_project(answers=f"{APP}\nDala-App\nkz.example.dala\n\n\n")
        self.assertEqual(before, {p: p.read_bytes() for p in self.template.rglob("*") if p.is_file()})
        out = self.work / "Dala-App"
        self.check_instructions(out, PLATFORMS)
        for path in (".git", "local.properties", "release-key.jks", ".env", "setup.sh", "tools", ".github/scripts"):
            self.assertFalse((out / path).exists())
        self.assertTrue((out / "gradlew").stat().st_mode & 0o111)
        for source in before:
            if source.suffix in (".jar", ".png"):
                self.assertEqual((out / source.relative_to(self.template)).read_bytes(), before[source])
        for path in out.rglob("*"):
            self.assertNotRegex(str(path.relative_to(out)), r"(?i)start-?kmp|alad1nks")
            if path.is_file() and path.suffix not in (".jar", ".png"):
                self.assertNotRegex(path.read_text(), r"(?i)start-?kmp|alad1nks|ACCESS_TOKEN")
            if path.suffix == ".kt":
                self.assertIn("/kotlin/kz/example/dala/", path.as_posix())
                self.assertTrue(path.read_text().startswith("package kz.example.dala"))
        self.assertIn('rootProject.name = "Dala-App"', (out / "settings.gradle.kts").read_text())
        self.assertIn('applicationId = "kz.example.dala"', (out / "androidApp/build.gradle.kts").read_text())
        label = ET.parse(out / "androidApp/src/main/res/values/strings.xml").findtext("string")
        self.assertEqual(label, r'"Дала & \"Tea\" $5"')
        self.assertIn(r'Дала & \"Tea\" \$5', next((out / "desktopApp").rglob("main.kt")).read_text())
        self.assertIn("kz.example.dala.MainKt", (out / "desktopApp/build.gradle.kts").read_text())
        self.assertIn("Дала &amp; &quot;Tea&quot; $5", (out / "webApp/src/webMain/resources/index.html").read_text())
        self.assertIn("PRODUCT_BUNDLE_IDENTIFIER=kz.example.dala\n", (out / "iosApp/Configuration/Config.xcconfig").read_text())
        self.assertIn("Dala-App.app", (out / "iosApp/iosApp.xcodeproj/project.pbxproj").read_text())
        info = plistlib.loads((out / "iosApp/iosApp/Info.plist").read_bytes())
        self.assertEqual(info["CFBundleDisplayName"], APP)
        self.assertEqual(info["CFBundleLocalizations"], list(LANGUAGES))
        self.assertEqual(info["CFBundleURLTypes"], [{"CFBundleURLSchemes": ["kz.example.dala"]}])
        self.assertIn('android:scheme="kz.example.dala"', (out / "androidApp/src/main/AndroidManifest.xml").read_text())
        self.assertIn('"kz.example.dala://"', next(out.rglob("Navigator.kt")).read_text())
        self.assertIn("Dala-App.preferences_pb", next(out.rglob("StorageDataStoreFileName.kt")).read_text())
        self.assertIn("kz.example.dala.language", next(out.rglob("StorageImpl.kt")).read_text())
        package = "kz.example.dala.resources"
        self.assertIn(f'import {package}.Res', next(out.rglob("SettingsScreen.kt")).read_text())
        self.assertIn(f'packageOfResClass = "{package}"', (out / "resources/build.gradle.kts").read_text())

    def test_platform_subsets(self):
        for size in range(1, 5):
            for platforms in itertools.combinations(PLATFORMS, size):
                with self.subTest(platforms=platforms):
                    out = self.work / "-".join(platforms)
                    self.setup_project(*OPTIONS, "--platforms", ",".join(platforms), "--output", out)
                    self.check_instructions(out, platforms)
                    self.check_claude(out, platforms)
                    root_script = (out / "build.gradle.kts").read_text()
                    for token in ('tasks.register("checkLogCalls")', "dependsOn(checkLogCalls)",
                                  '"**/.claude/worktrees/**"'):
                        self.assertIn(token, root_script)
                    settings = (out / "settings.gradle.kts").read_text()
                    scripts = "\n".join(p.read_text() for p in out.rglob("build.gradle.kts"))
                    ci = (out / ".github/workflows/pr-checks.yml").read_text()
                    # Every feature that the app includes has its script there, and some script depends on it.
                    features = re.findall(r'^include\(":(feature:.+)"\)$', settings, re.M)
                    self.assertIn("feature:settings", features)
                    self.assertCountEqual(features, [":".join(p.parent.relative_to(out).parts)
                                                     for p in (out / "feature").rglob("build.gradle.kts")])
                    accessors = {re.sub(r"[-_](\w)", lambda m: m[1].upper(), name).replace(":", ".") for name in features}
                    self.assertEqual(accessors, set(re.findall(r"\bprojects\.(feature\.[\w.]+)", scripts)))
                    self.assertIn('include(":core:logger")', settings)
                    self.assertIn("projects.core.logger", (out / "shared/build.gradle.kts").read_text())
                    logger = out / "core/logger/src"
                    self.assertTrue(any((logger / "commonMain").rglob("Logger.kt")))
                    self.assertTrue(any((logger / "commonTest").rglob("LoggerTest.kt")))
                    common_tests = out / "shared/src/commonTest"
                    self.assertIn('SCHEME = "kz.example.dala://"', next(common_tests.rglob("NavigatorTest.kt")).read_text())
                    self.assertIn("pull_request:", ci)
                    self.assertEqual(ci.count("  lint:"), 1)
                    self.assertIn("run: ./gradlew detekt\n", ci)
                    self.assertNotIn("--auto-correct", ci)
                    for path in (".editorconfig", "config/detekt/detekt.yml"):
                        self.assertEqual((out / path).read_bytes(), (self.template / path).read_bytes())
                    for path in ("README.md", "AGENTS.md"):
                        self.assertIn("./gradlew detekt --auto-correct --rerun", (out / path).read_text())
                    self.assertNotIn("project-init:", ci)
                    self.assertNotIn("generated-projects", ci)
                    for platform, target in PLATFORMS.items():
                        enabled = platform in platforms
                        self.assertEqual((out / (platform + "App")).exists(), enabled)
                        self.assertEqual((out / "shared/src" / (target + "Main")).exists(), enabled)
                        self.assertEqual((logger / (target + "Main")).exists(), enabled)
                        self.assertEqual(f"{target}Main.dependencies" in scripts, enabled)
                        self.assertEqual(f"  build-{target}:" in ci, enabled)
                        if platform != "ios":
                            self.assertEqual(f'include(":{platform}App")' in settings, enabled)
                    for storage, enabled in (("datastore", platforms != ("web",)), ("js", "web" in platforms)):
                        self.assertEqual((out / "core/storage" / storage).exists(), enabled)
                        self.assertEqual(f":core:storage:{storage}" in settings, enabled)
                        self.assertEqual(f"projects.core.storage.{storage}" in scripts, enabled)
                    for token, platform in (("iosArm64()", "ios"), ("jvm()", "desktop"), ("js {", "web"),
                                            ("plugins.android", "android"), ("roborazzi", "desktop")):
                        self.assertEqual(token in scripts, platform in platforms)
                    self.assertIn("cancel-in-progress: true", ci)
                    self.assertIn("contents: read", ci)
                    self.assertNotIn("secrets.", ci)
                    self.assertNotIn("cache:", ci)
                    for token, platform in ((":desktopApp:jar", "desktop"), ("unit-tests:", "desktop"),
                                            ("CODE_SIGNING_ALLOWED=NO", "ios"), ("xcodebuild", "ios"),
                                            ("debug-apk-pr-", "android"), (":androidApp:assembleDebug", "android"),
                                            ("./gradlew testAndroidHostTest ", "android"),
                                            (":webApp:jsBrowserDistribution", "web"), ("web-pr-", "web")):
                        self.assertEqual(token in ci, platform in platforms)
                    self.assertEqual(bool(list(out.rglob("AppPreferencesTest.kt"))), "web" in platforms)
                    jobs = check_jobs(ci)
                    ready = jobs.pop("pr-ready")
                    self.assertCountEqual(dependencies(ready), jobs)
                    self.assertIn("    if: always()\n", ready)
                    readme = (out / "README.md").read_text()
                    unit_command = "./gradlew jvmTest -x :shared:jvmTest"
                    ios_command = "./gradlew iosSimulatorArm64Test"
                    self.assertEqual(unit_command in readme, "desktop" in platforms)
                    self.assertEqual(ios_command in readme, "ios" in platforms)
                    self.assertEqual("`./gradlew testAndroidHostTest`" in readme, "android" in platforms)
                    self.assertEqual(ios_command in ci, "ios" in platforms)
                    if "ios" in platforms:
                        self.assertIn(ios_command, jobs["build-ios"])
                    if "desktop" in platforms:
                        self.assertEqual(re.findall(r"run: (.+)", jobs["unit-tests"]), [unit_command])
                        self.assertIn(":shared:verifyRoborazziJvm", jobs["screenshots"])
                    self.assertEqual("test-js" in jobs, "web" in platforms)
                    if "web" in platforms:
                        self.assertIn(":core:storage:js:jsBrowserTest", jobs["test-js"])
                        self.assertNotIn("jsBrowserTest", jobs["build-js"])
                        self.assertIn(":webApp:jsBrowserDistribution", jobs["build-js"])
                        self.assertNotIn("jsBrowserDistribution", jobs["test-js"])
                    for test in ("AppResourceTest.kt", "SettingsViewModelTest.kt", "DesktopSettingsTest.kt"):
                        self.assertEqual(bool(list(out.rglob(test))), "desktop" in platforms)
                    self.assertTrue((out / ".github/dependabot.yml").is_file())
                    self.assertTrue((out / ".github/ci/affected_checks.py").is_file())
                    self.assertIn('affected_checks.py" ' + " ".join(platforms) + "\n", jobs["changes"])
                    for job, body in jobs.items():
                        if job.startswith("build-") or job in {"test-js", "unit-tests", "screenshots", "lint"}:
                            self.assertIn("needs: changes", body)
                            self.assertIn(f"fromJSON(needs.changes.outputs.skip || '[]'), '{job}'", body)
                    self.assertEqual("comparison.html" in (out / "README.md").read_text(),
                                     {"desktop", "web"}.issubset(platforms))
                    expected = {"pr-checks.yml", "copilot-setup-steps.yml"}
                    if "web" in platforms:
                        expected.add("pr-results.yml")
                    for script in ("pr_results.py", "preview.py", "screenshot_report.py"):
                        self.assertEqual((out / ".github/ci" / script).is_file(), "web" in platforms)
                    if "desktop" in platforms:
                        expected.add("generate-screenshots.yml")
                    self.assertEqual({p.name for p in (out / ".github/workflows").iterdir()}, expected)
                    agents = (out / "AGENTS.md").read_text()
                    self.assertIn("# Logging", agents)
                    self.assertIn("`:core:logger`", agents)
                    self.assertIn("Koin", agents)
                    for rule in ("platform log sinks", "release logging disabled", "Only the lead manages",
                                 "explorer.toml", "verifier.toml", "reviewer.toml"):
                        self.assertIn(rule, agents)
                    for platform, task in (("android", ":androidApp:assembleDebug"),
                                           ("android", "`./gradlew testAndroidHostTest`"),
                                           ("ios", "`./gradlew iosSimulatorArm64Test`"),
                                           ("desktop", ":desktopApp:jar"),
                                           ("web", ":webApp:jsBrowserDistribution"),
                                           ("web", ":core:storage:js:jsBrowserTest")):
                        self.assertEqual(task in agents, platform in platforms, task)
                    if "desktop" in platforms:
                        self.assertIn("screenshot-workflow", agents)
                        self.assertIn("Never set `GITHUB_ACTIONS` locally", agents)
                        self.assertIn("run Roborazzi locally", agents)
                        self.assertIn("edit PNGs by hand", agents)
                        self.assertIn("./gradlew :shared:jvmTest detekt", agents)
                        self.assertIn("./gradlew jvmTest detekt", agents)
                    else:
                        self.assertNotRegex(agents, r"(?i)screenshot|roborazzi|jvmTest")
                    self.assertEqual("verifyRoborazziJvm" in ci, "desktop" in platforms)
                    self.assertEqual((out / "shared/src/jvmTest").exists(), "desktop" in platforms)

    def test_languages_and_fallback(self):
        # Each language alone is the default of one project.
        for codes in (*(code.upper() for code in LANGUAGES), "kk,RU", "en,kk", "ru,en", "kk,en,ru"):
            out = self.work / codes
            self.setup_project(*OPTIONS, "--languages", codes, "--platforms", "Android, iOS, Web", "--output", out)
            language = next(out.rglob("Language.kt")).read_text()
            self.assertIn("SYSTEM(null)", language)
            selected = [code for code in LANGUAGES if code in codes.lower().split(",")]
            self.check_instructions(out, ("android", "ios", "web"), selected)
            self.assertEqual(set(re.findall(r'\("(\w+)"\)', language)), set(selected))
            expected = {"values"} | {"values-" + code for code in selected[1:]}
            for folder, filename in CATALOGS:
                self.assertEqual({p.name for p in (out / folder).iterdir()}, expected)
                for code in selected:
                    source = "values" if code == "en" else "values-" + code
                    target = "values" if code == selected[0] else "values-" + code
                    self.assertEqual((out / folder / target / filename).read_text(),
                                     (self.template / folder / source / filename).read_text())
            picker = next(out.rglob("SettingsScreen.kt")).read_text()
            labels = (out / RESOURCES / "values/languages.xml").read_text()
            mapping = (out / "resources/build.gradle.kts").read_text()
            folders = ["values", *("values-" + code for code in selected[1:])]
            self.assertEqual(re.findall(r'^ +"(\w+)" to "([\w-]+)",$', mapping, re.M), list(zip(selected, folders)))
            self.assertIn(f'"{selected[0]}_$key"', next(out.rglob("AppResource.kt")).read_text())
            for code in LANGUAGES:
                self.assertEqual(f"Res.string.language_{code}" in picker, code in selected)
                self.assertEqual(f'language_{code}' in labels, code in selected)
                self.assertEqual(f'"{code}" to "values' in mapping, code in selected)
            self.assertIn(f'lang="{selected[0]}"', (out / "webApp/src/webMain/resources/index.html").read_text())
            info = plistlib.loads((out / "iosApp/iosApp/Info.plist").read_bytes())
            self.assertEqual(info["CFBundleLocalizations"], selected)

    def test_debug_catalog_with_one_language(self):
        out = self.work / "android-ru"
        self.setup_project(*OPTIONS, "--platforms", "android", "--languages", "ru", "--output", out)
        debug = out / "androidApp/src/debug"
        self.assertTrue((debug / "kotlin/kz/example/dala/ComponentCatalogActivity.kt").is_file())
        self.assertIn(".ComponentCatalogActivity", (debug / "AndroidManifest.xml").read_text())
        self.assertEqual(list((debug / "res").iterdir()), [debug / "res/values"])
        self.assertEqual(ET.parse(debug / "res/values/catalog.xml").findtext("string"), "Каталог компонентов")

    def test_android_manifest_and_docs_cover_every_route(self):
        # Without its host the app builds, but Android does not open it for the link. No other test notices.
        navigator = (self.template / f"shared/src/commonMain/kotlin/{SOURCES}/navigation/Navigator.kt").read_text()
        # Every literal in parsePath is a path, or the fixed part such as "notes/" of a path with an argument.
        paths = re.findall(r'"([^"]+)"', re.search(r"\bfun parsePath\(.+?(?=\n\S)", navigator, re.S)[0])
        manifest = (self.template / "androidApp/src/main/AndroidManifest.xml").read_text()
        self.assertIn("home", paths)
        self.assertEqual(set(re.findall(r'android:scheme="com\.alad1nks\.startkmp" android:host="([^"]+)"', manifest)),
                         {path.split("/")[0] for path in paths})
        architecture = (self.template / "docs/architecture.md").read_text()
        for path in paths:
            self.assertIn(f"`{path}" if path.endswith("/") else f"`{path}`", architecture)

    def test_desktop_subset_uses_its_own_screenshot_references(self):
        out = self.work / "desktop-kk"
        self.setup_project(*OPTIONS, "--platforms", "desktop", "--languages", "kk", "--output", out)
        self.check_instructions(out, ("desktop",), ("kk",))
        suite = next(out.rglob("AppScreenshotTest.kt")).read_text()
        self.assertIn('systemLanguage = "kk"', suite)
        self.assertIn('fun homeCompact()', suite)
        self.assertIn('import androidx.compose.ui.test.assertIsSelected', suite)
        # Cases for every language find nodes by tag. Only the fixed version and platform read the same in each of them.
        self.assertLessEqual(set(re.findall(r'(?:Text|TextEquals|TextContains|ContentDescription)\("([^"]*)"', suite)),
                             {"1.0.0", "Desktop · Java 21"})
        self.assertIn('System.getenv("GITHUB_ACTIONS")', suite)
        self.assertNotIn("Русский", suite)
        settings = next(out.rglob("SettingsViewModelTest.kt")).read_text()
        self.assertIn('"kz.example.dala.dark_theme"', settings)
        self.assertNotRegex(settings, r"Language\.(RUSSIAN|ENGLISH)")
        self.assertIn('DARK_THEME = "kz.example.dala.dark_theme"', settings)
        resources = next(out.rglob("AppResourceTest.kt")).read_text()
        self.assertNotRegex(resources, r'localized\("(en|ru)"')
        self.assertIn('localized("kk")', resources)
        self.assertFalse(list((out / "shared/src/jvmTest").rglob("*.png")))
        self.assertIn("Generate screenshots", (out / "README.md").read_text())
        self.assertIn("default branch", (out / ".agents/skills/screenshot-workflow/SKILL.md").read_text())

    def test_language_subset_keeps_imports_that_remaining_screenshots_use(self):
        source = self.template / f"shared/src/jvmTest/kotlin/{SOURCES}/ui/AppScreenshotTest.kt"
        original = source.read_text()
        self.addCleanup(source.write_text, original)
        source.write_text(original.replace('onNodeWithTag("bar").assertExists()', 'onNodeWithTag("bar").performClick()'))
        out = self.work / "imports"
        self.setup_project(*OPTIONS, "--platforms", "desktop", "--languages", "ru", "--output", out)
        suite = next(out.rglob("AppScreenshotTest.kt")).read_text()
        self.assertIn("import androidx.compose.ui.test.performClick\n", suite)
        self.assertNotIn("assertTextEquals", suite)
        for name in ("getValue", "setValue", "ExperimentalTestApi", "assumeTrue"):
            self.assertRegex(suite, rf"import .+\.{name}\n")

    def test_preview_validation_and_output_protection(self):
        out = self.work / "preview"
        args = [*OPTIONS, "--output", out]
        self.assertIn("Dry run", self.setup_project(*args, "--dry-run"))
        self.assertFalse(out.exists())
        self.setup_project("--non-interactive", "--output", out, success=False)
        for key, value in (("app-name", " "), ("app-name", "a\nb"), ("project-name", "../bad"),
                           ("package", "org." + "a" * 100), ("package", "no"), ("package", "org.class"), ("package", "org.1bad"),
                           ("package", "a..b"), ("package", "a.alad1nks"), ("platforms", "watch"),
                           ("platforms", ""), ("languages", "kk,KK"), ("languages", "fr")):
            with self.subTest(key=key, value=value):
                self.setup_project(*args, "--" + key, value, success=False)
        self.assertFalse(out.exists())
        self.setup_project(*OPTIONS, "--output", self.template / "nested", success=False)
        out.mkdir()
        (out / "README.md").write_text("mine")
        self.setup_project(*args, success=False)
        self.assertEqual((out / "README.md").read_text(), "mine")
        link = self.work / "link"
        link.symlink_to(self.work / "missing")
        self.setup_project(*OPTIONS, "--output", link, success=False)
        self.assertTrue(link.is_symlink())
        self.assertFalse(link.exists())

    def test_package_segments_avoid_folders_that_git_and_detekt_skip(self):
        names = re.findall(r"^(?:\*\*/)?(\w+)/?$", (self.template / ".gitignore").read_text(), re.M)
        names += re.findall(r'^ +"\*\*/(\w+)/\*\*",$', (self.template / "build.gradle.kts").read_text(), re.M)
        names = {name for name in names if re.fullmatch("[a-z][a-z0-9]*", name)}
        self.assertLessEqual({"build", "generated"}, names)
        for name in sorted(names):
            with self.subTest(segment=name):
                message = self.setup_project(*OPTIONS, "--package", f"com.{name}.notes", "--dry-run", success=False)
                self.assertRegex(message, rf"Avoid the package segments .*\b{name}\b")
        self.setup_project(*OPTIONS, "--package", "com.example.builder", "--dry-run", "--output", self.work / "builder")

    def test_unsafe_template_input_fails_before_writing(self):
        target = self.work / "unsafe"
        extra = self.template / "shared/src/commonMain/kotlin/com/alad1nks/startkmp/Secret.kt"
        extra.symlink_to(self.template / ".env")
        self.addCleanup(extra.unlink)
        self.setup_project(*OPTIONS, "--output", target, success=False)
        self.assertFalse(target.exists())
