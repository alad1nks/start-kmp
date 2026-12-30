"""Generate a standalone project from this template. Requires Python 3.9+."""

import argparse
import html
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "com.alad1nks.startkmp"
OLD_NAMES = re.compile(r"start-?kmp|alad1nks", re.I)
TARGETS = {"android": "android", "ios": "ios", "desktop": "jvm", "web": "js"}
LANGUAGES = ("en", "ru", "kk")
RESOURCES = "resources/src/commonMain/composeResources"
APP_SKILLS = ("add-feature", "add-setting", "add-language", "code-review", "dependency-update")
APP_AGENTS = ("explorer", "reviewer", "verifier")
PREFERENCE_KEYS = ("dark_theme", "language")
KEYWORDS = set("""
abstract as assert boolean break byte case catch char class const continue default do double
else enum extends false final finally float for fun goto if implements import in instanceof
int interface is long native new null object package private protected public return short
static strictfp super switch synchronized this throw throws transient true try typealias
typeof val var void volatile when while
""".split())


@dataclass(frozen=True)
class Project:
    app: str
    name: str
    package: str
    platforms: tuple[str, ...]
    languages: tuple[str, ...]

    @property
    def modules(self):
        modules = ["shared", "feature/settings", "resources", "core/data", "core/designsystem", "core/domain",
                   "core/logger", "core/model", "core/storage/common"]
        if "web" in self.platforms:
            modules.append("core/storage/js")
        if any(p != "web" for p in self.platforms):
            modules.append("core/storage/datastore")
        return modules + [p + "App" for p in self.platforms if p != "ios"]


def select(value, choices, label):
    if value.strip().lower() == "all":
        return tuple(choices)
    items = [item.strip().lower() for item in value.split(",")]
    if len(set(items)) != len(items) or set(items).difference(choices):
        raise ValueError(f"Choose {label} once each from {', '.join(choices)} or use all")
    return tuple(item for item in choices if item in items)


def configure(args):
    def ask(value, label, default=None):
        if value is not None:
            return value
        if args.non_interactive:
            if default is None:
                raise ValueError(f"Missing {label}")
            return default
        answer = input(label + (f" [{default}]" if default else "") + ": ").strip()
        return answer or default or ""

    app = ask(args.app_name, "Display name (--app-name)")
    if not app.strip() or not app.isprintable() or "$(" in app or "${" in app:
        raise ValueError("Use a nonempty printable display name without Xcode substitutions")
    name = ask(args.project_name, "Project name (--project-name)")
    if len(name) > 80 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*", name):
        raise ValueError("Project name must start with a letter and use ASCII letters, digits or internal hyphens (max 80)")
    package = ask(args.package, "Base package (--package), e.g. com.example.myapp")
    parts = package.split(".")
    if len(package) > 100 or len(parts) < 2 or any(
            not re.fullmatch("[a-z][a-z0-9]*", p) or p in KEYWORDS for p in parts
    ):
        raise ValueError("Use at least two lowercase package segments, starting with letters, without keywords (max 100 characters)")
    if parts[0] in ("java", "kotlin", "android"):
        raise ValueError("Reserved package prefix")
    if any(OLD_NAMES.search(value) for value in (app, name, package)):
        raise ValueError("Choose new identifiers without template names")
    platforms = select(ask(args.platforms, "Platforms (android,ios,desktop,web)", "all"), TARGETS, "platforms")
    languages = select(ask(args.languages, "Languages (en,ru,kk)", "all"), LANGUAGES, "languages")
    return Project(app.strip(), name, package, platforms, languages)


