"""Keep the agent-facing guidance true and small. Never run Gradle or render screenshots here.

Guidance is AGENTS.md, docs/*.md, each SKILL.md, the role files and README.md, of which the template
counts only the section named in SECTION. In the template and in generated apps every relative link
and every inline code span in it must name something the same tree contains.
A tree is its tracked files. Its source is the text of those named in SOURCE (code, build scripts and
configuration) outside the guidance and the Python tests. A link must lead to a tracked file or directory.
A code span, or a line of a fenced block, is split on spaces and each word is read by the first rule that fits:

1. Not checked (see `skipped`): placeholders with < > or an ellipsis, URLs, options such as `-x`,
   locations outside the repository that start with ~ $ % or #, and the ALLOWED patterns. Of a path with
   a < > placeholder rule 6 still reads the fixed parts: the directory before it and a whole file name after it.
2. `:core:domain` or `:shared:jvmTest`: the path is included in settings.gradle.kts, or its parent is
   and the last name is a task that occurs in source.
3. Another plain name in a `./gradlew` command is a task: it occurs in source, for example in pr-checks.yml.
4. A plain lowercase word such as `println` or `git` is prose or another tool's vocabulary: not checked.
5. In a span of several words, a shell command, only words ending in a tracked file suffix go on to rule 6.
6. `docs/settings.md`, `values/`, `*Main*`, `App.kt` (a slash, a glob or a tracked file suffix): a tracked
   file or directory, from the root or as its trailing part. Otherwise the same text occurs in source,
   like a route or a path that CI creates.
7. `Navigator.saver`, `selectTheme(ThemeMode.DARK)`, `PREFERENCE_KEYS`, `pr-ready`: every name occurs as a
   whole word in source or in a shell command of the same file, like a field of `gh --json`, or the word
   is a tracked path. Words with other punctuation are not checked.

Every `./gradlew` command in AGENTS.md must also use only tasks and options that pr-checks.yml runs,
unless LOCAL_ONLY explains the difference. A task that CI runs without a project path covers that task
in every project CI does not exclude with `-x`. A `python3` command in AGENTS.md must be a whole command
that pr-checks.yml runs, inline or as a line of a script.
"""

import posixpath
import re
import subprocess
import sys
import unittest
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_project_init as setup

ROOT = Path(__file__).resolve().parents[1]
# Budgets keep the always-loaded context small. Raising one should be a deliberate choice.
AGENTS_MAX_LINES = 100
AGENTS_MAX_BYTES = 6000
SKILL_MAX_LINES = 40
ROLE_MAX_LINES = 15
SKILL, ROLE = ".agents/skills/*/SKILL.md", ".codex/agents/*.toml"
GUIDANCE = ("AGENTS.md", "README.md", "docs/*.md", SKILL, ROLE)
# The map that the template-maintenance skill starts from. The rest of README explains options and examples.
SECTION = "\n## Maintaining the template\n"
SOURCE = {".kt", ".kts", ".py", ".sh", ".yml", ".yaml", ".toml", ".json", ".properties", ".xml", ".html",
          ".swift", ".plist", ".xcconfig", ".pbxproj", ".gitignore"}
# Code spans that name nothing in the tree. Keep the list short and give every pattern a reason.
ALLOWED = {
    "ScreenshotTest": "ending shared by screenshot test classes such as AppScreenshotTest",
    "*/*.preferences_pb": "settings file that the app composes and creates at run time",
    ":webApp:jsBrowserDevelopmentRun": "local development server of the Kotlin plugin, which CI does not run",
}
# Tasks and options that AGENTS.md may document although pr-checks.yml does not run them.
LOCAL_ONLY = {
    "--auto-correct": "rewrites sources, while CI only reports",
    "--rerun": "repeats the check after a local fix",
    ":shared:jvmTest": "CI runs this suite inside :shared:verifyRoborazziJvm and excludes it from jvmTest",
}
HERE = "tools/test_guidance.py"
NO_TASK = "is not a Gradle task that source or CI names"
FIX = ("Correct the guidance, keep it inside the conditional block of the platform that has it or, "
       f"if it names nothing in the project, add it to ALLOWED in {HERE} with a reason.")


def tracked():
    return subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT, text=True).rstrip("\0").split("\0")


