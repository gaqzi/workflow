"""The "## Loaded texts" section. Pure."""


def rule_lines(said, not_said):
    if not said:
        return ["no rules changed"]
    lines = [f"{row['path']}:{row['line']}: {row['say']}" for row in said]
    if not_said:
        lines.append(f"+{not_said} changed rules not said back")
    return lines


def hit_lines(hits):
    if not hits:
        return ["losing phrases: none back"]
    return [f"{hit.pair} losing phrase back: {hit.path}:{hit.line}" for hit in hits]


def render_loaded(touched, said, not_said, hits, reach):
    blocks = [
        ["## Loaded texts"],
        ["### Changed texts", *(touched or ["none"])],
        ["### Changed rules", *rule_lines(said, not_said)],
        ["### Losing phrases", *hit_lines(hits)],
        ["### Reach", reach],
    ]
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"