def source_patterns(project):
    """Only take explicit project inputs, never a recursive copy of the checkout."""
    yield from ("docs/architecture.md", "docs/settings.md")
    for skill in APP_SKILLS:
        yield f".agents/skills/{skill}/SKILL.md"
    for agent in APP_AGENTS:
        yield f".codex/agents/{agent}.toml"
    yield from ("AGENTS.md", ".editorconfig", ".gitignore", "gradlew", "gradlew.bat", "gradle.properties",
                "gradle/gradle-daemon-jvm.properties", "gradle/libs.versions.toml",
                "gradle/wrapper/gradle-wrapper.jar", "gradle/wrapper/gradle-wrapper.properties",
                "settings.gradle.kts", "build.gradle.kts", "config/detekt/detekt.yml", ".github/workflows/pr-checks.yml",
                ".github/ci/affected_checks.py", ".github/dependabot.yml", f"{RESOURCES}/values/languages.xml")
    sources = {"androidApp": ["main", "debug"], "desktopApp": ["main"], "webApp": ["webMain"],
               "core/storage/js": ["jsMain", "jsTest"]}
    targets = [TARGETS[p] + "Main" for p in project.platforms]
    sources["shared"] = ["commonMain", "commonTest", *targets]
    sources["core/logger"] = ["commonMain", "commonTest", *targets]
    sources["core/storage/datastore"] = ["commonMain", *(t for t in targets if t != "jsMain")]
    if "desktop" in project.platforms:
        sources["shared"].append("jvmTest")
        sources["core/storage/datastore"].append("jvmTest")
        for module in ("feature/settings", "resources"):
            sources[module] = ["commonMain", "jvmTest"]
        yield ".github/workflows/generate-screenshots.yml"
        yield ".agents/skills/screenshot-workflow/SKILL.md"
        if project.languages == LANGUAGES:
            yield "shared/src/jvmTest/screenshots/*.png"
    for module in project.modules:
        yield f"{module}/build.gradle.kts"
        for source in sources.get(module, ["commonMain"]):
            yield f"{module}/src/{source}/kotlin/{PACKAGE.replace('.', '/')}/**/*.kt"
    for language in project.languages:
        suffix = "" if language == "en" else "-" + language
        yield f"{RESOURCES}/values{suffix}/strings.xml"
        if "android" in project.platforms:
            yield f"androidApp/src/debug/res/values{suffix}/catalog.xml"
    if "android" in project.platforms:
        yield from ("androidApp/src/debug/AndroidManifest.xml",
                    "androidApp/proguard-rules.pro", "androidApp/src/main/AndroidManifest.xml",
                    "androidApp/src/main/res/values/strings.xml", "androidApp/src/main/res/drawable*/*.xml",
                    "androidApp/src/main/res/mipmap*/*.xml", "androidApp/src/main/res/mipmap*/*.png")
    if "ios" in project.platforms:
        yield from ("iosApp/Configuration/Config.xcconfig", "iosApp/iosApp.xcodeproj/project.pbxproj",
                    "iosApp/iosApp.xcodeproj/project.xcworkspace/contents.xcworkspacedata",
                    "iosApp/iosApp/*.swift", "iosApp/iosApp/Info.plist", "iosApp/iosApp/**/Contents.json",
                    "iosApp/iosApp/Assets.xcassets/AppIcon.appiconset/*.png")
    if "web" in project.platforms:
        yield from ("webApp/src/webMain/resources/index.html", "webApp/src/webMain/resources/styles.css",
                    ".github/workflows/pr-results.yml", ".github/ci/pr_results.py", ".github/ci/preview.py",
                    ".github/ci/screenshot_report.py")


