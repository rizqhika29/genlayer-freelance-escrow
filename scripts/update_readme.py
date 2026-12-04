"""Rewrite the deployment table in README.md from the recorded deployment.

Run by CI right after ``tests/deploy`` writes
``deployments/freelance-escrow.studionet.json``, so the address, deployer,
timestamp and source hash quoted in the README always describe the contract that
is committed next to them instead of an older deployment.
"""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAME = "freelance-escrow"
RECORD = ROOT / "deployments" / (NAME + ".studionet.json")
README = ROOT / "README.md"


def _set_row(text, label, value):
    pattern = r"^\| " + re.escape(label) + r" \|.*$"
    row = "| " + label + " | " + value + " |"
    return re.sub(pattern, lambda _: row, text, flags=re.MULTILINE)


def main():
    record = json.loads(RECORD.read_text())
    text = README.read_text()

    text = _set_row(text, "Contract address", "**`" + record["address"] + "`**")
    text = _set_row(text, "Deployer", "`" + record["deployer"] + "`")
    text = _set_row(text, "Deployed at", record["deployed_at"])
    text = _set_row(text, "Source sha256", "`" + record["source_sha256"] + "`")

    README.write_text(text)
    print("README now points at " + record["address"])


if __name__ == "__main__":
    main()
