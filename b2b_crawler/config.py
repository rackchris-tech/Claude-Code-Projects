"""Load target site configuration from YAML."""

import yaml


def load_targets(path):
    with open(path, "r") as f:
        data = yaml.safe_load(f) or {}
    return data.get("targets", [])
