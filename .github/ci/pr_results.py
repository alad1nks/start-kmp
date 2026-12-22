"""Trusted workflow_run / closed handler. Use GitHub metadata, never a PR-provided number or URL."""

import json
import os
import re
import subprocess
from datetime import datetime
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


def elapsed(start, end):
    if not start or not end:
        return "—"

    def timestamp(value):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    seconds = int((timestamp(end) - timestamp(start)).total_seconds())
    if seconds < 0:
        return "—"
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes}m {seconds:02}s" if minutes else f"{seconds}s"


def status(value):
    return {"success": "✅ Passed", "failure": "❌ Failed", "cancelled": "⏹ Cancelled",
            "skipped": "⏭ Skipped", "timed_out": "⏱ Timed out", "neutral": "Neutral",
            "action_required": "Action required", "stale": "Stale", "in_progress": "In progress",
            "queued": "Queued"}.get(value, "Unknown")


def job_table(jobs, url):
    if not jobs:
        return "Job details unavailable. Open the checks run for logs."
    rows = ["| Job | Status | Duration |", "| --- | --- | ---: |"]
    for job in jobs[:100]:
        # Job display names can be controlled by the PR, including Markdown and mentions.
        name = re.sub(r"[^a-zA-Z0-9._ ()/-]", " ", job["name"][:80]).strip() or "Job"
        link = f"{url}/job/{int(job['id'])}"
        duration = elapsed(job.get("started_at"), job.get("completed_at"))
        result = status(job.get("conclusion") or job.get("status"))
        rows.append(f"| [`{name}`]({link}) | {result} | {duration} |")
    return "\n".join(rows)


def screenshot_details(repo):
    summary = json.loads(os.environ["ROBORAZZI_SUMMARY"])
    lines = ["### Roborazzi", " · ".join(f"**{summary[key]}** {key}" for key in
                                        ("total", "unchanged", "changed", "added", "recorded"))]
    failed = summary["changed"] + summary["added"]
    if failed:
        names = summary["failures"]
        if names:
            failures = ", ".join(f"`{name}`" for name in names)
            if failed > len(names):
                failures += f" and {failed - len(names)} more"
            lines.append(failures)
        gallery = os.getenv("GALLERY_ID")
        if gallery:
            url = f"{repo}/actions/runs/{int(os.environ['GITHUB_RUN_ID'])}/artifacts/{int(gallery)}"
            lines.append(f"[Download Before / After / Diff]({url}) · Sign in and open "
                         "`comparison.html` offline (up to 50 failures).")
        else:
            lines.append("Comparison unavailable. Check the original screenshot report.")
    return "\n\n".join(lines)


def results_body(run, repo, url, jobs, links, screenshots):
    sha = run["head_sha"]
    duration = elapsed(run.get("run_started_at"), run.get("updated_at"))
    sections = [MARKER + "\n## PR checks · " + status(run["conclusion"]),
                f"[`{sha[:8]}`]({repo}/commit/{sha}) · [Run #{run['id']}]({url}) · {duration}",
                job_table(jobs, url)]
    if links:
        sections.append(" · ".join(links))
    if screenshots or os.getenv("ROBORAZZI_SUMMARY") or any(job["name"] == "screenshots" for job in jobs):
        try:
            sections.append(screenshot_details(repo))
        except (ValueError, KeyError, TypeError):
            sections.append("### Roborazzi\n\nSummary unavailable. See the screenshots job for details.")
    return "\n\n".join(sections)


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
    repo = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
    url = f"{repo}/actions/runs/{run_id}"
    try:
        jobs = json.loads(github(f"actions/runs/{run_id}/jobs?filter=latest&per_page=100"))["jobs"]
    except (subprocess.CalledProcessError, ValueError, KeyError):
        jobs = []
    try:
        results = json.loads(github(f"actions/runs/{run_id}/artifacts?per_page=100"))
        artifacts = {a["name"]: a for a in results["artifacts"] if not a["expired"]}
    except (subprocess.CalledProcessError, ValueError, KeyError):
        artifacts = {}
    links = []
    web = f"web-pr-{number}"
    for name, label in ((f"debug-apk-pr-{number}", "Debug APK"), ("screenshots", "Screenshot report"),
                        (web, "Web bundle")):
        if name in artifacts:
            links.append(f"[{label}]({url}/artifacts/{artifacts[name]['id']})")

    try:
        if configured and web in artifacts:
            links.insert(0, "Web preview unavailable")
            artifact = artifacts[web]
            if artifact["size_in_bytes"] > preview.LIMIT:
                raise ValueError("Oversized web artifact")
            files = preview.static_files(github(f"actions/artifacts/{artifact['id']}/zip"))
            deploy_id, address = preview.publish(site, title, files)
            links[0] = f"[Web preview]({address})"
            preview.cleanup(site, title, keep=deploy_id)
    finally:
        # Preserve links even on a failed screenshot check or hosting outage.
        latest = current_pr()
        if latest["state"] == "open" and latest["head"]["sha"] == run["head_sha"]:
            comment(number, results_body(run, repo, url, jobs, links, "screenshots" in artifacts))


if __name__ == "__main__":
    main(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
