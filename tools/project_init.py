"""Generate a standalone project from this template. Requires Python 3.9+."""

import argparse
import functools
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/ci"))
import agent_mirrors

PACKAGE = "com.alad1nks.startkmp"
OLD_NAMES = re.compile(r"start-?kmp|alad1nks", re.I)
TARGETS = {"android": "android", "ios": "ios", "desktop": "jvm", "web": "js"}
LANGUAGES = ("en", "ru", "kk")
RESOURCES = "resources/src/commonMain/composeResources"
# Claude Code runs this guard before a shell command. Only Desktop apps have screenshots to guard.
HOOK = ".claude/hooks/block-local-screenshots.sh"
APP_AGENTS = ("explorer", "reviewer", "verifier")
PREFERENCE_KEYS = ("dark_theme", "language")
# Jobs that check the template itself. Every other job must belong to job_ids().
TEMPLATE_ONLY_JOBS = {"project-init", "generated-projects"}
KEYWORDS = set("""
abstract as assert boolean break byte case catch char class const continue default do double
else enum extends false final finally float for fun goto if implements import in instanceof
int interface is long native new null object package private protected public return short
static strictfp super switch synchronized this throw throws transient true try typealias
typeof val var void volatile when while
""".split())
# Each package segment becomes a folder. Git, Detekt and checkLogCalls skip folders with these names.
SKIPPED_FOLDERS = {"build", "captures", "generated", "xcuserdata"}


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


def swap(path, text, old, new, count=1):
    """Replace a literal the template must contain count times, or at least once when count is None."""
    found = text.count(old)
    if not found or count and found != count:
        raise ValueError(f"Template contract changed in {path}: {old!r} found {found} times, expected {count or 'some'}")
    return text.replace(old, new)


def resub(path, text, pattern, new, count=1, flags=0):
    """Replace a pattern the template must match exactly count times."""
    text, found = re.subn(pattern, new, text, flags=flags)
    if found != count:
        raise ValueError(f"Template contract changed in {path}: {pattern!r} matched {found} times, expected {count}")
    return text


@functools.cache
def language_names():
    """Read the enum constant of each language code from the model instead of repeating it here."""
    path = f"core/model/src/commonMain/kotlin/{PACKAGE.replace('.', '/')}/core/model/Language.kt"
    names = {code: name for name, code in re.findall(r'^ *(\w+)\("([\w-]+)"\)', (ROOT / path).read_text("utf-8"), re.M)}
    if set(names) != set(LANGUAGES):
        codes = ", ".join(sorted(set(names) ^ set(LANGUAGES)))
        raise ValueError(f'Keep LANGUAGES and the NAME("code") entries of {path} aligned: {codes}')
    return names


@functools.cache
def line_limit():
    found = re.findall(r"^max_line_length *= *(\d+)\s*$", (ROOT / ".editorconfig").read_text("utf-8"), re.M)
    if len(found) != 1:
        raise ValueError("Expected one max_line_length in .editorconfig")
    return int(found[0])


def kotlin_literal(value):
    return re.sub(r'(["\\$])', r'\\\1', value)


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
    if len(parts) < 2 or any(
            not re.fullmatch("[a-z][a-z0-9]*", p) or p in KEYWORDS for p in parts
    ):
        raise ValueError("Use at least two lowercase package segments, starting with letters, without keywords")
    if parts[0] in ("java", "kotlin", "android"):
        raise ValueError("Reserved package prefix")
    if SKIPPED_FOLDERS.intersection(parts):
        raise ValueError(f"Avoid the package segments {', '.join(sorted(SKIPPED_FOLDERS))}: Git or Detekt skips such folders")
    if any(OLD_NAMES.search(value) for value in (app, name, package)):
        raise ValueError("Choose new identifiers without template names")
    platforms = select(ask(args.platforms, f"Platforms ({','.join(TARGETS)})", "all"), TARGETS, "platforms")
    languages = select(ask(args.languages, f"Languages ({','.join(LANGUAGES)})", "all"), LANGUAGES, "languages")
    return Project(app.strip(), name, package, platforms, languages)