def gradle(path, text, project):
    if path == "settings.gradle.kts":
        return re.sub(r'^include\(":(.+)"\)\n', lambda m: m[0] if m[1].replace(":", "/") in project.modules else "",
                      text, flags=re.M).rstrip() + "\n"

    def drop_block(header):
        # The template closes each DSL block at the indentation of its first line.
        nonlocal text
        text = re.sub(r"^( *)" + re.escape(header) + r"\n.*?^\1}\n", "", text, flags=re.M | re.S)

    if "android" not in project.platforms:
        text = re.sub(r"^.*(?:libs\.plugins\.android|import org\.jetbrains\.kotlin\.gradle\.dsl\.JvmTarget).*\n",
                      "", text, flags=re.M)
        drop_block("android {")
        if path == "shared/build.gradle.kts":
            drop_block("dependencies {")
    if "ios" not in project.platforms:
        if path == "shared/build.gradle.kts":
            drop_block("listOf(")
        text = text.replace("    iosArm64()\n    iosSimulatorArm64()\n", "")
    if "desktop" not in project.platforms:
        text = re.sub(r"^.*(?:libs\.plugins\.(?:kotlinJvm|roborazzi)|jvm\(\)).*\n", "", text, flags=re.M)
        drop_block("jvmTest.dependencies {")
        drop_block("roborazzi {")
    if "web" not in project.platforms:
        drop_block("js {")
    for platform, target in TARGETS.items():
        if platform not in project.platforms:
            drop_block(target + "Main.dependencies {")
    if path == "resources/build.gradle.kts":
        folders = [f'"{project.languages[0]}" to "values"']
        folders.extend(f'"{code}" to "values-{code}"' for code in project.languages[1:])
        mapping = ", ".join(folders)
        text = re.sub(r'for \(\(language, folder\) in mapOf\(.*?\)\)',
                      f"for ((language, folder) in mapOf({mapping}))", text)
    return re.sub(r"\n{3,}", "\n\n", text.strip()).replace("{\n\n", "{\n").replace("\n\n}", "\n}") + "\n"


def catalog(text, project):
    omit = []
    if "android" not in project.platforms:
        omit.extend(["agp ", "android-", "androidApplication ", "androidMultiplatformLibrary ",
                     "androidx-activity", "compose-uiTooling "])
    if "desktop" not in project.platforms:
        omit.extend(["roborazzi", "kotlinJvm ", "kotlinx-coroutines-swing ", "compose-uiTest "])
    if "core/storage/datastore" not in project.modules:
        omit.append("datastore")
    return "".join(line for line in text.splitlines(True) if not line.startswith(tuple(omit)))


def checks(text, project):
    jobs = {"build-" + TARGETS[p] for p in project.platforms} | {"changes", "lint"}
    if "desktop" in project.platforms:
        jobs.update(("screenshots", "unit-tests"))
    if "web" in project.platforms:
        jobs.add("test-js")
    header, body = text.split("jobs:\n", 1)
    blocks = re.split(r"(?=^  [\w-]+:\n)", body, flags=re.M)
    by_id = {block.partition(":")[0].strip(): block for block in blocks if block}
    selected = [name for name in by_id if name in jobs]
    if jobs.difference(selected) or "pr-ready" not in by_id:
        raise ValueError("Missing PR check in template")
    by_id["changes"] = by_id["changes"].replace(" ".join(TARGETS), " ".join(project.platforms))
    ready, count = re.subn(r"^    needs: \[.*\]$", f"    needs: [{', '.join(selected)}]",
                           by_id["pr-ready"], flags=re.M)
    if count != 1:
        raise ValueError("Expected one pr-ready dependency list")
    return header + "jobs:\n" + "".join(by_id[name] for name in selected) + ready


def kotlin(text):
    # Match the ktlint default order, with Java and Kotlin imports last.
    def imports(match):
        lines = match[0].splitlines()
        last = ("import java.", "import javax.", "import kotlin.")
        return "\n".join(sorted(lines, key=lambda line: (line.startswith(last), line))) + "\n"

    return re.sub(r"(?m)(?:^import .+\n)+", imports, text)