def skipped(word):
    """Say why a word of a code span is never checked, or return None."""
    if "://" in word:
        return "URL"
    if word[0] == "-":
        return "option"
    if word[0] in "~$%#":
        return "outside the repository"
    allowed = next((reason for pattern, reason in ALLOWED.items() if fnmatchcase(word, pattern)), None)
    return allowed or ("placeholder" if re.search(r"[<>…]|\.\.\.", word) else None)


def spans(text):
    """Yield the line number and text of each inline code span and each line of a fenced block."""
    fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif fenced:
            yield number, line.strip()
        else:
            yield from ((number, span) for span in re.findall(r"`([^`\n]+)`", line))


def links(text):
    return [(number, link) for number, line in enumerate(text.splitlines(), 1)
            for link in re.findall(r"\]\(([^)\s]+)\)", line)]


def gradle_runs(commands):
    """Split ./gradlew commands into the tasks they run, the tasks they exclude and their options."""
    tasks, excluded, options = set(), set(), set()
    for command in commands:
        words = command.split()
        for before, word in zip(words, words[1:]):
            if word.startswith("-"):
                options.add(word.split("=")[0])
            elif before in ("-x", "--exclude-task"):
                excluded.add(word)
            elif before != "--tests":
                tasks.add(word)
    return tasks, excluded, options


class Tree:
    def __init__(self, root, files):
        self.root = root
        self.paths = set(files) | {parent.as_posix() for path in files for parent in PurePosixPath(path).parents}
        self.suffixes = {PurePosixPath(path).suffix for path in files} - {""}
        self.skills = {path.split("/")[2] for path in files if path.startswith(".agents/skills/")}
        self.guidance = sorted(path for path in files if any(fnmatchcase(path, pattern) for pattern in GUIDANCE))
        self.source = "\n".join(self.read(path) for path in sorted(set(files) - set(self.guidance))
                                if (PurePosixPath(path).suffix or PurePosixPath(path).name) in SOURCE
                                and not fnmatchcase(path, "tools/test_*.py"))
        self.words = set(re.findall(r"\w+", self.source))
        self.modules = set(re.findall(r'^include\("(:[^"]+)"\)', self.read("settings.gradle.kts"), re.M))

    def read(self, path):
        return (self.root / path).read_text()

    def guide(self, path):
        """Return the text to check. Lines of README outside SECTION stay empty, so line numbers keep their meaning."""
        before, found, rest = self.read(path).partition(SECTION)
        if not found:
            return before
        return "\n" * before.count("\n") + found + rest.partition("\n## ")[0]

    def has_path(self, path):
        if re.search(r"[*?\[]", path):
            return any(fnmatchcase(known, path) or fnmatchcase(known, "*/" + path) for known in self.paths)
        return any(known == path or known.endswith("/" + path) for known in self.paths)

    def has_word(self, word):
        if re.fullmatch(r"\w+", word):
            return word in self.words
        return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", self.source) is not None

    def missing(self, word, gradle, command, vocabulary=()):
        """Say what the tree lacks for one word of a code span, or return None."""
        if re.fullmatch(r":[\w:-]+", word):
            project, _, task = word.rpartition(":")
            if word in self.modules or project in self.modules and self.has_word(task):
                return None
            return NO_TASK if project in self.modules else "is not a project included in settings.gradle.kts"
        if gradle and re.fullmatch(r"[A-Za-z]\w*", word):
            return None if self.has_word(word) else NO_TASK
        word = re.sub(r"^\.[/\\]", "", word)
        path = word.rstrip("/")
        suffixed = PurePosixPath(path).suffix in self.suffixes
        if re.fullmatch(r"[a-z][a-z0-9]*", word) or command and not suffixed:
            return None
        if suffixed or re.search(r"[/*?]", word):
            return None if self.has_path(path) or self.has_word(path) else "is not a tracked file or directory"
        if re.fullmatch(r"[\w.,()-]+", path) and not self.has_path(path):
            lost = [name for name in re.findall(r"[\w-]+", path) if name not in vocabulary and not self.has_word(name)]
            return "names " + ", ".join(lost) + ", which is not a whole word in tracked source" if lost else None
        return None

    def missing_beside_placeholder(self, word):
        """Say which fixed part of a path the tree lacks: the directory before a < > placeholder or the file after."""
        head, opened, rest = word.partition("<")
        _, whole, name = rest.rpartition(">")[2].rpartition("/")
        parts = head.rpartition("/")[0], name if whole and PurePosixPath(name).suffix in self.suffixes else ""
        lost = [part for part in parts if part and opened and not self.has_path(part) and not self.has_word(part)]
        return f"names {lost[0]}, which is not a tracked file or directory" if lost else None

    def broken_references(self):
        problems = []
        for name in self.guidance:
            text = self.guide(name)
            for number, link in links(text):
                url = urlsplit(link)
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
                if not url.scheme and url.path and target not in self.paths:
                    problems.append(f"{name}:{number}: link {link} does not lead to a tracked file or directory.")
            commands = [span.split() for _, span in spans(text)]
            vocabulary = {name for words in commands if len(words) > 1 and words[0] != "./gradlew"
                          for name in re.findall(r"\w[\w-]*", " ".join(words))}
            for number, span in spans(text):
                words = span.split()
                gradle = words[:1] == ["./gradlew"]
                for word in words[gradle:]:
                    why = skipped(word)
                    reason = (self.missing_beside_placeholder(word) if why == "placeholder" else
                              None if why else self.missing(word, gradle, len(words) > 1, vocabulary))
                    if reason:
                        source = "" if word == span else f" in `{span}`"
                        problems.append(f"{name}:{number}: `{word}`{source} {reason}. {FIX}")
        return problems

    def unmatched_checks(self):
        """List documented ./gradlew and python3 commands that pr-checks.yml does not run."""
        workflow = self.read(".github/workflows/pr-checks.yml")
        ran, excluded, used = gradle_runs(re.findall(r"^[^#\n]*(\./gradlew .+)$", workflow, re.M))
        scripts = set(re.findall(r"^\s*(?:- )?(?:run: )?(python3 .+?)\s*$", workflow, re.M))
        problems = [f"AGENTS.md documents `{command}` but pr-checks.yml does not run exactly this command. Align them."
                    for command in self.documented_checks("python3 ") if command not in scripts]
        for command in self.documented_checks():
            tasks, _, options = gradle_runs([command])
            extra = {task for task in tasks
                     if task not in ran and (task.rpartition(":")[2] not in ran or task in excluded)}
            extra = sorted((extra | options - used) - LOCAL_ONLY.keys())
            if extra:
                problems.append(f"AGENTS.md documents `{command}` but pr-checks.yml does not run {', '.join(extra)}. "
                                f"Align them or add a local-only variant to LOCAL_ONLY in {HERE} with a reason.")
        return problems

    def documented_checks(self, start="./gradlew "):
        return [span for _, span in spans(self.read("AGENTS.md")) if span.startswith(start)]