def source_patterns(project):
    """Only take explicit project inputs, never a recursive copy of the checkout."""
    yield from ("docs/architecture.md", "docs/settings.md")
    for agent in APP_AGENTS:
        yield f".codex/agents/{agent}.toml"
    # plan() adds the copies of the shipped skills and roles that Claude Code reads.
    yield from (".claude/settings.json", ".github/ci/agent_mirrors.py")
    yield from ("AGENTS.md", ".editorconfig", ".gitattributes", ".gitignore", "gradlew", "gradlew.bat", "gradle.properties",
                "gradle/gradle-daemon-jvm.properties", "gradle/libs.versions.toml",
                "gradle/wrapper/gradle-wrapper.jar", "gradle/wrapper/gradle-wrapper.properties",
                "settings.gradle.kts", "build.gradle.kts", "config/detekt/detekt.yml", ".github/workflows/pr-checks.yml",
                ".github/ci/affected_checks.py", ".github/dependabot.yml", f"{RESOURCES}/values/languages.xml",
                ".agents/prepare-checks.sh", ".github/workflows/copilot-setup-steps.yml")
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
        yield HOOK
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
        modules = [name.replace(":", "/") for name in re.findall(r'^include\(":(.+)"\)$', text, re.M)]
        if len(modules) != text.count("include(") or set(project.modules).difference(modules):
            raise ValueError(f"Template contract changed in {path}: expected one include(\":module\") line "
                             f"for each of {', '.join(project.modules)}")
        return re.sub(r'^include\(":(.+)"\)\n', lambda m: m[0] if m[1].replace(":", "/") in project.modules else "",
                      text, flags=re.M).rstrip() + "\n"

    def drop_block(header, required=False):
        # The template closes each DSL block at the indentation of its first line.
        # Scripts differ in the blocks they declare, so every header line found must go with its block.
        nonlocal text
        headers = len(re.findall(r"^ *" + re.escape(header) + "$", text, re.M))
        text = resub(path, text, r"^( *)" + re.escape(header) + r"\n.*?^\1}\n", "",
                     count=max(headers, int(required)), flags=re.M | re.S)

    # The line removals below may match nothing in a script without that target.
    # The scan at the end rejects any target they leave behind. It does not know Roborazzi, whose block must match.
    if "android" not in project.platforms:
        text = re.sub(r"^.*(?:libs\.plugins\.android|import org\.jetbrains\.kotlin\.gradle\.dsl\.JvmTarget).*\n",
                      "", text, flags=re.M)
        drop_block("android {")
        if path == "shared/build.gradle.kts":
            drop_block("dependencies {", required=True)
    if "ios" not in project.platforms:
        if path == "shared/build.gradle.kts":
            drop_block("listOf(", required=True)
        text = text.replace("    iosArm64()\n    iosSimulatorArm64()\n", "")
    if "desktop" not in project.platforms:
        text = re.sub(r"^.*(?:libs\.plugins\.(?:kotlinJvm|roborazzi)|jvm\(\)).*\n", "", text, flags=re.M)
        drop_block("jvmTest.dependencies {")
        drop_block("roborazzi {", required=path == "shared/build.gradle.kts")
    if "web" not in project.platforms:
        drop_block("js {")
    for platform, target in TARGETS.items():
        if platform not in project.platforms:
            drop_block(target + "Main.dependencies {")
    if path == "resources/build.gradle.kts":
        def folders(codes):
            # One pair per line fits the line limit for any number of languages. The default language comes first.
            names = ["values", *("values-" + code for code in codes[1:])]
            pairs = [f'                "{code}" to "{name}",\n' for code, name in zip(codes, names)]
            return "mapOf(\n" + "".join(pairs) + "            )"

        text = swap(path, text, folders(LANGUAGES), folders(project.languages))
    # A script that still names the target of an unselected platform was not fully reduced.
    # The package is the user's text, so a segment such as js or android in it is not a leftover.
    scanned = text.replace(project.package, "_")
    for platform, target in TARGETS.items():
        found = platform not in project.platforms and re.search(
            rf"\b{target}(?!(?:Target|Toolchain)\b)(?:[A-Z]\w*)?\b", scanned)
        if found:
            line = scanned[scanned.rfind("\n", 0, found.start()) + 1:].split("\n", 1)[0].strip()
            raise ValueError(f"Template contract changed in {path}: "
                             f"{found[0]} remains without {platform} in {line!r}")
    return re.sub(r"\n{3,}", "\n\n", text.strip()).replace("{\n\n", "{\n").replace("\n\n}", "\n}") + "\n"


def catalog(path, text, project):
    omit = []
    if "android" not in project.platforms:
        omit.extend(["agp ", "android-", "androidApplication ", "androidMultiplatformLibrary ",
                     "androidx-activity", "compose-uiTooling "])
    if "desktop" not in project.platforms:
        omit.extend(["roborazzi", "kotlinJvm ", "kotlinx-coroutines-swing ", "compose-uiTest "])
    if "core/storage/datastore" not in project.modules:
        omit.append("datastore")
    lines = text.splitlines(True)
    for prefix in omit:
        if not any(line.startswith(prefix) for line in lines):
            raise ValueError(f"Template contract changed in {path}: no entry starts with {prefix!r}")
    return "".join(line for line in lines if not line.startswith(tuple(omit)))


