"""The text view, rendered from the output model only. No I/O."""

HEADLINE_WIDTH = 60


def render(output):
    session = output["session"]
    title = session["title"] + (" (still running)" if session["live"] else "")
    lines = [title]
    for turn in output["turns"]:
        lines.append("")
        lines.append(f"#{turn['seq']} {turn['headline'][:HEADLINE_WIDTH]}")
        lines.extend(_model_lines(turn["total"], turn["total_cost_usd"]))
    return "\n".join(lines) + "\n"


def _model_lines(tokens_by_model, cost_usd):
    # One transcript model so far, so the turn's whole cost is that model's.
    return [
        f"{model}  in {t['input']:,}  out {t['output']:,}"
        f"  cr {t['cache_read']:,}  cw {t['cache_write']:,}  ${cost_usd:,.2f}"
        for model, t in tokens_by_model.items()
    ]
