"""Parsed arguments, as period.parse_args returns them."""


def args(**overrides):
    from weekly_review.period import Args

    return Args(**{"help": False, "from_date": None, "to_date": None, **overrides})