def job_ids(platforms):
    jobs = {"build-" + TARGETS[p] for p in platforms} | {"changes", "lint"}
    if "desktop" in platforms:
        jobs.update(("screenshots", "unit-tests"))
    if "web" in platforms:
        jobs.add("test-js")
    return jobs


def checks(path, text, project):
    jobs = job_ids(project.platforms)
    header, body = text.split("jobs:\n", 1)
    blocks = re.split(r"(?=^  [\w-]+:\n)", body, flags=re.M)
    # Text between jobs: and the first job, such as a comment, belongs to no job and is dropped.
    by_id = {block.partition(":")[0].strip(): block for block in blocks if re.match(r"  [\w-]+:\n", block)}
    selected = [name for name in by_id if name in jobs]
    if jobs.difference(selected) or "pr-ready" not in by_id:
        raise ValueError("Missing PR check in template")
    unknown = by_id.keys() - job_ids(TARGETS) - TEMPLATE_ONLY_JOBS - {"pr-ready"}
    if unknown or len(by_id) != len(re.findall(r"^  [^\s#]", body, re.M)):
        raise ValueError(f"Add every job in {path} to job_ids or TEMPLATE_ONLY_JOBS: "
                         + (", ".join(sorted(unknown)) or "unreadable job id"))
    by_id["changes"] = swap(path, by_id["changes"], " ".join(TARGETS), " ".join(project.platforms))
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
    # Only some instructions cite source paths.
    return result.replace(PACKAGE.replace(".", "/"), project.package.replace(".", "/"))


def claude_settings(path, text, project):
    """Keep the hook and the rule that guard screenshots only with Desktop. The layout stays that of the template."""
    rule = "Edit(/shared/src/jvmTest/screenshots/**)"
    try:
        settings = json.loads(text)
        known = json.dumps(settings, indent=2, ensure_ascii=False) + "\n" == text
        hooks = json.dumps(settings.pop("hooks"))
        settings["permissions"]["deny"].remove(rule)
        reduced = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
        known = known and hooks.count('"command":') == 1 and HOOK in hooks and rule not in reduced
    except (ValueError, LookupError, TypeError, AttributeError):
        known = False
    if not known:
        raise ValueError(f"Template contract changed in {path}: expected the layout of json.dumps with indent=2, "
                         f"one hook that runs {HOOK} and one {rule}")
    return text if "desktop" in project.platforms else reduced