def instructions(path, text, project):
    """Select non-nested Markdown blocks for any enabled platform. Template blocks stay here."""
    lines = []
    include = None
    for line in text.splitlines():
        marker = line.strip()
        if marker.startswith("<!-- if "):
            condition = re.fullmatch(r"<!-- if ([a-z ]+) -->", marker)
            names = condition[1].split() if condition else []
            if include is not None or not names or not set(names) <= {*TARGETS, "template"}:
                raise ValueError(f"Invalid condition in {path}: {marker}")
            include = any(name in project.platforms for name in names)
        elif marker == "<!-- endif -->":
            if include is None:
                raise ValueError(f"Unexpected endif in {path}")
            include = None
        elif include is not False:
            lines.append(line)
    if include is not None:
        raise ValueError(f"Unclosed condition in {path}")
    result = re.sub(r"\n{3,}", "\n\n", "\n".join(lines).rstrip()) + "\n"
    return result.replace(PACKAGE.replace(".", "/"), project.package.replace(".", "/"))


def render(path, text, project):
    text = text.replace(PACKAGE, project.package)
    default = project.languages[0]
    if path.endswith(".gradle.kts"):
        text = gradle(path, text, project)
    elif path == "gradle/libs.versions.toml":
        text = catalog(text, project)
    elif path == "gradle.properties" and "android" not in project.platforms:
        text = text.split("#Android")[0].rstrip() + "\n"
    elif path.endswith(".md"):
        text = instructions(path, text, project)
    elif path.endswith("pr-checks.yml"):
        text = checks(text, project)
    elif path.endswith(".kt"):
        text = kotlin(text)
        if path.endswith("/Language.kt"):
            for code in set(LANGUAGES) - set(project.languages):
                text = re.sub(rf'^    [A-Z]+\("{code}"\),\n', "", text, flags=re.M)
        elif path.endswith("/SettingsScreen.kt"):
            for code in set(LANGUAGES) - set(project.languages):
                text = re.sub(rf"^.*\.language_{code},?\n", "", text, flags=re.M)
        elif path.endswith("/AppResource.kt"):
            text = text.replace('"en_$key"', f'"{default}_$key"')
        elif path.endswith("/AppScreenshotTest.kt") and project.languages != LANGUAGES:
            # The full interaction suite assumes all three language rows exist.
            text = re.sub(r"^import .*\.(assertTextEquals|performClick)\n", "", text, flags=re.M)
            text = re.sub(r"    @Test.*?(?=    @Test\n    fun homeCompact)", """    @Test
    fun systemLight() = checkScreen("system-light") {}

    @Test
    fun systemDark() = checkScreen("system-dark", systemDark = true) {}

""", text, flags=re.S)
            text = text.replace('systemLanguage = "en"', f'systemLanguage = "{default}"')
        elif path.endswith("/AppResourceTest.kt"):
            text = text.replace("FallsBackToEnglish", "FallsBackToDefault")
            text = text.replace('assertEquals("Settings", getString(title.localized("fr")))',
                                f'assertEquals(getString(title.localized("{default}")), getString(title.localized("fr")))')
            for code in set(LANGUAGES) - set(project.languages):
                text = re.sub(rf'^.*(?:language_{code}|localized\("{code}"\)).*\n', "", text, flags=re.M)
        elif path.endswith(("/StorageImpl.kt", "/SettingsViewModelTest.kt")):
            if path.endswith("/SettingsViewModelTest.kt"):
                names = {"en": "ENGLISH", "ru": "RUSSIAN", "kk": "KAZAKH"}
                for code in set(LANGUAGES) - set(project.languages):
                    text = text.replace("Language." + names[code], "Language." + names[default])
                    text = text.replace(f'"{code}"', f'"{default}"')
            for key in PREFERENCE_KEYS:
                text = text.replace(f'"{key}"', f'"{project.package}.{key}"')
        elif path.startswith("desktopApp/"):
            title = re.sub(r'(["\\$])', r'\\\1', project.app)
            text = text.replace("startkmp", title)
    elif path == f"{RESOURCES}/values/languages.xml":
        for code in set(LANGUAGES) - set(project.languages):
            text = re.sub(rf'^.*name="language_{code}".*\n', "", text, flags=re.M)
    elif path.startswith("androidApp/") and path.endswith("/strings.xml"):
        title = html.escape(re.sub(r'(["\\])', r'\\\1', project.app), quote=False)
        text = text.replace('>startkmp<', f' formatted="false">"{title}"<')
    elif path.endswith("index.html"):
        text = text.replace('lang="en"', f'lang="{default}"').replace("startkmp", html.escape(project.app))
    elif path.endswith("Config.xcconfig"):
        text = text.replace(".startkmp$(TEAM_ID)", "")
    elif path.endswith("project.pbxproj"):
        text = text.replace("developmentRegion = en;", f"developmentRegion = {default};")
        text = text.replace("\t\t\t\ten,\n", "".join(f"\t\t\t\t{code},\n" for code in project.languages))
    elif path.endswith("Info.plist"):
        locales = "".join(f"\t\t<string>{code}</string>\n" for code in project.languages)
        text = text.replace("<dict>", "<dict>\n\t<key>CFBundleDisplayName</key>\n"
                            f"\t<string>{html.escape(project.app, quote=False)}</string>\n"
                            f"\t<key>CFBundleLocalizations</key>\n\t<array>\n{locales}\t</array>", 1)
    return text.replace("startkmp", project.name)


