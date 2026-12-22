"""List the PR checks that may be skipped. An empty list means run everything."""

import json
import os
import re
import subprocess
import sys

PLATFORM_JOBS = {
    "android": {"build-android"},
    "ios": {"build-ios"},
    "desktop": {"build-jvm"},
    "web": {"build-js", "test-js"},
}
BUILD_INPUTS = {"gradle", "gradlew", "gradlew.bat", "gradle.properties", "gradle.lockfile", "buildSrc", ".github"}
BUILD_SUFFIXES = (".gradle", ".gradle.kts", ".gradle.dcl", ".versions.toml")
DOC_SUFFIXES = (".md", ".rst", ".txt", ".png", ".jpg", ".svg")


def skipped_jobs(paths, platforms):
    if not paths or not platforms:
        return []
    roots = {platform + "App": PLATFORM_JOBS[platform] for platform in platforms}
    affected = set()
    for path in paths:
        root, _, relative = path.partition("/")
        if path.endswith(BUILD_SUFFIXES) or BUILD_INPUTS.intersection(path.split("/")):
            return []
        if ("/" not in path and path.endswith(".md")) or (root == "docs" and path.endswith(DOC_SUFFIXES)):
            continue
        if root not in roots or not relative:
            return []
        affected.update(roots[root])

    skip = set().union(*roots.values()) - affected
    if not affected:
        skip.add("lint")
        if "desktop" in platforms:
            skip.update(("unit-tests", "screenshots"))
    return sorted(skip)


def changed_paths(base, head):
    if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (base, head)):
        return []
    try:
        bases = subprocess.check_output(["git", "merge-base", "--all", base, head]).splitlines()
        if len(bases) != 1:
            return []
        # A move must affect both paths, even when crossing a platform or docs boundary.
        diff = subprocess.check_output([
            "git", "diff", "--name-only", "--no-renames", "--ignore-submodules=none", "-z", bases[0], head, "--",
        ])
    except (OSError, subprocess.CalledProcessError):
        return []
    if not diff.endswith(b"\0"):
        return []
    return [os.fsdecode(path) for path in diff[:-1].split(b"\0")]


if __name__ == "__main__":
    paths = changed_paths(os.getenv("BASE_SHA", ""), os.getenv("HEAD_SHA", ""))
    skip = skipped_jobs(paths, sys.argv[1:])
    print("Allowed skips:", ", ".join(skip) or "none")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print("skip=" + json.dumps(skip), file=output)