def report(problems):
    return "\n" + "\n".join(problems)


class TemplateGuidanceTest(unittest.TestCase):
    longMessage = False

    @classmethod
    def setUpClass(cls):
        cls.tree = Tree(ROOT, tracked())

    def test_references_exist(self):
        self.assertTrue(self.tree.modules and self.tree.source)
        self.assertIn(SECTION, self.tree.read("README.md"))
        problems = self.tree.broken_references()
        self.assertFalse(problems, report(problems))
        words = {word for name in self.tree.guidance for _, span in spans(self.tree.read(name))
                 for word in span.split()}
        for pattern in ALLOWED:
            self.assertTrue(any(fnmatchcase(word, pattern) for word in words),
                            f"The guidance no longer uses {pattern}. Remove it from ALLOWED in {HERE}.")

    def test_documented_checks_run_in_ci(self):
        commands = self.tree.documented_checks()
        self.assertTrue(commands and self.tree.documented_checks("python3 "))
        problems = self.tree.unmatched_checks()
        self.assertFalse(problems, report(problems))
        documented = set().union(*gradle_runs(commands))
        for entry in LOCAL_ONLY:
            self.assertIn(entry, documented, f"AGENTS.md no longer uses {entry}. Remove it from LOCAL_ONLY in {HERE}.")

    def test_size_budgets(self):
        advice = "Shorten it. Raise the budget in " + HERE + " only as a deliberate choice."
        size = len((ROOT / "AGENTS.md").read_bytes())
        self.assertLessEqual(size, AGENTS_MAX_BYTES, f"AGENTS.md has {size} bytes. {advice}")
        budgets = {"AGENTS.md": AGENTS_MAX_LINES, SKILL: SKILL_MAX_LINES, ROLE: ROLE_MAX_LINES}
        kinds = set()
        for path in self.tree.guidance:
            for pattern, limit in budgets.items():
                if fnmatchcase(path, pattern):
                    kinds.add(pattern)
                    lines = len(self.tree.read(path).splitlines())
                    self.assertLessEqual(lines, limit, f"{path} has {lines} lines. {advice}")
        self.assertEqual(kinds, set(budgets))

    def test_docs_link_every_module(self):
        linked = [posixpath.normpath(posixpath.join("docs", unquote(urlsplit(link).path))) + "/"
                  for name in self.tree.guidance if name.startswith("docs/") for _, link in links(self.tree.read(name))]
        for module in sorted(self.tree.modules):
            folder = module[1:].replace(":", "/") + "/"
            self.assertTrue(any(path.startswith(folder) for path in linked),
                            f"docs/ never links {folder[:-1]}. Link it, for example in the module table of docs/architecture.md.")

    def test_every_skill_is_linked(self):
        linked = {posixpath.normpath(unquote(urlsplit(link).path))
                  for name in ("AGENTS.md", "README.md") for _, link in links(self.tree.read(name))}
        self.assertTrue(self.tree.skills)
        for skill in sorted(self.tree.skills):
            folder = ".agents/skills/" + skill
            self.assertTrue({folder, folder + "/SKILL.md"} & linked,
                            f"{folder} is invisible. Link its SKILL.md from AGENTS.md or README.md.")