def readme(project):
    instructions = {
        "android": "Android — run `./gradlew :androidApp:assembleDebug` with Android SDK 37.1.",
        "ios": "iOS — set TEAM_ID in iosApp/Configuration/Config.xcconfig and open iosApp/iosApp.xcodeproj. "
               "Run `./gradlew :shared:iosSimulatorArm64Test` on an Apple silicon Mac with an iOS Simulator.",
        "desktop": "Desktop — run `./gradlew :desktopApp:run`. Run `./gradlew jvmTest` locally. "
                   "PR checks run `./gradlew jvmTest -x :shared:jvmTest` because the screenshots job runs the shared suite. "
                   "Render screenshots only in GitHub Actions (see AGENTS.md).",
        "web": "Web — run `./gradlew :webApp:jsBrowserDevelopmentRun`. "
               "For public PR previews, create a dedicated Netlify site and restrict the GitHub environment "
               "`pr-previews` to the default branch. Set environment variable `NETLIFY_SITE_ID` and secret "
               "`NETLIFY_AUTH_TOKEN` there. After the workflows land on the default branch, PR results "
               "updates one comment with job results, durations, commit and downloads for same-repository PRs. "
               "It removes drafts on close. "
               "Without hosting credentials the web bundle is available in Actions.",
    }
    if "desktop" in project.platforms and "web" in project.platforms:
        instructions["desktop"] += (" The PR comment includes Roborazzi counts. For failed comparisons, "
                                    "sign in to GitHub and download Before / After / Diff. "
                                    "Open `comparison.html` offline within the 14-day retention period.")
    if "desktop" in project.platforms and project.languages != LANGUAGES:
        instructions["desktop"] += (" Run Generate screenshots on a feature branch before the first PR "
                                    "to record references for the selected languages.")
    return (f"# {project.name}\n\nBase package `{project.package}`. "
            f"Enabled languages are {', '.join(project.languages)}. The default values directory uses {project.languages[0]}.\n\n"
            "Start with [AGENTS.md](AGENTS.md) for checks, [Skills](.agents/skills) and "
            "[agent roles](.codex/agents). Codex loads project settings only in "
            "[trusted projects](https://developers.openai.com/codex/config-basic/). "
            "Review the role files before deciding whether to trust this project.\n\n"
            "See [architecture and navigation](docs/architecture.md) "
            "for entry points and [Settings](docs/settings.md) for a complete feature.\n\n"
            "Use JDK 21 and run `./gradlew detekt` from the project root. "
            "Use `./gradlew detekt --auto-correct --rerun` for supported fixes. "
            "Dependabot checks Gradle and Actions weekly.\n\n"
            "PR checks always run `changes`. Documentation alone can skip builds and tests. "
            "App changes run common checks and the affected platforms. Shared, Gradle, CI and "
            "unrecognized changes run all enabled checks. The final `pr-ready` check accepts "
            "only skips allowed by `.github/ci/affected_checks.py`.\n\n"
            "Koin provides a silent `Logger` from `:core:logger`. In `CommonModules.kt`, pass "
            "`isDebug = true` only for local debug builds. Release logging requires an explicit "
            "`releaseMinLevel`. Keep sensitive data out of messages and exceptions.\n\n" +
            "".join("- " + instructions[p] + "\n" for p in project.platforms))


