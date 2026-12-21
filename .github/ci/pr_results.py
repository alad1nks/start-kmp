"""Trusted workflow_run / closed handler. Use GitHub metadata, never a PR-provided number or URL."""

import json
import os
import subprocess
from pathlib import Path

import preview

MARKER = "<!-- ci-pr-results -->"


def github(path, *args):
    endpoint = f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    return subprocess.check_output(["gh", "api", endpoint, *args])


def comment(number, body):
    path = f"issues/{number}/comments"
    pages = json.loads(github(path, "--paginate", "--slurp"))
    for page in pages:
        for item in page:
            if item["user"]["login"] == "github-actions[bot]" and item["body"].startswith(MARKER):
                github(f"issues/comments/{item['id']}", "-X", "PATCH", "-f", "body=" + body)
                return
    github(path, "-X", "POST", "-f", "body=" + body)


def main(event):
    run = event.get("workflow_run")
    number = int(run["pull_requests"][0]["number"] if run else event["number"])
    repo_id = event["repository"]["id"]
    title = f"github-{repo_id}-pr-{number}"
    site = os.getenv("NETLIFY_SITE_ID")
    configured = site and os.getenv("NETLIFY_AUTH_TOKEN")

    def current_pr():
        return json.loads(github(f"pulls/{number}"))

    pr = current_pr()
    if pr["state"] == "closed":
        if configured:
            preview.cleanup(site, title)
        return
    if (not run or pr["head"]["repo"]["id"] != repo_id or pr["head"]["sha"] != run["head_sha"]
            or pr["head"]["ref"] != run["head_branch"] or pr["base"]["ref"] not in ("main", "master")
            or pr["user"]["login"] == "dependabot[bot]"):
        return

    run_id = int(run["id"])
    url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run_id}"
    results = json.loads(github(f"actions/runs/{run_id}/artifacts?per_page=100"))
    artifacts = {a["name"]: a for a in results["artifacts"] if not a["expired"]}
    links = [f"[Checks for {run['head_sha'][:7]}]({url})"]
    web = f"web-pr-{number}"
    for name, label in ((f"debug-apk-pr-{number}", "Debug APK"), ("screenshots", "Screenshot report"),
                        (web, "Web bundle")):
        if name in artifacts:
            links.append(f"[{label}]({url}/artifacts/{artifacts[name]['id']})")

    try:
        if configured and web in artifacts:
            links.insert(1, "Web preview unavailable")
            artifact = artifacts[web]
            if artifact["size_in_bytes"] > preview.LIMIT:
                raise ValueError("Oversized web artifact")
            files = preview.static_files(github(f"actions/artifacts/{artifact['id']}/zip"))
            deploy_id, address = preview.publish(site, title, files)
            links[1] = f"[Web preview]({address})"
            preview.cleanup(site, title, keep=deploy_id)
    finally:
        # Preserve links even on a failed screenshot check or hosting outage.
        latest = current_pr()
        if latest["state"] == "open" and latest["head"]["sha"] == run["head_sha"]:
            comment(number, MARKER + "\n" + " · ".join(links))


if __name__ == "__main__":
    main(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
