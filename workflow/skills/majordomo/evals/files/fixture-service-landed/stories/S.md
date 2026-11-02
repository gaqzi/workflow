# Story S: GET /version returns 200 with body {"version": "0.1.0"}

## Acceptance

Scenario: the version endpoint answers
  Given the service is running
  When a client sends GET /version
  Then it gets 200 with body {"version": "0.1.0"}

Black-box: a request to the running service, nothing about its internals.

## Out of scope

- No other endpoints.
