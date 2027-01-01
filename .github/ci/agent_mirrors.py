"""Copy the agent skills and roles to the folders Claude Code reads. Requires Python 3.9+.

Edit the sources in .agents/skills and .codex/agents, then run this file. --check only reports.
"""

import argparse
import re
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
# Claude Code tools per role. A role without an entry is an error, so a new role forces a decision.
# No role edits files. Bash is granted only to read the combined diff or to run checks.
ROLE_TOOLS = {
    "explorer": "Read, Grep, Glob",
    "reviewer": "Read, Grep, Glob, Bash",
    "verifier": "Read, Grep, Glob, Bash",
}
# The roles use three plain keys in this order. Anything else needs a deliberate change here.
ROLE = re.compile(r'name = "([a-z0-9-]+)"\ndescription = "([^"\\\n]+)"\n'
                  r'developer_instructions = """\n((?:[^"\\]|"(?!""))+\n)"""\n?')
MIRRORS = (".claude/skills/*/SKILL.md", ".claude/agents/*.md")


def read_role(path, text):
    """Return the name, description and instructions of the .codex/agents role at path."""
    role, name = ROLE.fullmatch(text), PurePosixPath(path).stem
    if not role or role[1] != name:
        raise ValueError(f"{path}: expected name, description and developer_instructions for {name}")
    if re.search(r":(?:\s|$)|\s#|^[^A-Za-z]", role[2]):
        raise ValueError(f"{path}: keep the description a plain YAML scalar")
    return role.groups()


def copies(sources):
    """Map each Claude Code copy to its bytes. Sources map paths to bytes, and only skills and roles count."""
    files = {}
    for path, data in sorted(sources.items()):
        skill = re.fullmatch(r"\.agents/skills/([^/]+)/SKILL\.md", path)
        if skill:
            # Same depth as the source, so relative links keep working without a rewrite.
            files[f".claude/skills/{skill[1]}/SKILL.md"] = data
        elif re.fullmatch(r"\.codex/agents/[^/]+\.toml", path):
            name, description, instructions = read_role(path, data.decode("utf-8").replace("\r\n", "\n"))
            if name not in ROLE_TOOLS:
                raise ValueError(f"Choose the Claude Code tools of the {name} role in ROLE_TOOLS")
            header = f"---\nname: {name}\ndescription: {description}\ntools: {ROLE_TOOLS[name]}\n---\n\n"
            files[f".claude/agents/{name}.md"] = (header + instructions).encode()
    return files


def expected(root):
    """Map each Claude Code copy under root to the bytes its source implies."""
    root = Path(root)
    sources = [*root.glob(".agents/skills/*/SKILL.md"), *root.glob(".codex/agents/*.toml")]
    return copies({path.relative_to(root).as_posix(): path.read_bytes() for path in sources})


def differences(root):
    """List (path, state, data) for copies that are missing, outdated or left without a source."""
    root = Path(root)
    files = expected(root)
    found = []
    for path, data in files.items():
        target = root / path
        if target.is_symlink() or not target.is_file():
            found.append((path, "missing", data))
        elif target.read_bytes() != data:
            found.append((path, "outdated", data))
    for pattern in MIRRORS:
        for target in sorted(root.glob(pattern)):
            path = target.relative_to(root).as_posix()
            if path not in files:
                found.append((path, "stale", None))
    return found


def sync(root):
    """Write the copies under root, remove stale ones and return what changed."""
    root = Path(root)
    changes = differences(root)
    for path, _, data in changes:
        target = root / path
        if target.is_symlink() or data is None:
            target.unlink()
        if data is None:
            # Leave no empty folder behind, also when the last skill goes.
            for folder in target.parents:
                if folder.name == ".claude" or any(folder.iterdir()):
                    break
                folder.rmdir()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return changes


def main():
    parser = argparse.ArgumentParser(prog="agent_mirrors.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="report differences without writing")
    args = parser.parse_args()
    try:
        changes = differences(ROOT) if args.check else sync(ROOT)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for path, state, _ in changes:
        print(f"{state}: {path}")
    if args.check and changes:
        raise SystemExit("Edit .agents/skills or .codex/agents, then run python3 .github/ci/agent_mirrors.py")
    if not args.check:
        print(f"{len(changes)} changed, {len(expected(ROOT))} Claude Code copies in sync.")


if __name__ == "__main__":
    main()
