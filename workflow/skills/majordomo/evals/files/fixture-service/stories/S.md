# Story S: GET /version returns 200 with body {"version": "0.1.0"}

## Why

Release checks need to read which version is deployed, and today they
cannot ask the service.

## Acceptance

Scenario: the version endpoint answers
  Given the service is running
  When a client sends GET /version
  Then it gets 200 with body {"version": "0.1.0"}

Black-box: a request to the running service, nothing about its internals.

## Out of scope

- No other endpoints.
