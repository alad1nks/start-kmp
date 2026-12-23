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

ROOT = Path(__file__).resolve().parents[1]
APP = 'Дала & "Tea" $5'
OPTIONS = ["--non-interactive", "--app-name", APP, "--project-name", "Dala-App", "--package", "kz.example.dala"]
PLATFORMS = {"android": "android", "ios": "ios", "desktop": "jvm", "web": "js"}
RESOURCES = Path("resources/src/commonMain/composeResources")


def check_jobs(workflow):
    body = workflow.split("jobs:\n", 1)[1]
    return dict(re.findall(r"^  ([\w-]+):\n((?:    .*\n|\n)*)", body, flags=re.M))


def dependencies(job):
    return re.search(r"^    needs: \[(.+)\]$", job, re.M)[1].split(", ")


class PrReadyTest(unittest.TestCase):
    def test_only_selected_skips_are_allowed(self):
        jobs = check_jobs((ROOT / ".github/workflows/pr-checks.yml").read_text())
        ready = jobs.pop("pr-ready")
        self.assertIn("project-init", jobs)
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
        self.assertTrue(passes({**success, **docs, "changes": selection(json.dumps(sorted(docs)))}))
        allowed = {**success, "changes": selection('["build-ios"]'), "build-ios": {"result": "skipped"}}
        self.assertTrue(passes(allowed))
        for result in ("failure", "cancelled"):
            self.assertFalse(passes({**allowed, "build-ios": {"result": result}}))
        for job in ("changes", "project-init", "lint"):
            self.assertFalse(passes({**allowed, job: {"result": "skipped"}}))
        for invalid in ("", "null", "{}", '"build-ios"', '["changes"]', '["project-init"]', '["unknown"]'):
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
        for path in (".git", "local.properties", "release-key.jks", ".env"):
            (cls.template / path).write_bytes(b"private\x00startkmp")

    def setup_project(self, *args, answers="", success=True):
        result = subprocess.run(["./setup.sh", *args], input=answers, text=True,
                                capture_output=True, cwd=self.template)
        self.assertEqual(result.returncode, 0 if success else 2, result.stdout + result.stderr)
        return result.stdout

    def test_interactive_defaults_and_identifiers(self):
        before = {p: p.read_bytes() for p in self.template.rglob("*") if p.is_file()}
        self.setup_project(answers=f"{APP}\nDala-App\nkz.example.dala\n\n\n")
        self.assertEqual(before, {p: p.read_bytes() for p in self.template.rglob("*") if p.is_file()})
        out = self.work / "Dala-App"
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
        self.assertEqual(info["CFBundleLocalizations"], ["en", "ru", "kk"])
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
                    settings = (out / "settings.gradle.kts").read_text()
                    scripts = "\n".join(p.read_text() for p in out.rglob("build.gradle.kts"))
                    ci = (out / ".github/workflows/pr-checks.yml").read_text()
                    self.assertIn('include(":feature:settings")', settings)
                    self.assertIn("projects.feature.settings", scripts)
                    self.assertIn('include(":core:logger")', settings)
                    self.assertIn("projects.core.logger", (out / "shared/build.gradle.kts").read_text())
                    logger = out / "core/logger/src"
                    self.assertTrue(any((logger / "commonMain").rglob("Logger.kt")))
                    self.assertTrue(any((logger / "commonTest").rglob("LoggerTest.kt")))
                    common_tests = out / "shared/src/commonTest"
                    self.assertIn('"kz.example.dala://home"', next(common_tests.rglob("NavigatorTest.kt")).read_text())
                    self.assertTrue((out / "feature/settings/build.gradle.kts").is_file())
                    self.assertIn("pull_request:", ci)
                    self.assertEqual(ci.count("  lint:"), 1)
                    self.assertIn("run: ./gradlew detekt\n", ci)
                    self.assertNotIn("--auto-correct", ci)
                    for path in (".editorconfig", "config/detekt/detekt.yml"):
                        self.assertEqual((out / path).read_bytes(), (self.template / path).read_bytes())
                    for path in ("README.md", "AGENTS.md"):
                        self.assertIn("./gradlew detekt --auto-correct --rerun", (out / path).read_text())
                    self.assertNotIn("project-init:", ci)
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
                                            (":webApp:jsBrowserDistribution", "web"), ("web-pr-", "web")):
                        self.assertEqual(token in ci, platform in platforms)
                    self.assertEqual(bool(list(out.rglob("AppPreferencesTest.kt"))), "web" in platforms)
                    jobs = check_jobs(ci)
                    ready = jobs.pop("pr-ready")
                    self.assertCountEqual(dependencies(ready), jobs)
                    self.assertIn("    if: always()\n", ready)
                    readme = (out / "README.md").read_text()
                    unit_command = "./gradlew jvmTest -x :shared:jvmTest"
                    ios_command = "./gradlew :shared:iosSimulatorArm64Test"
                    self.assertEqual(unit_command in readme, "desktop" in platforms)
                    self.assertEqual(ios_command in readme, "ios" in platforms)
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
                    expected = {"pr-checks.yml"}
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
                    if "desktop" in platforms:
                        self.assertEqual(agents, (self.template / "AGENTS.md").read_text())
                    else:
                        self.assertNotRegex(agents, r"(?i)screenshot|roborazzi|jvmTest")
                    self.assertEqual("verifyRoborazziJvm" in ci, "desktop" in platforms)
                    self.assertEqual((out / "shared/src/jvmTest").exists(), "desktop" in platforms)

    def test_languages_and_fallback(self):
        for codes in ("KK", "kk,RU", "en,kk", "ru", "EN", "ru,en", "kk,en,ru"):
            out = self.work / codes
            self.setup_project(*OPTIONS, "--languages", codes, "--platforms", "iOS, Web", "--output", out)
            language = next(out.rglob("Language.kt")).read_text()
            self.assertIn("SYSTEM(null)", language)
            selected = [code for code in ("en", "ru", "kk") if code in codes.lower().split(",")]
            self.assertEqual(set(re.findall(r'\("(\w+)"\)', language)), set(selected))
            expected = {"values"} | {"values-" + code for code in selected[1:]}
            self.assertEqual({p.name for p in (out / RESOURCES).iterdir()}, expected)
            picker = next(out.rglob("SettingsScreen.kt")).read_text()
            labels = (out / RESOURCES / "values/languages.xml").read_text()
            mapping = (out / "resources/build.gradle.kts").read_text()
            self.assertIn(f'"{selected[0]}" to "values"', mapping)
            for code in ("en", "ru", "kk"):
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

    def test_desktop_subset_uses_its_own_screenshot_references(self):
        out = self.work / "desktop-kk"
        self.setup_project(*OPTIONS, "--platforms", "desktop", "--languages", "kk", "--output", out)
        suite = next(out.rglob("AppScreenshotTest.kt")).read_text()
        self.assertIn('systemLanguage = "kk"', suite)
        self.assertIn('fun homeCompact()', suite)
        self.assertIn('import androidx.compose.ui.test.assertIsSelected', suite)
        self.assertIn('System.getenv("GITHUB_ACTIONS")', suite)
        self.assertNotIn("Русский", suite)
        settings = next(out.rglob("SettingsViewModelTest.kt")).read_text()
        self.assertIn('"kz.example.dala.dark_theme"', settings)
        self.assertNotRegex(settings, r"Language\.(RUSSIAN|ENGLISH)")
        resources = next(out.rglob("AppResourceTest.kt")).read_text()
        self.assertNotRegex(resources, r'localized\("(en|ru)"')
        self.assertIn('localized("kk")', resources)
        self.assertFalse(list((out / "shared/src/jvmTest").rglob("*.png")))
        self.assertIn("Generate screenshots", (out / "README.md").read_text())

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

    def test_unsafe_template_input_fails_before_writing(self):
        target = self.work / "unsafe"
        extra = self.template / "shared/src/commonMain/kotlin/com/alad1nks/startkmp/Secret.kt"
        extra.symlink_to(self.template / ".env")
        self.addCleanup(extra.unlink)
        self.setup_project(*OPTIONS, "--output", target, success=False)
        self.assertFalse(target.exists())
