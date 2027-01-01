"""Check the Claude Code copies of skills and roles, the permission rules and the Bash guard.

The guard only receives commands as text on stdin. Nothing here runs Gradle or sets GITHUB_ACTIONS.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/ci"))
import agent_mirrors

if sys.version_info >= (3, 11):
    import tomllib

CLAUDE = ROOT / ".claude"
HOOK = ".claude/hooks/block-local-screenshots.sh"
MIRRORS = ".github/ci/agent_mirrors.py"
SYNC = "Edit .agents/skills or .codex/agents, then run python3 " + MIRRORS
ASK = ["git push", "gh pr create", "gh pr merge", "gh workflow run", "gh release create"]
SECRETS = ["*.jks", "*.keystore", "*.p12", "*.p8", "*.mobileprovision"]
# Extending this set is a decision. No role may edit files.
ROLE_TOOLS = {"Read", "Grep", "Glob", "Bash"}
BLOCKED = [
    "GITHUB_ACTIONS=true ./gradlew jvmTest",
    "export GITHUB_ACTIONS=true",
    "export GITHUB_ACTIONS",
    "env GITHUB_ACTIONS=true ./gradlew :shared:jvmTest",
    'export GITHUB_ACTIONS="true"\n./gradlew :shared:jvmTest',
    'FOO="a b" GITHUB_ACTIONS=1 ./gradlew jvmTest',
    "cd shared && GITHUB_ACTIONS=true ../gradlew jvmTest --tests '*ScreenshotTest'",
    "sh -c 'GITHUB_ACTIONS=true ./gradlew jvmTest'",
    'bash -lc "export GITHUB_ACTIONS=true; ./gradlew jvmTest"',
    "./gradlew :shared:recordRoborazziJvm",
    "./gradlew.bat verifyRoborazziJvm",
    "gradle compareRoborazziJvm",
    "./gradlew jvmTest -Proborazzi.test.record=true",
    "./gradlew detekt && ./gradlew recordRoborazziJvm",
    "(cd shared; ../gradlew verifyRoborazziJvm)",
    "./gradlew \\\n  :shared:RECORDROBORAZZIJVM --tests \"*ScreenshotTest\"",
    "/c/work/app/gradlew.bat -p shared recordRoborazziJvm 2>&1 | tail -n 20",
    "xvfb-run --auto-servernum ./gradlew :shared:verifyRoborazziJvm -Proborazzi.cleanupOldScreenshots=true",
]
ALLOWED = [
    'echo "${GITHUB_ACTIONS:-unset}"',
    'echo "GITHUB_ACTIONS=${GITHUB_ACTIONS:-unset}"',
    '[ "$GITHUB_ACTIONS" = true ] && echo ci',
    "env | grep GITHUB_ACTIONS",
    "unset GITHUB_ACTIONS; ./gradlew jvmTest",
    'grep -rn "GITHUB_ACTIONS=" .github/workflows',
    "grep -ri roborazzi shared/build.gradle.kts",
    "grep -i roborazzi gradle/libs.versions.toml | head -n 5",
    "git log --grep roborazzi",
    'git commit -m "Never set GITHUB_ACTIONS=true; keep ./gradlew recordRoborazziJvm in CI"',
    "git commit -m 'Explain why ./gradlew verifyRoborazziJvm is not run locally'",
    "./gradlew detekt",
    "./gradlew :shared:jvmTest detekt",
    "./gradlew :androidApp:assembleDebug 2>&1 | tail -n 20",
    "./gradlew --version && ls shared/build/outputs/roborazzi",
    "ls shared/src/jvmTest/screenshots\n./gradlew :desktopApp:jar",
    "gh run list --workflow generate-screenshots.yml",
    "python3 -m unittest discover -s tools",
]


def payload(command, **fields):
    return {"session_id": "0b5c", "transcript_path": "/home/dev/.claude/projects/app/0b5c.jsonl",
            "cwd": "/home/dev/app", "permission_mode": "default", "hook_event_name": "PreToolUse",
            "tool_name": "Bash", "tool_input": {"command": command, "description": "Run a check"},
            "tool_use_id": "toolu_01", **fields}


def run_hook(stdin):
    return subprocess.run(["sh", str(ROOT / HOOK)], input=stdin, text=True, capture_output=True, cwd=ROOT)


class MirrorTest(unittest.TestCase):
    def test_copies_match_their_sources(self):
        result = subprocess.run([sys.executable, "-B", MIRRORS, "--check"], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, f"{SYNC}\n{result.stdout}{result.stderr}")
        self.assertEqual(Path(agent_mirrors.__file__), ROOT / MIRRORS)
        self.assertIn(SYNC, (ROOT / MIRRORS).read_text())

    def test_sync_follows_the_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skill, role = root / ".agents/skills/demo/SKILL.md", root / ".codex/agents/explorer.toml"
            for path, text in ((skill, "---\nname: demo\n---\n[map](../../../README.md)\n"),
                               (role, 'name = "explorer"\ndescription = "Map it."\n'
                                      'developer_instructions = """\nRead "a" first.\nReport.\n"""\n')):
                path.parent.mkdir(parents=True)
                path.write_text(text)
            self.assertEqual([state for _, state, _ in agent_mirrors.sync(root)], ["missing", "missing"])
            self.assertEqual(agent_mirrors.differences(root), [])
            self.assertEqual((root / ".claude/skills/demo/SKILL.md").read_bytes(), skill.read_bytes())
            self.assertEqual((root / ".claude/agents/explorer.md").read_text(),
                             "---\nname: explorer\ndescription: Map it.\ntools: Read, Grep, Glob\n---\n\n"
                             'Read "a" first.\nReport.\n')
            skill.write_text("changed")
            role.write_text(role.read_text().replace("Report.", "Report gaps."))
            self.assertEqual([change[:2] for change in agent_mirrors.differences(root)],
                             [(".claude/skills/demo/SKILL.md", "outdated"), (".claude/agents/explorer.md", "outdated")])
            skill.unlink()
            role = role.rename(role.with_name("verifier.toml"))
            self.assertRaisesRegex(ValueError, "expected name", agent_mirrors.expected, root)
            good = role.read_text().replace('"explorer"', '"verifier"')
            role.write_text(good)
            self.assertEqual(sorted(change[:2] for change in agent_mirrors.sync(root)),
                             [(".claude/agents/explorer.md", "stale"), (".claude/agents/verifier.md", "missing"),
                              (".claude/skills/demo/SKILL.md", "stale")])
            # A tree without skills keeps no folder for them.
            self.assertEqual([p.relative_to(root).as_posix() for p in sorted((root / ".claude").rglob("*"))],
                             [".claude/agents", ".claude/agents/verifier.md"])
            self.assertEqual(agent_mirrors.sync(root), [])
            for name, text, error in (
                ("auditor", good.replace("verifier", "auditor"), "Choose the Claude Code tools of the auditor role"),
                ("verifier", 'model = "x"\n' + good, "expected name"),
                ("verifier", good.replace("Report", "Report\\n"), "expected name"),
                ("verifier", good.replace("Map it.", "Key: value"), "plain YAML scalar"),
            ):
                with self.subTest(text=text):
                    role.with_name(name + ".toml").write_text(text)
                    self.assertRaisesRegex(ValueError, error, agent_mirrors.expected, root)
                    role.with_name(name + ".toml").unlink()

    def test_no_symlinks(self):
        self.assertFalse(CLAUDE.is_symlink())
        for folder, folders, files in os.walk(CLAUDE):
            if Path(folder) == CLAUDE:
                folders[:] = [name for name in folders if name != "worktrees"]
            for name in folders + files:
                self.assertFalse((Path(folder) / name).is_symlink(), f"{folder}/{name}")

    def test_roles_cannot_edit(self):
        sources = {path.stem: path for path in (ROOT / ".codex/agents").glob("*.toml")}
        self.assertEqual({path.stem for path in (CLAUDE / "agents").iterdir()}, set(sources))
        for name, source in sources.items():
            with self.subTest(role=name):
                text = (CLAUDE / f"agents/{name}.md").read_text()
                role = re.fullmatch(r"---\nname: (\S+)\ndescription: (\S[^\n]*)\ntools: (\S[^\n]*)\n---\n\n(.+)",
                                    text, re.S)
                self.assertIsNotNone(role, text)
                self.assertEqual(role[1], name)
                tools = role[3].split(", ")
                self.assertIn("Read", tools)
                self.assertLessEqual(set(tools), ROLE_TOOLS)
                self.assertEqual(role[3], agent_mirrors.ROLE_TOOLS[name])
                self.assertEqual(agent_mirrors.read_role(source.name, source.read_text()), (name, role[2], role[4]))
                if sys.version_info >= (3, 11):
                    toml = tomllib.loads(source.read_text())
                    self.assertEqual((toml["description"], toml["developer_instructions"]), (role[2], role[4]))
        self.assertNotIn("Bash", agent_mirrors.ROLE_TOOLS["explorer"])


class SettingsTest(unittest.TestCase):
    def test_rules_and_hook(self):
        settings = json.loads((CLAUDE / "settings.json").read_text())
        self.assertEqual(set(settings), {"permissions", "hooks"})
        permissions = settings["permissions"]
        self.assertEqual(set(permissions), {"ask", "deny"})
        for rule in permissions["ask"] + permissions["deny"]:
            self.assertRegex(rule, r"^(Bash\([a-z][a-z ]+ \*\)|(Read|Edit)\(/[^()\s]+\))$")
        self.assertCountEqual(permissions["ask"], [f"Bash({action} *)" for action in ASK])
        ignored = (ROOT / ".gitignore").read_text().splitlines()
        for pattern in SECRETS:
            self.assertIn(pattern, ignored)
            self.assertIn(f"Read(/**/{pattern})", permissions["deny"])
        self.assertTrue((ROOT / "shared/src/jvmTest/screenshots").is_dir())
        self.assertIn("Edit(/shared/src/jvmTest/screenshots/**)", permissions["deny"])
        for path in (".claude/worktrees/", ".claude/settings.local.json"):
            self.assertIn(path, ignored)
        command = f'sh "$CLAUDE_PROJECT_DIR/{HOOK}"'
        self.assertEqual(settings["hooks"], {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}]})
        self.assertTrue((ROOT / HOOK).is_file())
        # CRLF from a Windows checkout would turn the guard into a syntax error that blocks every command.
        self.assertNotIn(b"\r", (ROOT / HOOK).read_bytes())
        self.assertIn("/.claude/hooks/*.sh text eol=lf", (ROOT / ".gitattributes").read_text().splitlines())


class HookTest(unittest.TestCase):
    def test_blocks_local_rendering(self):
        self.assertGreaterEqual(len(BLOCKED), 8)
        for command in BLOCKED:
            for style in ({"separators": (",", ":")}, {"indent": 2}):
                with self.subTest(command=command, style=style):
                    result = run_hook(json.dumps(payload(command), ensure_ascii=False, **style))
                    self.assertEqual((result.returncode, result.stdout), (2, ""), result.stderr)
                    reason = result.stderr.splitlines()
                    self.assertEqual(len(reason), 2, result.stderr)
                    self.assertRegex(reason[0], r"^Blocked: the command (sets GITHUB_ACTIONS|runs Roborazzi)")
                    self.assertIn('"Screenshot tests" in AGENTS.md', reason[1])
                    skill = re.search(r"\.agents/skills/\S+/SKILL\.md", reason[1])[0]
                    self.assertTrue((ROOT / skill).is_file())
        self.assertIn("## Screenshot tests\n", (ROOT / "AGENTS.md").read_text())

    def test_passes_everything_else(self):
        self.assertGreaterEqual(len(ALLOWED), 12)
        words = "/home/dev/gradle roborazzi/GITHUB_ACTIONS=true ./gradlew recordRoborazziJvm"
        harmless = [json.dumps(payload(command), ensure_ascii=False, **style)
                    for command in ALLOWED for style in ({"separators": (",", ":")}, {"indent": 2})]
        harmless += [json.dumps(item, ensure_ascii=False) for item in (
            payload("git status --short", cwd=words, transcript_path=words + "/0b5c.jsonl"),
            payload("ls", tool_input={"description": f'Not "command": "{BLOCKED[0]}"', "command": "ls дала"}),
            payload("", tool_name="Write", tool_input={"file_path": words, "content": BLOCKED[0]}),
            payload("", tool_input={"command": None, "description": BLOCKED[0]}),
            {"command": ["./gradlew", "recordRoborazziJvm"]}, {}, [], None,
        )]
        harmless += ["", "\n", "not json", '{"tool_input": {"command": "./gradlew recordRoborazziJvm',
                     "GITHUB_ACTIONS=true ./gradlew recordRoborazziJvm"]
        for stdin in harmless:
            with self.subTest(stdin=stdin):
                result = run_hook(stdin)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
