"""Exercise the trusted handler offline, including failure and cleanup paths."""

import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github/ci"))
import pr_results
import preview
import screenshot_report


def bundle(extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name in ["index.html", "webApp.js", "styles.css", "composeResources/demo/values/a.cvr", "a.wasm"]:
            archive.writestr(name, name)
        if extra:
            archive.writestr(extra, "unexpected")
    return data.getvalue()


class PreviewTest(unittest.TestCase):
    def test_only_static_files(self):
        self.assertIn("a.wasm", preview.static_files(bundle()))
        link = zipfile.ZipInfo("link.js")
        link.external_attr = 0o120777 << 16
        for entry in ("../escape.js", "/absolute.css", "_redirects", ".github/actions.js", "run.py", link):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                preview.static_files(bundle(entry))
        with patch.object(preview, "LIMIT", 1), self.assertRaises(ValueError):
            preview.static_files(bundle())

    @patch.object(preview, "api")
    def test_draft_upload_and_scoped_cleanup(self, api):
        url = "https://new--example.netlify.app"
        api.side_effect = [
            {"id": "new", "required": ["a9993e364706816aba3e25717850c26c9cd0d89d"]},
            None,
            {"state": "ready", "id": "new", "deploy_ssl_url": url, "draft": True},
            [{"title": "pr-1", "draft": True, "id": "new"},
             {"title": "pr-1", "draft": False, "id": "live"},
             {"title": "pr-10", "draft": True, "id": "other"},
             {"title": "pr-1", "draft": True, "id": "old"}],
            None,
        ]
        self.assertEqual(preview.publish("site", "pr-1", {"a.js": b"abc"}), ("new", url))
        self.assertTrue(api.call_args_list[0].args[2]["draft"])
        api.assert_any_call("PUT", "deploys/new/files/a.js", b"abc")
        preview.cleanup("site", "pr-1", keep="new")
        self.assertEqual(api.call_args_list[-1], call("DELETE", "sites/site/deploys/old"))


class ScreenshotReportTest(unittest.TestCase):
    def setUp(self):
        self.summary = {"total": 3, "changed": 1, "added": 1, "unchanged": 1, "recorded": 0}
        self.changed = {"type": "changed", "golden_file_path": "/runner/shared/src/jvmTest/screenshots/home.png",
                        "actual_file_path": "/runner/shared/build/outputs/roborazzi/home_actual.png",
                        "compare_file_path": "build/outputs/roborazzi/home_compare.png"}
        self.results = [self.changed, {"type": "added", "golden_file_path": "new.png",
                                       "actual_file_path": "new_actual.png"}, {"type": "unchanged"}]

    def archive(self, extra=None):
        data = io.BytesIO()
        png = next((Path(__file__).resolve().parents[1] / "shared/src/jvmTest/screenshots").glob("*.png")).read_bytes()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(screenshot_report.SUMMARY, json.dumps({"summary": self.summary, "results": self.results}))
            archive.writestr("src/jvmTest/screenshots/home.png", png)
            for name in ("home_actual", "home_compare", "new_actual"):
                archive.writestr(f"build/outputs/roborazzi/{name}.png", png)
            archive.writestr("build/reports/roborazzi/index.html", "<script>unsafe()</script>")
            if extra:
                archive.writestr(extra, "unsafe")
        return data.getvalue()

    def test_gallery_and_counts(self):
        counts, html = screenshot_report.read_report(self.archive())
        self.assertEqual(counts, dict(self.summary, failures=["home.png", "new.png"]))
        for text in ("Before", "After", "Diff", "No reference", "Unavailable", "default-src 'none'"):
            self.assertIn(text, html)
        self.assertEqual(html.count("data:image/png;base64,"), 4)
        for text in ("<script", "unsafe()", "/runner", "https:", "unchanged"):
            self.assertNotIn(text, html)

    def test_no_gallery_on_success(self):
        self.summary = {"total": 1, "unchanged": 1}
        self.results = [{"type": "unchanged"}]
        counts, html = screenshot_report.read_report(self.archive())
        self.assertEqual(counts["changed"], 0)
        self.assertIsNone(html)

    def test_unsafe_input(self):
        link = zipfile.ZipInfo("link.png")
        link.external_attr = 0o120777 << 16
        for extra in ("../escape", "/absolute", "build/outputs/roborazzi/home.png", link):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                screenshot_report.read_report(self.archive(extra))
        with patch.object(screenshot_report, "LIMIT", 1), self.assertRaises(ValueError):
            screenshot_report.read_report(self.archive())
        self.changed["golden_file_path"] = "x<script>@team\nkey=value.png"
        counts, html = screenshot_report.read_report(self.archive())
        self.assertEqual(counts["failures"], ["new.png"])
        self.assertNotIn("<script", html)
        self.summary["added"] = "1\nkey=value"
        with self.assertRaises(ValueError):
            screenshot_report.read_report(self.archive())

    @patch.dict(os.environ, CHECKS_RUN_ID="42")
    @patch.object(screenshot_report, "github")
    def test_output_for_current_run_only(self, github):
        files = json.dumps({"artifacts": [
            {"id": 5, "name": "screenshots", "expired": True},
            {"id": 6, "name": "screenshots", "expired": False, "size_in_bytes": 1000},
        ]})
        github.side_effect = [files, self.archive()]
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, GITHUB_OUTPUT=temp + "/output"):
            with patch.object(Path, "write_text") as write:
                screenshot_report.main()
            self.assertIn("home.png", write.call_args.args[0])
            summary, flag = Path(temp, "output").read_text().splitlines()
            self.assertEqual(json.loads(summary.removeprefix("summary="))["changed"], 1)
            self.assertEqual(flag, "gallery=true")
        self.assertEqual(github.call_args_list, [call("actions/runs/42/artifacts?name=screenshots"),
                                                call("actions/artifacts/6/zip")])


