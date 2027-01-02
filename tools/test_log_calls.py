"""Pin the text scan of the `checkLogCalls` task in the root build.gradle.kts. Never run Gradle here.

The task trims each line, skips comments and reports a line in which one regular expression finds a match.
The expression uses only syntax that Kotlin's Regex and Python's re read alike, and the cases are ASCII,
so they run the text as the build script writes it.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "build.gradle.kts").read_text()
HERE = "tools/test_log_calls.py"
COMMENTS = ("//", "/*", "*")
REPORTED = (
    'println("state")', "print(value)", "if (debug) println(state)", "items.forEach(::println)",
    "console.log(state)", "console . error(state)", 'NSLog("%@", message)',
    "Log.d(TAG, message)", "android.util.Log.e(TAG, message, error)",
    "System.out.println(state)", "System.err.print(state)", "error.printStackTrace()", "kotlin.io.println(state)",
    "runCatching(load).onFailure(Throwable::printStackTrace)", "lines.forEach(console::log)", "console.dir(state)",
    "messages.forEach(::NSLog)", "send(Log::d)",
)
ACCEPTED = (
    "logger.info(message)", "writer.print(value)", "stream.println(x)", "fun println(message: String) = Unit",
    "blueprint(x)", "sprint(x)", "catalog.d(x)", "EventLog.d(x)", "LogLevel.DEBUG", "Logger.d(x)",
    "console.readLine()", "dialog.error",
)


class LogCallsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        block, found, _ = BUILD.partition("val call =")[2].partition("val hits =")
        parts = re.findall(r'"""(.*?)"""', block)
        shape = re.sub(r'""".*?"""|\s', "", block)
        if not (found and parts) or not re.fullmatch(r"Regex\(\+{%d},?\)" % (len(parts) - 1), shape):
            raise AssertionError("Between `val call =` and `val hits =` build.gradle.kts no longer has one Regex of "
                                 f"raw strings joined with +. Update the extraction in {HERE}.")
        # Like the JVM, read \w, \s and \b as ASCII classes.
        cls.call = re.compile("".join(parts), re.ASCII)

    def reported(self, line):
        """Mirror the task: trim the line, skip a comment, then search."""
        code = line.strip()
        return not code.startswith(COMMENTS) and self.call.search(code) is not None

    def test_log_calls_are_reported(self):
        for line in REPORTED:
            with self.subTest(line):
                self.assertTrue(self.reported(line))

    def test_other_code_passes(self):
        for line in ACCEPTED:
            with self.subTest(line):
                self.assertFalse(self.reported(line))

    def test_comment_lines_are_skipped(self):
        self.assertEqual(tuple(re.findall(r'code\.startsWith\("([^"]+)"\)', BUILD)), COMMENTS)
        for line in ('    // println("state")', "/* println(state) */", "     * println(state)"):
            with self.subTest(line):
                self.assertFalse(self.reported(line))
        self.assertTrue(self.reported('    println("state") // after code'))

    def test_a_match_in_any_source_set_fails_the_build(self):
        # The scan finds nothing in a clean tree, so Gradle alone would not show that it stopped working.
        scan = BUILD.partition('tasks.register("checkLogCalls")')[2].partition("\n    }\n")[0]
        self.assertIn('include("**/src/**/*.kt")', scan)
        self.assertRegex(scan, r"if \(hits\.isNotEmpty\(\)\) \{\n.*\n +throw GradleException\(")

    def test_scan_and_detekt_skip_the_same_files(self):
        rule = re.search(r"^  ForbiddenImport:\n(?:    .*\n)*?    excludes: \['([^']+)'\]\n",
                         (ROOT / "config/detekt/detekt.yml").read_text(), re.M)
        scan = re.search(r'exclude\(skippedFiles \+ "([^"]+)"\)', BUILD)
        self.assertTrue(rule and scan, "Expected one excluded glob in ForbiddenImport of config/detekt/detekt.yml "
                                       'and exclude(skippedFiles + "<glob>") in checkLogCalls of build.gradle.kts.')
        self.assertEqual(scan[1], rule[1], "checkLogCalls and ForbiddenImport must exclude the same log sinks.")
        sinks = {path.name for path in ROOT.glob(scan[1].replace("**/", "", 1))}
        self.assertEqual(sinks, {f"PlatformLogSink.{target}.kt" for target in ("android", "ios", "js", "jvm")})
        detekt = BUILD.partition('tasks.named<Detekt>("detekt") {')[2].partition("\n}")[0]
        for call in ("dependsOn(checkLogCalls)", "exclude(skippedFiles)"):
            self.assertIn(call, detekt, "The detekt task must run the scan and skip the same files.")
        folders = re.search(r"val skippedFiles =\s*listOf\((.*?)\)", BUILD, re.S)
        # Claude Code keeps parallel checkouts there. A stray file in one must not fail the main checkout.
        self.assertIn('"**/.claude/worktrees/**"', folders[1] if folders else "")


if __name__ == "__main__":
    unittest.main()
