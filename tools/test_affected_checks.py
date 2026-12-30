"""Exercise PR job selection offline, including Git's handling of renames."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/ci"))
import affected_checks

PLATFORMS = ("android", "ios", "desktop", "web")
COMMON = {"lint", "screenshots", "unit-tests"}
BUILDS = {"build-android", "build-ios", "build-jvm", "build-js", "test-js"}


class AffectedChecksTest(unittest.TestCase):
    def test_docs(self):
        paths = ["README.md", "AGENTS.md", "docs/setup/guide.md", "docs/screen.png"]
        self.assertEqual(affected_checks.skipped_jobs(paths, PLATFORMS), sorted(COMMON | BUILDS))

    def test_apps_and_unions_keep_common_checks(self):
        for paths, jobs in [
            (["androidApp/src/main/AndroidManifest.xml"], {"build-android"}),
            (["iosApp/iosApp.xcodeproj/project.pbxproj"], {"build-ios"}),
            (["desktopApp/src/main/main.kt"], {"build-jvm"}),
            (["webApp/src/webMain/resources/index.html"], {"build-js", "test-js"}),
            (["README.md", "iosApp/a.swift", "webApp/app.js"], {"build-ios", "build-js", "test-js"}),
        ]:
            with self.subTest(paths=paths):
                self.assertEqual(affected_checks.skipped_jobs(paths, PLATFORMS), sorted(BUILDS - jobs))

    def test_unknown_or_shared_changes_override_narrower_paths(self):
        self.assertEqual(affected_checks.skipped_jobs([], PLATFORMS), [])
        for path in [
            "shared/src/androidMain/A.kt", "core/storage/js/A.kt", "feature/settings/README.md",
            "resources/strings.xml", ".github/workflows/pr-checks.yml", ".github/ci/README.md",
            "tools/project_init.py", "setup.sh", "gradlew", "gradle/libs.versions.toml",
            ".agents/skills/add-feature/SKILL.md", ".codex/agents/reviewer.toml",
            "androidApp/build.gradle.kts", "webApp/gradle.properties", "desktopApp/build.gradle",
            "docs/build.gradle.kts", "docs/script.py", "iosApp2/app.swift", "other", "androidApp",
        ]:
            with self.subTest(path=path):
                self.assertEqual(affected_checks.skipped_jobs(["README.md", "iosApp/A.swift", path], PLATFORMS), [])

    def test_generated_subsets(self):
        self.assertEqual(affected_checks.skipped_jobs(["README.md"], ["ios"]), ["build-ios", "lint"])
        self.assertEqual(affected_checks.skipped_jobs(["README.md"], ["desktop"]), sorted(COMMON | {"build-jvm"}))
        self.assertEqual(affected_checks.skipped_jobs(["iosApp/A.swift"], ["ios", "web"]), ["build-js", "test-js"])
        self.assertEqual(affected_checks.skipped_jobs(["androidApp/A.kt"], ["ios", "web"]), [])

    @patch("affected_checks.subprocess.check_output")
    def test_unavailable_or_ambiguous_diff(self, git):
        base, head = "a" * 40, "b" * 40
        self.assertEqual(affected_checks.changed_paths("", head), [])
        git.assert_not_called()
        for results in [[OSError()], [b"a\nb\n"], [b"a\n", subprocess.CalledProcessError(1, "git")],
                        [b"a\n", b""], [b"a\n", b"README.md\0truncated"]]:
            git.side_effect = results
            self.assertEqual(affected_checks.changed_paths(base, head), [])

    def test_fork_history_and_renames(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

            def commit():
                git("add", "-A")
                git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "--no-gpg-sign", "-qm", "test")
                return git("rev-parse", "HEAD")

            def skips():
                output = repo / ".git/output"
                output.write_text("")
                env = dict(os.environ, BASE_SHA=base, HEAD_SHA=commit(), GITHUB_OUTPUT=str(output))
                subprocess.check_output([sys.executable, "-I", affected_checks.__file__, *PLATFORMS], cwd=repo, env=env)
                return json.loads(output.read_text().removeprefix("skip="))

            git("init", "-q")
            for name in ("androidApp", "iosApp", "shared"):
                (repo / name).mkdir()
            source = repo / "androidApp/old\nname.kt"
            source.write_text("app")
            (repo / "shared/common.kt").write_text("shared")
            ancestor = commit()
            (repo / "shared/base.kt").write_text("base only")
            base = commit()
            git("checkout", "-q", "--detach", ancestor)
            source.rename(repo / "iosApp/new name.swift")
            self.assertEqual(skips(), sorted(BUILDS - {"build-android", "build-ios"}))
            (repo / "shared/common.kt").rename(repo / "README.md")
            self.assertEqual(skips(), [])
