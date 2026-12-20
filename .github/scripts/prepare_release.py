"""Prepare one release branch/commit from origin/main; the workflow pushes and dispatches it."""

import os
from pathlib import Path
import re
import subprocess
import sys


ANDROID = "androidApp/build.gradle.kts"
IOS = "iosApp/Configuration/Config.xcconfig"
VERSION = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
VERSION_NAME = r'(?m)^(\s*versionName\s*=\s*")([^"\r\n]+)("[ \t]*)$'
VERSION_CODE = r"(?m)^(\s*versionCode\s*=\s*)([0-9]+)([ \t]*)$"
MARKETING_VERSION = r"(?m)^(MARKETING_VERSION[ \t]*=[ \t]*)([^\s]+)([ \t]*)$"


def git(*args, strip=True):
    output = subprocess.check_output(["git", *args], text=True, encoding="utf-8")
    return output.strip() if strip else output


def value(text, pattern):
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one version setting matching {pattern}")
    return matches[0][2]


def version_tuple(version):
    if not re.fullmatch(VERSION, version):
        raise ValueError(f"Expected a numeric major.minor version, got {version!r}")
    return tuple(map(int, version.split(".")))


def replace(text, pattern, replacement):
    value(text, pattern)
    return re.sub(pattern, lambda match: match[1] + str(replacement) + match[3], text)


def prepare(run_id):
    prefix = "refs/remotes/origin/release-mobile/"
    prefixes = [prefix, "refs/remotes/origin/release/"]
    if not run_id.isdecimal():
        raise ValueError("GITHUB_RUN_ID must be numeric")
    if git("status", "--porcelain"):
        raise ValueError("The checkout must be clean")
    refs = git("for-each-ref", "--format=%(refname)", *prefixes).splitlines()
    releases = sorted(
        (version_tuple(ref.removeprefix(ref_prefix)), ref)
        for ref in refs for ref_prefix in prefixes
        if re.fullmatch(re.escape(ref_prefix) + VERSION, ref)
    )
    marker = f"Release-Workflow-Run: {run_id}"
    # A retry after a successful push must reuse that branch, rather than allocate another version.
    for version, ref in releases:
        if not ref.startswith(prefix):
            continue
        previous = git("log", "-1", "--format=%H", f"--grep=^{marker}$", ref)
        if previous:
            if previous != git("rev-parse", ref):
                raise ValueError(f"{ref} advanced after creation; run Release mobile manually on that branch")
            return ref.removeprefix("refs/remotes/origin/"), ".".join(map(str, version)), False

    android = git("show", f"origin/main:{ANDROID}", strip=False)
    ios = git("show", f"origin/main:{IOS}", strip=False)
    main_version = max(version_tuple(value(android, VERSION_NAME)), version_tuple(value(ios, MARKETING_VERSION)))
    next_version = main_version
    code = int(value(android, VERSION_CODE))
    if releases:
        major, minor = releases[-1][0]
        next_version = (major, minor + 1)
        if next_version < main_version:
            raise ValueError("Next release version would be below main; reconcile release branches and main first")
        for _, ref in releases:
            code = max(code, int(value(git("show", f"{ref}:{ANDROID}"), VERSION_CODE)))
        code += 1
    version = ".".join(map(str, next_version))
    if code > 2100000000:
        raise ValueError("Android versionCode exceeds the Google Play limit")
    branch = f"release-mobile/{version}"
    git("switch", "--create", branch, "origin/main")
    if releases:
        updated_android = replace(replace(android, VERSION_NAME, version), VERSION_CODE, code)
        updated_ios = replace(ios, MARKETING_VERSION, version)
        Path(ANDROID).write_text(updated_android, encoding="utf-8")
        Path(IOS).write_text(updated_ios, encoding="utf-8")
        git("add", "--", ANDROID, IOS)
    # The first release keeps main's files unchanged but still needs a run marker for retries.
    git(
        "-c", "user.name=github-actions[bot]",
        "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "--allow-empty", "-m", f"chore: prepare mobile release {version}", "-m", marker,
    )
    return branch, version, True


def main():
    branch, version, created = prepare(os.environ["GITHUB_RUN_ID"])
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"branch={branch}\nversion={version}\ncreated={str(created).lower()}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write(f"## Release mobile {version}\n\nBranch: `{branch}`. "
                      f"{'Prepared from main' if created else 'Reused from this run'}.\n\n"
                      "If push succeeds but dispatch fails, re-run this workflow run to reuse the branch.\n")
    print(f"{'Prepared' if created else 'Reusing'} {branch}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"::error::{error}")
