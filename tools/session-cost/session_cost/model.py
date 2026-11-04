"""ccli's parsed show and log JSON to the output model. No I/O."""

from session_cost.shape import Refusal, need

CLASSES = ("input", "output", "cache_read", "cache_write")
NUMBER = (int, float)


def main_file(show):
    """The path and tokens of the one files[] entry of kind main."""
    files = need(show, "files", list, "show")
    mains = []
    for index in range(len(files)):
        kind = need(show, f"files[{index}].kind", str, "show")
        if kind == "main":
            mains.append(index)
        elif kind != "subagent":
            path = need(show, f"files[{index}].path", str, "show")
            raise Refusal(f"{path} has kind {kind!r}, expected main or subagent")
    if len(mains) != 1:
        raise Refusal(f"ccli show JSON has {len(mains)} main files, expected 1")
    entry = f"files[{mains[0]}]"
    return {
        "path": need(show, f"{entry}.path", str, "show"),
        "tokens": read_tokens(show, f"{entry}.tokens", "show"),
    }


def read_tokens(obj, path, command):
    need(obj, path, dict, command)
    return {name: need(obj, f"{path}.{name}", int, command) for name in CLASSES}


def token_map(model, tokens):
    """{model: tokens}, empty when all four classes are 0."""
    return {model: tokens} if any(tokens.values()) else {}


def build_session(show):
    by_model = need(show, "by_model", list, "show")
    totals = {}
    for index in range(len(by_model)):
        name = need(show, f"by_model[{index}].name", str, "show")
        tokens = read_tokens(show, f"by_model[{index}].tokens", "show")
        totals.update(token_map(name, tokens))
    return {
        "id": need(show, "id", str, "show"),
        "title": need(show, "title", str, "show"),
        "live": need(show, "live", bool, "show"),
        "totals": totals,
        "cost_usd": need(show, "cost.usd", NUMBER, "show"),
    }


def unlogged_cost_usd(show):
    return need(show, "cost.unlogged_usd", NUMBER, "show")


def build_turns(log, model):
    """One row per human turn; every other turn folds into the open row.

    A non-human turn before the first human turn folds forward into it.
    """
    turns = need(log, "turns", list, "log")
    rows = []
    pending = []
    for index in range(len(turns)):
        turn = _read_turn(log, index)
        if turn["kind"] == "human":
            rows.append(_row(turn))
            for early in pending:
                _fold(rows[-1], early)
            pending = []
        elif rows:
            _fold(rows[-1], turn)
        else:
            pending.append(turn)
    for row in rows:
        row["own"] = token_map(model, row.pop("tokens"))
        row["total"] = row["own"]
    return rows


def _read_turn(log, index):
    path = f"turns[{index}]"
    return {
        "seq": need(log, f"{path}.seq", int, "log"),
        "kind": need(log, f"{path}.kind", str, "log"),
        "headline": need(log, f"{path}.headline", str, "log"),
        "tokens": read_tokens(log, f"{path}.tokens", "log"),
        "cost": need(log, f"{path}.cost", NUMBER, "log"),
    }


def _row(turn):
    return {
        "seq": turn["seq"],
        "kind": turn["kind"],
        "headline": turn["headline"],
        "tokens": dict(turn["tokens"]),
        "own_cost_usd": turn["cost"],
        "total_cost_usd": turn["cost"],
        "agents": [],
        "folded": [],
    }


def _fold(row, turn):
    for name in CLASSES:
        row["tokens"][name] += turn["tokens"][name]
    row["own_cost_usd"] += turn["cost"]
    row["total_cost_usd"] += turn["cost"]
    row["folded"].append(turn["seq"])


def build_output(show, log, model):
    return {
        "session": build_session(show),
        "turns": build_turns(log, model),
        "unlogged": {},
        "unlogged_cost_usd": unlogged_cost_usd(show),
    }