def render(path, text, project):
    # Most files name neither the package nor the project, so this line and the last one stay unchecked.
    text = text.replace(PACKAGE, project.package)
    default = project.languages[0]
    removed = [code for code in LANGUAGES if code not in project.languages]
    names = language_names()

    def drop(code):
        # A kept language is replaced by itself, so every run checks the lines of every language.
        return "" if code in removed else r"\g<0>"

    if path.endswith(".gradle.kts"):
        text = gradle(path, text, project)
    elif path == "gradle/libs.versions.toml":
        text = catalog(path, text, project)
    elif path == "gradle.properties":
        common, marker, android = text.partition("#Android\n")
        if not marker or any(line and not line.startswith(("android.", "#")) for line in android.splitlines()):
            raise ValueError(f"Template contract changed in {path}: keep only android.* properties after #Android")
        if "android" not in project.platforms:
            text = common.rstrip() + "\n"
    elif path == ".claude/settings.json":
        text = claude_settings(path, text, project)
    elif path.endswith(".md"):
        text = instructions(path, text, project)
    elif path.endswith("pr-checks.yml"):
        text = checks(path, text, project)
    elif path.endswith(".kt"):
        text = kotlin(text)
        if path.endswith("/Language.kt"):
            for code in LANGUAGES:
                text = resub(path, text, rf'^    {names[code]}\("{code}"\),\n', drop(code), flags=re.M)
        elif path.endswith("/SettingsScreen.kt"):
            for code in LANGUAGES:
                # The resource import and the picker row.
                text = resub(path, text, rf"^.*\.language_{code},?\n", drop(code), count=2, flags=re.M)
        elif path.endswith("/AppResource.kt"):
            text = swap(path, text, '"en_$key"', f'"{default}_$key"')
        elif path.endswith("/AppScreenshotTest.kt") and project.languages != LANGUAGES:
            # The full interaction suite assumes every language row exists.
            full = text
            # Name the cases, so that a new one is never dropped with them.
            cases = "".join(rf"    @Test\n    fun {case}\(\)(?:(?!    @Test\n).)*"
                            for case in ("systemLight", "darkRussian", "lightKazakhWide", "restoreSystemDark"))
            text = resub(path, text, cases + r"(?=    @Test\n    fun homeCompact\()", """    @Test
    fun systemLight() = checkScreen("system-light") {}

    @Test
    fun systemDark() = checkScreen("system-dark", systemDark = true) {}

""", flags=re.S)

            def unused(match):
                # Drop only imports that the removed cases used by name and the kept ones do not.
                name = rf"\b{match[1]}\b"
                return "" if len(re.findall(name, full)) > 1 and len(re.findall(name, text)) == 1 else match[0]

            text = re.sub(r"^import .+\.(\w+)\n", unused, text, flags=re.M)
            text = swap(path, text, 'systemLanguage = "en"', f'systemLanguage = "{default}"')
        elif path.endswith("/AppResourceTest.kt"):
            text = swap(path, text, "FallsBackToEnglish", "FallsBackToDefault")
            text = swap(path, text, 'assertEquals("Settings", getString(title.localized("xx")))',
                        f'assertEquals(getString(title.localized("{default}")), getString(title.localized("xx")))')
            for code in removed:
                # A test need not mention every language. Only a whole assertion on one line can go.
                # plan() rejects the references that remain.
                text = re.sub(rf'^ *assert\w+\(.*(?:language_{code}\b|localized\("{code}"\)).*\)\n', "", text, flags=re.M)
        elif path.endswith("/SettingsViewModelTest.kt"):
            for code in removed:
                # Unchecked for the same reason.
                text = text.replace("Language." + names[code], "Language." + names[default])
                text = text.replace(f'"{code}"', f'"{default}"')
            for key in PREFERENCE_KEYS:
                # A setting may have no case here. StorageImpl.kt must declare every key.
                text = text.replace(f'"{key}"', f'"{project.package}.{key}"')
        elif path.endswith("/StorageImpl.kt"):
            for key in PREFERENCE_KEYS:
                text = swap(path, text, f'"{key}"', f'"{project.package}.{key}"')
        elif path.startswith("desktopApp/") and path.endswith("/main.kt"):
            text = swap(path, text, 'title = "startkmp"', f'title = "{kotlin_literal(project.app)}"')
    elif path == f"{RESOURCES}/values/languages.xml":
        for code in LANGUAGES:
            text = resub(path, text, rf'^.*name="language_{code}".*\n', drop(code), flags=re.M)
    elif path.startswith("androidApp/") and path.endswith("/strings.xml"):
        title = html.escape(re.sub(r'(["\\])', r'\\\1', project.app), quote=False)
        text = swap(path, text, '>startkmp<', f' formatted="false">"{title}"<')
    elif path.endswith("index.html"):
        text = swap(path, text, 'lang="en"', f'lang="{default}"')
        text = swap(path, text, "startkmp", html.escape(project.app), count=None)
    elif path.endswith("Config.xcconfig"):
        text = swap(path, text, ".startkmp$(TEAM_ID)", "")
    elif path.endswith("project.pbxproj"):
        text = swap(path, text, "developmentRegion = en;", f"developmentRegion = {default};")
        regions = "".join(f"\t\t\t\t{code},\n" for code in project.languages)
        text = swap(path, text, "knownRegions = (\n\t\t\t\ten,\n\t\t\t\tBase,\n\t\t\t);",
                    f"knownRegions = (\n{regions}\t\t\t\tBase,\n\t\t\t);")
    elif path.endswith("Info.plist"):
        if "CFBundleLocalizations" in text:
            raise ValueError(f"Template contract changed in {path}: the generator writes CFBundleLocalizations itself")
        locales = "".join(f"\t\t<string>{code}</string>\n" for code in project.languages)
        text = swap(path, text, '<plist version="1.0">\n<dict>', '<plist version="1.0">\n<dict>\n'
                    "\t<key>CFBundleDisplayName</key>\n"
                    f"\t<string>{html.escape(project.app, quote=False)}</string>\n"
                    f"\t<key>CFBundleLocalizations</key>\n\t<array>\n{locales}\t</array>")
    return text.replace("startkmp", project.name)


