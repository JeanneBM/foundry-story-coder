"""Bind the explicit coding-tool profile to the configured Azure deployment name."""
import argparse
import json
from pathlib import Path
import re


def catalog_for(deployment):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", deployment):
        raise ValueError("Invalid Foundry deployment name")
    catalog = json.loads(Path(__file__).with_name("codex-model-profile.json").read_text())
    catalog["models"][0]["slug"] = deployment
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(catalog_for(args.deployment), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
