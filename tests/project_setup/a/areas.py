"""The areas file as it is written in a project: one record per area key."""
import json


def areas_file(*keys):
    return json.dumps({"areas": {
        key: {"loads": ["repo"], "rules": [], "dirs": [f"{key}/"]} for key in keys
    }}) + "\n"