def plan(project):
    files = {"README.md": readme(project).encode()}
    for pattern in source_patterns(project):
        matches = sorted(ROOT.glob(pattern))
        if not matches:
            raise ValueError(f"Missing template input: {pattern}")
        for source in matches:
            relative = source.relative_to(ROOT)
            if source.resolve() != source or not source.is_file() or ".git" in relative.parts:
                raise ValueError(f"Unsafe input: {relative}")
            path = relative.as_posix()
            target = path.replace(PACKAGE.replace(".", "/"), project.package.replace(".", "/"))
            # Compose and the Android catalog both need an unqualified fallback.
            for root in (RESOURCES, "androidApp/src/debug/res"):
                target = target.replace(f"{root}/values-{project.languages[0]}/", f"{root}/values/")
            if target in files:
                raise ValueError(f"Duplicate output: {target}")
            data = source.read_bytes()
            if source.suffix not in (".png", ".jar"):
                text = data.decode("utf-8")
                if path not in ("gradlew", "gradlew.bat"):
                    text = render(path, text.replace("\r\n", "\n"), project)
                    data = text.encode()
                if OLD_NAMES.search(text):
                    raise ValueError(f"Template identifier remains in {path}")
            if OLD_NAMES.search(target):
                raise ValueError(f"Template identifier remains in {target}")
            files[target] = data
    return files


def generate(args):
    project = configure(args)
    destination = args.output or ROOT.parent / project.name
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Destination already exists: {destination}")
    destination = destination.resolve()
    if ROOT in destination.parents or ".git" in (part.lower() for part in destination.parts):
        raise ValueError("Choose a directory outside the template and Git metadata")
    if not destination.parent.is_dir():
        raise ValueError(f"Parent directory does not exist: {destination.parent}")
    files = plan(project)
    print(f"{project.app} ({project.name}, {project.package})\n"
          f"Platforms: {', '.join(project.platforms)}\nLanguages: {', '.join(project.languages)}\n"
          f"Gradle modules: {', '.join(project.modules)}\n"
          f"Destination: {destination} ({len(files)} files)")
    if args.dry_run:
        print("Dry run. No files written.")
        return
    destination.mkdir()
    for path, data in files.items():
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    (destination / "gradlew").chmod(0o755)
    print("Created project. Open the destination in your IDE and configure your own Git repository.")


def main():
    parser = argparse.ArgumentParser(prog="setup.sh", description=__doc__, allow_abbrev=False)
    parser.add_argument("--app-name", help="user-visible application name")
    parser.add_argument("--project-name", help="Gradle project and iOS product name")
    parser.add_argument("--package", "--base-package", help="base package and application ID")
    parser.add_argument("--platforms", help="comma-separated android,ios,desktop,web (default all)")
    parser.add_argument("--languages", help="comma-separated en,ru,kk (default all)")
    parser.add_argument("--output", type=Path, help="new directory (default sibling named after project)")
    parser.add_argument("--non-interactive", action="store_true", help="use defaults and fail on missing names")
    parser.add_argument("--dry-run", action="store_true", help="validate and show the plan without writing")
    try:
        generate(parser.parse_args())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        raise SystemExit("\nSetup interrupted.")
    except EOFError:
        parser.error("Incomplete input. Supply all options or use --non-interactive.")


if __name__ == "__main__":
    main()
