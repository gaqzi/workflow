"""The text view, rendered from the output model only. No I/O."""

import re

HEADLINE_WIDTH = 60
_CONTROL_CHARS = re.compile("[\x00-\x1f\x7f-\x9f]")


def _plain(text):
    return _CONTROL_CHARS.sub(" ", text)


def render(output):
    session = output["session"]
    title = _plain(session["title"]) + (" (still running)" if session["live"] else "")
    lines = [title]
    for turn in output["turns"]:
        lines.append("")
        lines.append(f"#{turn['seq']} {_plain(turn['headline'])[:HEADLINE_WIDTH]}")
        lines.extend(_model_lines(turn["total"], turn["total_cost_by_model"], 0))
        for agent in turn["agents"]:
            lines.extend(_agent_lines(agent, 1))
    if output["unlogged"]:
        lines.append("")
        lines.append(f"unlogged  ${output['unlogged_cost_usd']:,.2f}")
        lines.extend(_model_lines(output["unlogged"], None, 1))
    return "\n".join(lines) + "\n"


def _agent_lines(agent, depth):
    lines = [" " * (2 * depth) + _plain(agent["label"])]
    lines.extend(
        _model_lines(agent["subtree"], agent["subtree_cost_by_model"], depth + 1)
    )
    for child in agent["children"]:
        lines.extend(_agent_lines(child, depth + 1))
    return lines


def _model_lines(tokens_by_model, cost_by_model, depth):
    indent = " " * (2 * depth)
    return [
        f"{indent}{model}  in {t['input']:,}  out {t['output']:,}"
        f"  cr {t['cache_read']:,}  cw {t['cache_write']:,}"
        + ("" if cost_by_model is None else f"  ${cost_by_model[model]:,.2f}")
        for model, t in tokens_by_model.items()
    ]
