"""Copy the agent skills and roles to the folders Claude Code reads. Requires Python 3.9+.

Edit the sources in .agents/skills and .codex/agents, then run this file. --check only reports.
Each copied skill and role names its source in a comment. A skill brings the files next to it along.
Everything else under .claude is yours: this tool neither changes nor reports it.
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
NOTE = "<!-- Copy of {}. Edit that file, then run python3 .github/ci/agent_mirrors.py. -->\n"
COPY = re.compile(r"---\n.*?\n---\n\n" + re.escape(NOTE).replace(r"\{\}", r"\S+"), re.S)


def read_role(path, text):
    """Return the name, description and instructions of the .codex/agents role at path."""
    role, name = ROLE.fullmatch(text), PurePosixPath(path).stem
    if not role or role[1] != name:
        raise ValueError(f'{path}: expected name = "{name}", description and developer_instructions in this order, '
                         "without comments or other keys")
    if re.search(r":(?:\s|$)|\s#|^[\W\d_]", role[2]):
        raise ValueError(f"{path}: start the description with a letter and leave out colons and # before a space")
    return role.groups()


def plain(data):
    """Drop the CRLF line endings that Git on Windows may check out."""
    return data.replace(b"\r\n", b"\n")


def copies(sources):
    """Map each Claude Code copy to its bytes. Sources map paths to bytes, and only skills and roles count."""
    files = {}
    for path, data in sorted(sources.items()):
        if re.fullmatch(r"\.agents/skills/[^/]+/SKILL\.md", path):
            # Same depth as the source, so relative links keep working without a rewrite.
            skill = re.fullmatch(r"(---\n.*?\n---\n)(.*)", plain(data).decode("utf-8"), re.S)
            if not skill:
                raise ValueError(f"{path}: expected YAML front matter between two --- lines")
            files[path.replace(".agents", ".claude", 1)] = f"{skill[1]}\n{NOTE.format(path)}{skill[2]}".encode()
        elif re.match(r"\.agents/skills/[^/]+/", path):
            files[path.replace(".agents", ".claude", 1)] = data
        elif re.fullmatch(r"\.codex/agents/[^/]+\.toml", path):
            name, description, instructions = read_role(path, plain(data).decode("utf-8"))
            if name not in ROLE_TOOLS:
                raise ValueError(f"Choose the Claude Code tools of the {name} role in ROLE_TOOLS")
            header = f"---\nname: {name}\ndescription: {description}\ntools: {ROLE_TOOLS[name]}\n---\n\n"
            files[f".claude/agents/{name}.md"] = f"{header}{NOTE.format(path)}\n{instructions}".encode()
    return files


def expected(root):
    """Map each Claude Code copy under root to the bytes its source implies. A tree without skills has none."""
    found = [*root.glob(".agents/skills/*/**/*"), *root.glob(".codex/agents/*.toml")]
    sources = {path.relative_to(root).as_posix(): path for path in found if path.is_file()}
    # Skip what editors, file managers and Python leave behind.
    return copies({path: source.read_bytes() for path, source in sources.items()
                   if not re.search(r"/(?:\.|__pycache__/)", path)})


def is_copy(path):
    """Tell a skill or role that this tool wrote from one that belongs to the user."""
    linked = path.is_symlink() or path.parent.is_symlink()
    return not linked and path.is_file() and bool(COPY.match(plain(path.read_bytes()).decode("utf-8", "replace")))


def differences(root):
    """List (path, state, data) for copies that are missing, outdated or left without a source."""
    root = Path(root)
    files = expected(root)
    found = []
    for path, data in files.items():
        target = root / path
        if not target.exists() and not target.is_symlink():
            found.append((path, "missing", data))
        elif re.fullmatch(r"\.claude/(?:agents/[^/]+|skills/[^/]+/SKILL)\.md", path) and not is_copy(target):
            raise ValueError(f"{path} does not name its source. Rename it if it is yours, or delete it if it is an old copy")
        elif plain(target.read_bytes()) != plain(data):
            found.append((path, "outdated", data))
    for target in sorted([*root.glob(".claude/skills/*/SKILL.md"), *root.glob(".claude/agents/*.md")]):
        path = target.relative_to(root).as_posix()
        if path not in files and is_copy(target):
            found.append((path, "stale", None))
    return found


def sync(root):
    """Write the copies under root, remove stale ones and return what changed."""
    root = Path(root)
    changes = differences(root)
    for path, _, data in changes:
        target = root / path
        if data is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            continue
        target.unlink()
        # Leave no empty folder behind, also when the last skill goes.
        for folder in target.parents:
            if folder.name == ".claude" or any(folder.iterdir()):
                break
            folder.rmdir()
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
