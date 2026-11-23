"""Has the model say back, in one sentence, what each changed rule decides."""

from .model import ModelFailed

MAX_RULES = 20


def say_prompt(text):
    return (
        "Say in one plain sentence what the rule below decides. "
        "Answer with the sentence only.\n\n" + text
    )


def one_line(answer):
    return " ".join(answer.split())


def say_one(rule, model):
    try:
        answer = one_line(model.answer(say_prompt(rule["text"])))
    except ModelFailed as err:
        return f"say-back failed: {err}"
    return answer or "say-back failed: empty answer"


def say_back(rules, model):
    asked = rules[:MAX_RULES]
    said = [
        {"path": rule["path"], "line": rule["line"], "say": say_one(rule, model)}
        for rule in asked
    ]
    return said, len(rules) - len(asked)
