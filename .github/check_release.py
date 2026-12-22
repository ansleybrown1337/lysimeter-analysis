"""Check release identity and restrict both distribution archives to software."""

from email import message_from_bytes
from email.policy import default
from email.utils import getaddresses
import os
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile

import yaml


def check(condition, message):
    if not condition:
        raise SystemExit(message)


dist = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
wheel, = dist.glob("*.whl")
source, = dist.glob("*.tar.gz")
citation = yaml.safe_load(Path("CITATION.cff").read_text(encoding="utf-8"))
version = citation["version"]
if os.environ.get("GITHUB_EVENT_NAME") == "release":
    check(os.environ["GITHUB_REF_NAME"] == f"v{version}", "Release tag must match CITATION.cff")

license_text = Path("LICENSE.md").read_text(encoding="utf-8")
authors = [f"{a['given-names']} {a['family-names']}" for a in citation["authors"]]


def check_identity(metadata, license_bytes):
    info = message_from_bytes(metadata, policy=default)
    check(info["Name"] == "lysimeter-analysis" and info["Version"] == version, "Version or name mismatch")
    check(info["License-Expression"] == citation["license"] == "GPL-2.0-only", "License mismatch")
    check(license_bytes.decode().splitlines() == license_text.splitlines(), "License text mismatch")
    check([name for name, _ in getaddresses(info.get_all("Author-email", []))] == authors, "Author mismatch")


modules = {p.name for p in Path("code/lysimeter_analysis").glob("*.py")}
app = {"__init__.py", "lysimeter_app.py"}
base = f"lysimeter_analysis-{version}"
info = f"{base}.dist-info"
with ZipFile(wheel) as archive:
    allowed = {f"lysimeter_analysis/{m}" for m in modules} | {f"lysimeter_analysis_app/{m}" for m in app}
    allowed |= {f"{info}/{f}" for f in ("METADATA", "WHEEL", "RECORD", "entry_points.txt",
                                        "top_level.txt", "licenses/LICENSE.md")}
    check(set(archive.namelist()) == allowed, "Unexpected or missing wheel contents")
    check_identity(archive.read(f"{info}/METADATA"), archive.read(f"{info}/licenses/LICENSE.md"))

with tarfile.open(source) as archive:
    allowed = {"LICENSE.md", "README.md", "pyproject.toml", "setup.cfg", "PKG-INFO", "MANIFEST.in"}
    allowed |= {f"lysimeter_analysis/{m}" for m in modules} | {f"streamlit_app/{m}" for m in app}
    allowed |= {f"lysimeter_analysis.egg-info/{f}" for f in (
        "PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "requires.txt", "top_level.txt"
    )}
    files = {m.name for m in archive if not m.isdir()}
    check(files == {f"{base}/{f}" for f in allowed}, "Unexpected or missing source distribution contents")
    check_identity(archive.extractfile(f"{base}/PKG-INFO").read(),
                   archive.extractfile(f"{base}/LICENSE.md").read())
print(f"Verified v{version} metadata, license and distribution contents.")
