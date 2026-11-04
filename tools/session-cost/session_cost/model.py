"""ccli's parsed show and log JSON to the output model. No I/O."""

from session_cost.shape import Refusal, need, opt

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


def transcripts(show):
    """The path and tokens of every files[] entry, in ccli's order."""
    files = need(show, "files", list, "show")
    return [
        {
            "path": need(show, f"files[{index}].path", str, "show"),
            "tokens": read_tokens(show, f"files[{index}].tokens", "show"),
        }
        for index in range(len(files))
    ]


def read_tokens(obj, path, command):
    need(obj, path, dict, command)
    return {
        token_class: need(obj, f"{path}.{token_class}", int, command)
        for token_class in CLASSES
    }


def token_map(model, tokens):
    """{model: tokens}, empty when all four classes are 0."""
    return {model: tokens} if any(tokens.values()) else {}


def usd(cost):
    """A summed cost rounded to 6 decimals, as every output cost is."""
    return round(cost, 6)


def build_session(show):
    by_model = need(show, "by_model", list, "show")
    totals = {}
    for index in range(len(by_model)):
        model = need(show, f"by_model[{index}].name", str, "show")
        tokens = read_tokens(show, f"by_model[{index}].tokens", "show")
        totals.update(token_map(model, tokens))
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
        row["own_cost_usd"] = usd(row["own_cost_usd"])
        row["total_cost_usd"] = usd(row["total_cost_usd"])
        row["total_cost_by_model"] = cost_map(model, row["own_cost_usd"])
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
    for token_class in CLASSES:
        row["tokens"][token_class] += turn["tokens"][token_class]
    row["own_cost_usd"] += turn["cost"]
    row["total_cost_usd"] += turn["cost"]
    row["folded"].append(turn["seq"])


def cost_map(model, cost_usd):
    """{model: cost}, empty for a transcript with no model."""
    return {model: cost_usd} if model else {}


def merge_tokens(left, right):
    """Per-model, per-class sums of two {model: tokens} maps."""
    return {
        model: {
            token_class: left.get(model, {}).get(token_class, 0)
            + right.get(model, {}).get(token_class, 0)
            for token_class in CLASSES
        }
        for model in {**left, **right}
    }


def merge_costs(left, right):
    """Per-model sums of two {model: cost} maps."""
    return {
        model: usd(left.get(model, 0) + right.get(model, 0))
        for model in {**left, **right}
    }


def read_agents(show):
    """One dict per files[] entry of kind subagent, in ccli's order."""
    files = need(show, "files", list, "show")
    agents = []
    for index in range(len(files)):
        entry = f"files[{index}]"
        if need(show, f"{entry}.kind", str, "show") != "subagent":
            continue
        agents.append(
            {
                "agent_id": need(show, f"{entry}.agent_id", str, "show"),
                "parent": opt(show, f"{entry}.parent", str, "show"),
                "turn": need(show, f"{entry}.turn", int, "show"),
                "path": need(show, f"{entry}.path", str, "show"),
                "tokens": read_tokens(show, f"{entry}.tokens", "show"),
                "cost": need(show, f"{entry}.cost", NUMBER, "show"),
                "label": agent_label(show, entry),
            }
        )
    return agents


def agent_label(show, entry):
    """The type (else attribution, else 'agent'), then the description (else task)."""
    kind = opt(show, f"{entry}.agent_type", str, "show") or opt(
        show, f"{entry}.attribution", str, "show"
    )
    words = opt(show, f"{entry}.description", str, "show") or opt(
        show, f"{entry}.task", str, "show"
    )
    return f"{kind or 'agent'} {words}" if words else kind or "agent"


def build_agent_trees(agents, models):
    """The depth-1 agents as nodes with their children nested, in files order.

    Each node also carries its "turn". A parent that names no agent, or parents
    that form a cycle, are refused.
    """
    ids = set()
    for agent in agents:
        if agent["agent_id"] in ids:
            raise Refusal(
                f"agent {agent['agent_id']} appears in more than one files[] "
                "entry of ccli show JSON"
            )
        ids.add(agent["agent_id"])
    for agent in agents:
        if agent["parent"] and agent["parent"] not in ids:
            raise Refusal(
                f"agent {agent['agent_id']} names parent {agent['parent']}, "
                "which is no file entry in ccli show JSON"
            )
    built = []
    roots = [agent for agent in agents if not agent["parent"]]
    trees = [_node(root, agents, models, built) for root in roots]
    cyclic = [agent["agent_id"] for agent in agents if agent["agent_id"] not in built]
    if cyclic:
        raise Refusal(
            f"agents {', '.join(cyclic)} cannot be reached from a depth-1 agent: "
            "their parents form a cycle"
        )
    return trees


