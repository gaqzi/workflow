"""A transcript's model, from its assistant lines."""

import json

from session_cost.shape import Refusal

SYNTHETIC = "<synthetic>"


def model_of(path, tokens):
    """The one model on the assistant lines, or None for a transcript with none.

    A transcript with no model must hold zero tokens.
    """
    models = _models(path)
    if len(models) > 1:
        raise Refusal(f"{path} holds several models: {', '.join(sorted(models))}")
    if models:
        return next(iter(models))
    if any(tokens.values()):
        raise Refusal(f"{path} has no assistant model but ccli reports tokens {tokens}")
    return None


def _models(path):
    models = set()
    try:
        with open(path, encoding="utf-8") as lines:
            for number, line in enumerate(lines, start=1):
                model = _assistant_model(path, number, line)
                if model not in (None, SYNTHETIC):
                    models.add(model)
    except (OSError, UnicodeDecodeError) as error:
        raise Refusal(f"cannot read {path}: {error}") from error
    return models


def _assistant_model(path, number, line):
    if not line.strip():
        return None
    try:
        entry = json.loads(line)
    except ValueError as error:
        raise Refusal(f"{path} line {number} is not JSON: {error}") from error
    if not isinstance(entry, dict) or entry.get("type") != "assistant":
        return None
    message = entry.get("message")
    if not isinstance(message, dict):
        return None
    model = message.get("model")
    return model if isinstance(model, str) else None
