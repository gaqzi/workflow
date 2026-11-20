"""The workflow plugin's description names rex review, in both manifests alike."""

import json

from rex_review.scripts import REPO_ROOT


def description(path):
    return json.loads((REPO_ROOT / path).read_text())


def plugin_description():
    return description("workflow/.claude-plugin/plugin.json")["description"]


def marketplace_description():
    plugins = description(".claude-plugin/marketplace.json")["plugins"]
    return next(p for p in plugins if p["name"] == "workflow")["description"]


def test_the_two_descriptions_are_equal():
    assert plugin_description() == marketplace_description()


def test_plugin_json_description_names_rex_review():
    assert "rex review" in plugin_description().lower()


def test_marketplace_json_description_names_rex_review():
    assert "rex review" in marketplace_description().lower()
