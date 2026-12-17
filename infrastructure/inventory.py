"""Produce an inventory for pinned Python runtime dependencies."""

import json
import re
from importlib.metadata import metadata
from pathlib import Path

components = []
report = [
    "# Python runtime licenses",
    "",
    "Generated from installed distribution metadata. Review bundled components and platform libraries separately.",
    "",
    "| Distribution | Version | License |",
    "|---|---|---|",
]
for line in Path("requirements.txt").read_text().splitlines():
    if not re.match(r"^[a-zA-Z]", line):
        continue
    name, version = line.split("==")
    meta = metadata(name)
    if meta["Version"] != version:
        raise ValueError(name)
    license = (
        meta.get("License-Expression")
        or meta.get("License")
        or ", ".join(
            c.split(" :: ")[-1]
            for c in meta.get_all("Classifier", [])
            if c.startswith("License :: OSI Approved ::")
        )
        or "Review required"
    )
    report.append(f"| {name} | {version} | {license.splitlines()[0][:100]} |")
    components.append(
        dict(
            type="library",
            name=name,
            version=version,
            purl=f"pkg:pypi/{name}@{version}",
        )
    )
Path("docs/licenses.md").write_text("\n".join(report) + "\n")
Path("docs/sbom.json").write_text(
    json.dumps(
        dict(
            bomFormat="CycloneDX", specVersion="1.5", version=1, components=components
        ),
        indent=2,
    )
    + "\n"
)