def _node(agent, agents, models, built):
    built.append(agent["agent_id"])
    children = [
        _node(child, agents, models, built)
        for child in agents
        if child["parent"] == agent["agent_id"]
    ]
    model = models[agent["path"]]
    own = token_map(model, agent["tokens"])
    own_by_model = cost_map(model, agent["cost"])
    subtree, by_model = own, own_by_model
    for child in children:
        subtree = merge_tokens(subtree, child["subtree"])
        by_model = merge_costs(by_model, child["subtree_cost_by_model"])
    return {
        "agent_id": agent["agent_id"],
        "label": agent["label"],
        "model": model,
        "own": own,
        "subtree": subtree,
        "own_cost_usd": usd(agent["cost"]),
        "subtree_cost_usd": usd(
            agent["cost"] + sum(c["subtree_cost_usd"] for c in children)
        ),
        "subtree_cost_by_model": by_model,
        "children": children,
        "turn": agent["turn"],
    }


def place_agents(rows, trees):
    """Nest each depth-1 tree under the row holding its turn; add it to the row's total."""
    row_of = {}
    for row in rows:
        for seq in [row["seq"], *row["folded"]]:
            row_of[seq] = row
    for tree in trees:
        if tree["turn"] == 0:
            raise Refusal(
                f"agent {tree['agent_id']} names turn 0, which belongs to no turn"
            )
        row = row_of.get(tree["turn"])
        if row is None:
            raise Refusal(
                f"agent {tree['agent_id']} names turn {tree['turn']}, "
                "which no human turn of ccli log holds"
            )
        row["agents"].append(tree)
        row["total"] = merge_tokens(row["total"], tree["subtree"])
        row["total_cost_usd"] = usd(row["total_cost_usd"] + tree["subtree_cost_usd"])
        row["total_cost_by_model"] = merge_costs(
            row["total_cost_by_model"], tree["subtree_cost_by_model"]
        )


def without_turn(node):
    """The node as output: the turn only places a depth-1 agent."""
    out = {key: value for key, value in node.items() if key != "turn"}
    out["children"] = [without_turn(child) for child in node["children"]]
    return out


def check_turns_add_up(show, log):
    """Refuse when the log's turns do not sum to the main transcript's tokens."""
    turns = [_read_turn(log, i) for i in range(len(need(log, "turns", list, "log")))]
    main = main_file(show)["tokens"]
    for token_class in CLASSES:
        summed = sum(turn["tokens"][token_class] for turn in turns)
        if summed != main[token_class]:
            raise Refusal(
                f"ccli log turns sum to {token_class} {summed}, "
                f"main transcript has {main[token_class]}"
            )


def unlogged_tokens(totals, rows):
    """Per model and class, the session totals minus the rows' totals; all-0 models left out."""
    logged = {}
    for row in rows:
        logged = merge_tokens(logged, row["total"])
    gaps = {}
    for model in {**totals, **logged}:
        have = totals.get(model, {})
        spent = logged.get(model, {})
        gaps.update(
            token_map(
                model,
                {
                    token_class: have.get(token_class, 0) - spent.get(token_class, 0)
                    for token_class in CLASSES
                },
            )
        )
    return gaps


def build_output(show, log, models):
    check_turns_add_up(show, log)
    rows = build_turns(log, models[main_file(show)["path"]])
    place_agents(rows, build_agent_trees(read_agents(show), models))
    for row in rows:
        row["agents"] = [without_turn(agent) for agent in row["agents"]]
    session = build_session(show)
    return {
        "session": session,
        "turns": rows,
        "unlogged": unlogged_tokens(session["totals"], rows),
        "unlogged_cost_usd": unlogged_cost_usd(show),
    }