class GeneratedGuidanceTest(unittest.TestCase):
    longMessage = False
    # Borrow the template copy under build/ and the real command line from the setup tests.
    setUpClass = classmethod(setup.SetupTest.setUpClass.__func__)
    setup_project = setup.SetupTest.setup_project

    def test_guidance_names_only_what_the_app_contains(self):
        for platforms in (",".join(setup.PLATFORMS), *setup.PLATFORMS):
            with self.subTest(platforms=platforms):
                out = self.work / platforms.replace(",", "-")
                self.setup_project(*setup.OPTIONS, "--platforms", platforms, "--output", out)
                tree = Tree(out, [path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()])
                self.assertLessEqual({"AGENTS.md", "README.md"}, set(tree.guidance))
                problems = tree.broken_references() + tree.unmatched_checks()
                self.assertFalse(problems, report(problems))

    def test_broken_guidance_is_reported(self):
        source = self.template / "AGENTS.md"
        original = source.read_text()
        self.addCleanup(source.write_text, original)
        tree = Tree(self.template, tracked())
        self.assertFalse(tree.broken_references() + tree.unmatched_checks())
        for broken in ("`:core:lost`", "`./gradlew :lost:jar`", "`./gradlew lostTask`", "`LostSymbol`",
                       "`Navigator.lostMember()`", "`LOST_KEYS`", "`docs/lost.md`", "`Lost.kt`", "`lost-files/`",
                       "[text](docs/lost.md)", "```\n./gradlew :lost:jar\n```", "`./gradlew :shared:lostTask`",
                       "`:shared:lostTask`", "`androidApp/lost/values-<code>/catalog.xml`",
                       "`values-<code>/lost.xml`"):
            with self.subTest(broken=broken):
                source.write_text(original + "\n" + broken + "\n")
                problems = tree.broken_references()
                self.assertEqual(len(problems), 1, problems)
                self.assertRegex(problems[0], r"(?i)^AGENTS\.md:\d+: .*lost")
        source.write_text(original + "\n`values-<code>/strings.xml` `git switch -c <task>` `$HOME/.gradle` "
                          '`./gradlew :shared:jvmTest --tests "*.NavigatorTest"` `gh run list --json headSha` '
                          "`headSha` `feature/<name>/<Name>Lost.kt` `~/<user>/lost.xml` `origin/main...HEAD`\n")
        self.assertFalse(tree.broken_references())
        self.assertEqual(skipped("files/<name>.preferences_pb"), ALLOWED["*/*.preferences_pb"])
        for command, expected in (("./gradlew :shared:jar --offline", "does not run --offline, :shared:jar."),
                                  ("python3 -m unittest discover -s lost", "does not run exactly this command.")):
            with self.subTest(command=command):
                source.write_text(original + f"\n`{command}`\n")
                self.assertFalse(tree.broken_references())
                problems = tree.unmatched_checks()
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(f"`{command}` but pr-checks.yml {expected}", problems[0])