def check_kotlin(path, text, project):
    """Reject Kotlin that names a removed language or is too wide for ktlint."""
    stale = "|".join(rf'Language\.{language_names()[code]}\b|language_{code}\b|localized\("{code}"\)'
                     for code in LANGUAGES if code not in project.languages)
    found = stale and path.endswith(".kt") and re.search(stale, text)
    if found:
        raise ValueError(f"Removed language remains in {path}: {found[0]}")
    # A value no longer than the template name it replaces cannot make a template line too wide.
    inputs = (("--package", project.package, PACKAGE), ("--project-name", project.name, "startkmp"),
              ("--app-name", kotlin_literal(project.app), "startkmp"))
    for number, line in enumerate(text.splitlines(), 1):
        width = len(line.encode("utf-16-le")) // 2  # ktlint counts UTF-16 code units.
        if width > line_limit() and not line.startswith(("package ", "import ")):
            def occurs(name):
                # A name that occurs on this line only inside a longer one is not the option to shorten.
                rest = line
                for _, value, _ in inputs:
                    rest = rest.replace(value, "") if len(value) > len(name) else rest
                return name in rest

            long = " or ".join(flag for flag, value, old in inputs if len(value) > len(old) and occurs(value))
            raise ValueError(f"{path}:{number} has {width} columns, over the limit of {line_limit()}: "
                             f"shorten {long or 'the template line'}")


def readme(project):
    instructions = {
        "android": "Android — run `./gradlew :androidApp:assembleDebug` with Android SDK 37.1. "
                   "`./gradlew testAndroidHostTest` runs the `commonTest` tests on the host JVM.",
        "ios": "iOS — set TEAM_ID in iosApp/Configuration/Config.xcconfig and open iosApp/iosApp.xcodeproj. "
               "Run `./gradlew iosSimulatorArm64Test` on an Apple silicon Mac with an iOS Simulator.",
        "desktop": "Desktop — run `./gradlew :desktopApp:run`. Run `./gradlew jvmTest` locally. "
                   "PR checks run `./gradlew jvmTest -x :shared:jvmTest` because the screenshots job runs the shared suite. "
                   "Render screenshots only in GitHub Actions following the "
                   "[screenshot workflow](.agents/skills/screenshot-workflow/SKILL.md).",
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
    instructions["desktop"] += (" Generate screenshots starts PR checks for the commit it pushes "
                                "when the branch has an open PR.")
    guards = " and denies reading signing files"
    if "desktop" in project.platforms:
        guards = (", denies reading signing files and editing reference screenshots, "
                  "and blocks local screenshot rendering. "
                  "On Windows the blocking needs the shell of Git for Windows")
    return (f"# {project.name}\n\nBase package `{project.package}`. "
            f"Enabled languages are {', '.join(project.languages)}. The default values directory uses {project.languages[0]}.\n\n"
            "Start with [AGENTS.md](AGENTS.md) for checks and "
            "[agent roles](.codex/agents). Codex loads project settings only in "
            "[trusted projects](https://developers.openai.com/codex/config-basic/). "
            "Review the role files before deciding whether to trust this project.\n\n"
            "Claude Code reads copies of the roles and skills under `.claude`. After a role or skill changes, run "
            "`python3 .github/ci/agent_mirrors.py` to rewrite them. PR checks fail while they differ. "
            "Skills and roles of your own can live beside the copies. "
            "[.claude/settings.json](.claude/settings.json) asks before a push, a pull request, "
            f"a workflow run or a release{guards}. "
            "These are guard rails against accidents, not a security boundary.\n\n"
            "See [architecture and navigation](docs/architecture.md) "
            "for entry points and [Settings](docs/settings.md) for a complete feature.\n\n"
            "Use JDK 21 and run `./gradlew detekt` from the project root. "
            "The Gradle daemon requires an Amazon JDK 21 (`gradle/gradle-daemon-jvm.properties`): "
            "a JDK 21 from another vendor is not accepted, and Gradle downloads the matching one "
            "when the network allows it. To prepare a fresh, restricted or cloud environment, allow the hosts "
            "listed at the top of `.agents/prepare-checks.sh` and run `sh .agents/prepare-checks.sh` once. "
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
    language_names()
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
                if source.suffix in (".kt", ".kts"):
                    check_kotlin(target, text, project)
            if OLD_NAMES.search(target):
                raise ValueError(f"Template identifier remains in {target}")
            files[target] = data
    # Claude Code reads its own folders. The mirror tool derives the copies from the rendered skills and roles.
    for target, data in agent_mirrors.copies(files).items():
        if target in files:
            raise ValueError(f"Duplicate output: {target}")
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
    parser.add_argument("--platforms", help=f"comma-separated {','.join(TARGETS)} (default all)")
    parser.add_argument("--languages", help=f"comma-separated {','.join(LANGUAGES)} (default all)")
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
