"""Publish static files to a dedicated Netlify preview site. Never unpack PR files to disk."""

import hashlib
import io
import json
import os
import re
import stat
import time
import zipfile
from http.client import HTTPSConnection

LIMIT = 64 * 1024 * 1024


def static_files(data):
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 500 or sum(entry.file_size for entry in entries) > LIMIT:
            raise ValueError("Oversized web distribution")
        for entry in entries:
            if entry.is_dir():
                continue
            name = entry.filename
            if (not re.fullmatch(r"(?:[\w-][\w.-]*/)*[\w-][\w.-]*\.(?:html|css|js|mjs|wasm|cvr|png|svg|woff2?)",
                                 name, re.ASCII) or name in files or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError("Unexpected web artifact entry")
            files[name] = archive.read(entry)
    if not all(files.get(name) for name in ("index.html", "webApp.js", "styles.css")):
        raise ValueError("Incomplete web distribution")
    return files


def api(method, path, body=None):
    headers = {"Authorization": "Bearer " + os.environ["NETLIFY_AUTH_TOKEN"]}
    if isinstance(body, dict):
        headers["Content-Type"] = "application/json"
        body = json.dumps(body)
    elif body is not None:
        headers["Content-Type"] = "application/octet-stream"
    connection = HTTPSConnection("api.netlify.com", timeout=45)
    try:
        connection.request(method, "/api/v1/" + path, body, headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Netlify {method} failed (HTTP {response.status})")
        if method in ("GET", "POST"):
            return json.load(response)
    finally:
        connection.close()


def publish(site, title, files):
    digests = {"/" + name: hashlib.sha1(data).hexdigest() for name, data in files.items()}
    deploy = api("POST", f"sites/{site}/deploys?title={title}", {"draft": True, "files": digests})
    path = "deploys/" + deploy["id"]
    required = set(deploy.get("required") or [])
    for name, digest in digests.items():
        if digest in required:
            api("PUT", path + "/files" + name, files[name[1:]])
            required.remove(digest)
    for _ in range(60):
        deploy = api("GET", path)
        if deploy["state"] == "ready":
            url = deploy["deploy_ssl_url"]
            if not deploy["draft"] or not re.fullmatch(r"https://[a-z0-9-]+\.netlify\.app/?", url):
                raise ValueError("Unexpected preview URL or deployment type")
            return deploy["id"], url
        if deploy["state"] == "error":
            raise RuntimeError("Netlify failed to process the preview")
        time.sleep(2)
    raise TimeoutError("Netlify preview did not become ready")


def cleanup(site, title, keep=None):
    # Collect before deleting so pagination cannot skip older drafts.
    page = 1
    obsolete = []
    while True:
        batch = api("GET", f"sites/{site}/deploys?per_page=100&page={page}")
        obsolete.extend(d["id"] for d in batch if d.get("draft") and d.get("title") == title and d["id"] != keep)
        if len(batch) < 100:
            break
        page += 1
    for deploy_id in obsolete:
        api("DELETE", f"sites/{site}/deploys/{deploy_id}")