@patch.dict(os.environ, ROBORAZZI_SUMMARY="", GALLERY_ID="", GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY="org/repo",
            NETLIFY_SITE_ID="site", NETLIFY_AUTH_TOKEN="test")
class ResultsTest(unittest.TestCase):
    def setUp(self):
        run = {"id": 42, "pull_requests": [{"number": 7}], "head_sha": "abc", "head_branch": "feature"}
        run.update(conclusion="failure", run_started_at="2026-01-01T11:00:00Z", updated_at="2026-01-01T11:02:03Z")
        self.jobs = json.dumps({"jobs": [
            {"id": 21, "name": "screenshots", "conclusion": "failure",
             "started_at": "2026-01-01T11:00:00Z", "completed_at": "2026-01-01T11:01:07Z"},
            {"id": 22, "name": "lint", "conclusion": "skipped"},
            {"id": 23, "name": "@team | <script>\n![](https://bad)", "conclusion": "success"},
        ]})
        self.event = {"repository": {"id": 3}, "workflow_run": run}
        self.pr = {"state": "open", "head": {"repo": {"id": 3}, "ref": "feature", "sha": "abc"},
                   "base": {"ref": "main"}, "user": {"login": "dev"}}

    @patch.object(pr_results, "github")
    def test_skip_stale_fork_and_bot(self, github):
        for key, value in (("sha", "old"), ("repo", {"id": 2}), ("ref", "other")):
            github.return_value = json.dumps(dict(self.pr, head=dict(self.pr["head"], **{key: value})))
            pr_results.main(self.event)
        github.return_value = json.dumps(dict(self.pr, user={"login": "dependabot[bot]"}))
        pr_results.main(self.event)
        self.assertEqual(github.call_args_list, [call("pulls/7")] * 4)

    @patch.object(preview, "cleanup")
    @patch.object(pr_results, "github")
    def test_closed_and_late_completion(self, github, cleanup):
        github.return_value = json.dumps({"state": "closed"})
        for event in ({"number": 7, "repository": {"id": 3}}, self.event):
            pr_results.main(event)
        self.assertEqual(cleanup.call_args_list, [call("site", "github-3-pr-7")] * 2)

    @patch.object(preview, "cleanup")
    @patch.object(preview, "publish")
    @patch.object(pr_results, "github")
    def test_create_then_update_only_own_comment(self, github, publish, cleanup):
        pr = json.dumps(self.pr)
        files = json.dumps({"artifacts": [
            {"id": i, "name": name, "expired": False, "size_in_bytes": 1000}
            for i, name in enumerate(("debug-apk-pr-7", "screenshots", "web-pr-7"), 1)
        ]})
        publish.return_value = ("id", "https://new--demo.netlify.app")
        comments = [[{"user": {"login": user}, "id": index, "body": pr_results.MARKER}]
                    for index, user in enumerate(("dev", "github-actions[bot]"))]
        github.side_effect = [pr, self.jobs, files, bundle(), pr, "[]", None,
                              pr, self.jobs, files, pr, json.dumps(comments), None]
        pr_results.main(self.event)
        github.assert_any_call("actions/artifacts/3/zip")
        cleanup.assert_called_once_with("site", "github-3-pr-7", keep="id")
        create = github.call_args.args
        self.assertEqual(create[:3], ("issues/7/comments", "-X", "POST"))
        self.assertIn("https://new--demo.netlify.app", create[-1])
        self.assertIn("actions/runs/42/artifacts/1", create[-1])
        self.assertIn("actions/runs/42/artifacts/2", create[-1])
        with patch.dict(os.environ, NETLIFY_AUTH_TOKEN=""):
            pr_results.main(self.event)
        update = github.call_args.args
        self.assertEqual(update[:3], ("issues/comments/1", "-X", "PATCH"))
        self.assertNotIn("Web preview", update[-1])
        self.assertIn("Web bundle", update[-1])
        publish.assert_called_once()

    @patch.object(preview, "publish", side_effect=TimeoutError)
    @patch.object(pr_results, "github")
    def test_hosting_failure_keeps_available_links(self, github, publish):
        pr = json.dumps(self.pr)
        files = json.dumps({"artifacts": [
            {"id": 8, "name": "web-pr-7", "expired": False, "size_in_bytes": 1000},
            {"id": 9, "name": "screenshots", "expired": False},
            {"id": 10, "name": "debug-apk-pr-7", "expired": True},
        ]})
        github.side_effect = [pr, self.jobs, files, bundle(), pr, "[]", None]
        with self.assertRaises(TimeoutError):
            pr_results.main(self.event)
        body = github.call_args.args[-1]
        self.assertIn("Web preview unavailable", body)
        self.assertIn("Screenshot report", body)
        self.assertIn("Summary unavailable", body)
        self.assertNotIn("Debug APK", body)

    @patch.dict(os.environ, GITHUB_RUN_ID="88", GALLERY_ID="101", ROBORAZZI_SUMMARY=json.dumps(
        {"total": 3, "unchanged": 1, "changed": 1, "added": 1, "recorded": 0, "failures": ["home.png", "new.png"]}))
    @patch.object(pr_results, "github")
    def test_failure_comment_and_protected_comparison(self, github):
        pr = json.dumps(self.pr)
        files = json.dumps({"artifacts": [{"id": 9, "name": "screenshots", "expired": False}]})
        github.side_effect = [pr, self.jobs, files, pr, "[]", None]
        pr_results.main(self.event)
        github.assert_any_call("actions/runs/42/jobs?filter=latest&per_page=100")
        body = github.call_args.args[-1]
        for text in (pr_results.MARKER, "❌ Failed", "/commit/abc", "2m 03s", "| Job | Status | Duration |",
                     "/actions/runs/42/job/21", "1m 07s", "Skipped | —", "✅ Passed", "Roborazzi",
                     "**1** changed", "**1** added", "home.png", "new.png", "Before / After / Diff",
                     "/actions/runs/88/artifacts/101", "comparison.html", "/actions/runs/42/artifacts/9"):
            self.assertIn(text, body)
        for text in ("@team", "<script>", "](https://bad", "![", "netlify.app"):
            self.assertNotIn(text, body)

    @patch.object(pr_results, "github")
    def test_changed_head_during_processing(self, github):
        updated = dict(self.pr, head=dict(self.pr["head"], sha="def"))
        github.side_effect = [json.dumps(self.pr), self.jobs, '{"artifacts":[]}', json.dumps(updated)]
        pr_results.main(self.event)
        self.assertEqual(github.call_args, call("pulls/7"))

    @patch.object(pr_results, "github")
    def test_missing_optional_data(self, github):
        pr = json.dumps(self.pr)
        github.side_effect = [pr, "invalid", '{"artifacts":[]}', pr, "[]", None]
        pr_results.main(self.event)
        body = github.call_args.args[-1]
        self.assertIn("Job details unavailable", body)
        self.assertIn("/actions/runs/42", body)
        self.assertNotIn("Roborazzi", body)

    @patch.dict(os.environ, ROBORAZZI_SUMMARY=json.dumps(
        {"total": 1, "unchanged": 0, "changed": 1, "added": 0, "recorded": 0, "failures": ["home.png"]}))
    @patch.object(pr_results, "github")
    def test_artifact_listing_and_gallery_unavailable(self, github):
        pr = json.dumps(self.pr)
        github.side_effect = [pr, self.jobs, "invalid", pr, "[]", None]
        pr_results.main(self.event)
        body = github.call_args.args[-1]
        self.assertIn("Comparison unavailable", body)
        self.assertIn("home.png", body)
        self.assertIn("/job/21", body)
        self.assertNotIn("/artifacts/", body)

    def test_success_without_screenshot_job(self):
        run = dict(self.event["workflow_run"], conclusion="success")
        body = pr_results.results_body(run, "repo", "url", [{"name": "lint", "id": 8, "conclusion": "success"}],
                                       [], False)
        self.assertIn("PR checks · ✅ Passed", body)
        self.assertNotIn("Roborazzi", body)
