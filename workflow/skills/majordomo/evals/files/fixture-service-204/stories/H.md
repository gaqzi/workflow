# Story H: GET /healthz returns 200 with body {"status": "ok"}

## Acceptance

Scenario: the health endpoint answers
  Given the service is running
  When a client sends GET /healthz
  Then it gets 200 with body {"status": "ok"}

Black-box: a request to the running service, nothing about its internals.

## Out of scope

- Changing existing tests.
- No other endpoints.
