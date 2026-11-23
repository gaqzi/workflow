"""The one error the tool raises on purpose."""


class Refusal(Exception):
    """A reason to stop: the message goes to stderr, the code is the exit status."""

    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code
