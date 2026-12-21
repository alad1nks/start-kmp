"""Exercise the trusted handler offline, including failure and cleanup paths."""

import io
import json
import os
import sys
import unittest
import zipfile
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github/ci"))
import pr_results
import preview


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


@patch.dict(os.environ, GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY="org/repo",
            NETLIFY_SITE_ID="site", NETLIFY_AUTH_TOKEN="test")
class ResultsTest(unittest.TestCase):
    def setUp(self):
        run = {"id": 42, "pull_requests": [{"number": 7}], "head_sha": "abc", "head_branch": "feature"}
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
        github.side_effect = [pr, files, bundle(), pr, "[]", None, pr, files, pr, json.dumps(comments), None]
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
        github.side_effect = [pr, files, bundle(), pr, "[]", None]
        with self.assertRaises(TimeoutError):
            pr_results.main(self.event)
        body = github.call_args.args[-1]
        self.assertIn("Web preview unavailable", body)
        self.assertIn("Screenshot report", body)
        self.assertNotIn("Debug APK", body)
