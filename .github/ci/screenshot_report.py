"""Build a script-free comparison from untrusted Roborazzi data in a read-only job."""

import base64
import io
import json
import os
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

from pr_results import github

LIMIT = 64 * 1024 * 1024
SUMMARY = "build/test-results/roborazzi/jvm/results-summary.json"
IMAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\.png")
HEADER = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Roborazzi comparisons</title>
<style>
body { font: 16px system-ui; color: #172433; background: #f5f7fa; margin: 3vw }
section { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem }
figure { margin: 0; padding: 1rem; background: white; border-radius: .6rem; overflow: auto }
figure:last-child { grid-column: 1 / -1 }
figcaption { font-weight: bold; margin-bottom: .8rem }
img { display: block; max-width: 100%; margin: auto }
input:checked ~ section img { max-width: none }
h2 { overflow-wrap: anywhere; margin-top: 2rem }
@media (max-width: 600px) { section { display: block } }
</style>
<body><h1>Roborazzi comparisons</h1>
<input type="checkbox" id="zoom"> <label for="zoom">Show at original size</label>
"""


def image_index(archive):
    entries = archive.infolist()
    if len(entries) > 2000 or sum(e.file_size for e in entries) > LIMIT:
        raise ValueError("Oversized report")
    images = {}
    seen = set()
    for entry in entries:
        path = PurePosixPath(entry.filename)
        if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                or entry.orig_filename != entry.filename or stat.S_ISLNK(entry.external_attr >> 16)
                or path in seen or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise ValueError("Unsafe ZIP entry")
        seen.add(path)
        if (entry.filename.startswith(("src/jvmTest/screenshots/", "build/outputs/roborazzi/"))
                and IMAGE.fullmatch(path.name)):
            if path.name in images:
                raise ValueError("Ambiguous image")
            images[path.name] = entry
    return images


def comparison(archive, images, results):
    names = []
    sections = []
    remaining = LIMIT
    for result in results:
        kind = result["type"]
        if kind not in ("changed", "added"):
            continue
        # Runner paths are never used as filesystem paths or URLs.
        golden = PurePosixPath(result["golden_file_path"]).name
        if not IMAGE.fullmatch(golden):
            continue
        names.append(golden)
        sections.append(f"<h2>{golden} · {kind}</h2><section>")
        for label, key in (("Before", "golden"), ("After", "actual"), ("Diff", "compare")):
            name = PurePosixPath(result.get(key + "_file_path") or "").name
            entry = images.get(name)
            content = "Unavailable"
            if label == "Before" and kind == "added":
                content = "No reference"
            elif entry and entry.file_size <= remaining:
                remaining -= entry.file_size
                png = archive.read(entry)
                if png.startswith(b"\x89PNG\r\n\x1a\n"):
                    encoded = base64.b64encode(png).decode("ascii")
                    content = f'<img alt="{label}" loading="lazy" src="data:image/png;base64,{encoded}">'
            sections.append(f"<figure><figcaption>{label}</figcaption>{content}</figure>")
        sections.append("</section>")
        if len(names) == 50:
            break
    html = HEADER + "".join(sections) + "</body></html>" if sections else None
    return names[:10], html


def read_report(data):
    if len(data) > LIMIT:
        raise ValueError("Oversized screenshot ZIP")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        images = image_index(archive)
        if archive.getinfo(SUMMARY).file_size > 1024 * 1024:
            raise ValueError("Oversized summary")
        document = json.loads(archive.read(SUMMARY))
        summary = document["summary"]
        counts = {key: summary.get(key, 0) for key in ("unchanged", "changed", "added", "recorded")}
        total = summary["total"]
        if (any(type(n) is not int or not 0 <= n <= 100000 for n in counts.values())
                or type(total) is not int or sum(counts.values()) != total):
            raise ValueError("Invalid summary")

        names, html = comparison(archive, images, document.get("results", []))
        return dict(counts, total=total, failures=names), html


def main():
    run_id = int(os.environ["CHECKS_RUN_ID"])
    response = json.loads(github(f"actions/runs/{run_id}/artifacts?name=screenshots"))
    for artifact in response["artifacts"]:
        if artifact["name"] != "screenshots" or artifact["expired"]:
            continue
        if artifact["size_in_bytes"] > LIMIT:
            raise ValueError("Oversized screenshot ZIP")
        data = github(f"actions/artifacts/{int(artifact['id'])}/zip")
        counts, gallery = read_report(data)
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("summary=" + json.dumps(counts), file=output)
            if gallery:
                Path("comparison.html").write_text(gallery, encoding="utf-8")
                print("gallery=true", file=output)
        break


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never log PR-provided names, paths, or exception messages.
        print("::warning::Could not read the screenshot report. Check the original Actions artifact.")
