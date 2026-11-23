"""The "## Your decisions" section. Pure."""

from .phrases import winner


def reword_proposal(hit):
    where = f"{hit.path}:{hit.line}"
    return {
        "line": f"Reword {where} to agree with {winner(hit.pair)} ({hit.pair})",
        "evidence": f'"{hit.phrase}" at {where}',
    }


def render_decisions(proposals):
    if not proposals:
        return "## Your decisions\n\nNothing to decide.\n"
    noun = "proposal" if len(proposals) == 1 else "proposals"
    lines = ["## Your decisions", "", f"{len(proposals)} {noun}", ""]
    for number, proposal in enumerate(proposals, start=1):
        lines.append(f"{number}. {proposal['line']}")
        lines.append(f"   evidence: {proposal['evidence']}")
    return "\n".join(lines) + "\n"
