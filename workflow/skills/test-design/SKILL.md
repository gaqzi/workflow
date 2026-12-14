---
name: test-design
description: Test design method that MUST be loaded before writing, adding, planning, reviewing, restructuring, or cleaning up tests in any language (Go, Python, Node, TypeScript, browser/Playwright), and before implementing anything 'with tests', TDD, or red/green, even for a small function and even when the user never says 'design'. Also load when the user asks whether a test approach is right, mentions mocks, table tests, fixtures, builders, or a spec file, or when code you generate includes test files. It decides which layer a test belongs in (pure function, mocked coordinator, black-box integration), makes each test show only what differs from a default state, and carries Go, Node, and Python conventions. Not for running tests, CI, coverage, load or A/B testing, or flaky-test timeouts.
argument-hint: '[file or package path to review, or blank]'
---

# Test design

A test shows only what differs from the default. Everything else here is
machinery to make that possible, plus the rule for which layer a test
belongs in.

Read the conventions for the language under test before writing anything
(see Languages at the end). For a review, also read
`references/review.md`.

## Layers

A behaviour is tested in the lowest layer that can observe it. A test in
a higher layer that only re-proves a lower-layer rule is removed.

Unit tests are written whether or not a story or brief lists them. A
story names what the system does; the rules beneath it still go to the
unit layers.

**Solitary unit.** A pure function: all inputs are arguments, the result
is the return value, nothing else is read or changed. Rules,
calculations, validation, formatting, and decisions live here, and this
is where most tests go, because each case is a literal in and a literal
out.

State, time, randomness, I/O, and calls to other objects do not belong
in a solitary unit. Code that needs them is a coordinator: it gathers
what the pure functions need, calls them, and acts on what they return.
When a function would need a mock to be tested, the logic inside it is
extracted into pure functions until what remains is only coordination.

**Sociable unit.** A coordinator and its contract with its
collaborators. All direct collaborators are mocked, because a real
collaborator would re-run logic the solitary tests already pin. The test
checks data flow and error handling, roughly two cases per collaborator.
It proves what we intend the objects to do to each other. It cannot
prove the real objects honour that intent.

Sociable does not mean real collaborators. A sociable test with real
collaborators is a slow duplicate of the solitary tests beneath it and
still cannot prove the wiring. Mocks make this layer fast and make the
intended contract readable, at the cost of being only as true as the
assumptions in the mocks. The next layer pays that cost once.

**Black-box integration.** The system driven through its real entry
point with its real wiring. Nothing inside the code is replaced.
Third-party services may be stubbed only at the network boundary, so the
code still makes the real call. One test per visual state, interaction
path, and persistence rule. This is the only layer that can catch a mock
encoding a wrong assumption. Say in the header of such a file where the
cases went and why the file is small.

## The sociable test is the design

A reader should be able to reconstruct a coordinator's collaborators,
the order data flows through them, and the errors it handles from its
sociable test alone, without reading the coordinator's body. Write the
test first when you can. When the coordinator already exists, write the
test from its signature and its collaborators' interfaces only. If you
have to read the body to write the test, the body contains logic, and
that logic moves to a pure function.

### Verification in sociable tests

The test verifies the coordinator's output, never the calls it made. The
mocked responses are the only way that output can exist, so the mocks
are verified implicitly: build the expected output from the values the
mocks return. A call the test did not stub must fail, either because the
mock refuses or because the output lacks the data that call would have
supplied. Mocks therefore carry no defaults. Every response is
configured in the test, with a value distinctive enough to be traced
into the output.

**Output that can be replayed.** When a coordinator's effects do not
show in its return value, the design is hiding them. Change the design
so the effects become output: a coordinator that returns a sequence of
events, which something else then applies, is testable as plain data,
serves as its own log, and makes the test a comparison of two values.
Prefer structures that can be replayed over opaque state changes.

**Reading the mock is the last resort.** A mock can record how it was
called, and the test can read that back as part of the compared state.
This is test-side and changes nothing in the code under test, but it is
a sign that an effect escaped the design. Use it only after you have
tried to express the effect as output and can say why that is not
reasonable here. State that reason in the test, next to the read, so the
next reader knows it was decided and not defaulted into.

## The state object

Describe the whole state under test as one value, build it from a
default with overrides, and compare it in one assertion. The failure
diff then shows everything that drifted, and the test reads as intent.

This constrains the code under test as much as the tests. Design a
function, class, or page so its state can be read as one value. If it
cannot, that is a design smell to fix, not a reason to skip the pattern.
A function returning a scalar is the pattern with a one-field state. An
interaction test is one state ("which element is focused") against one
expectation. A sociable test's state is the coordinator's output.

### Factories

One factory per state, named after the concept, the noun the thing is,
never `state`, `helpers`, `utils`, or `fixture`. It comes in two forms,
and the second is the first grown up:

- **Overrides function**, `noun(overrides)`, returns the clean state
  with overrides applied. Lives in the test file next to the tests that
  use it. This is the default form.
- **Fluent builder**, `a.noun().withField(value).build()`, for objects
  needed in several test files or contexts. All builders live under one
  namespace, `a`, so there is one place to find how to build any real
  object in the app, and the editor can list them. The `a` namespace is
  the test suite's model of the application and grows with it.

The graduation rule: the moment the same noun's factory is needed in a
second test file, it moves to `a` as a builder. Not before.

A scenario is a factory of the same shape built on another:
`greenTea(overrides)` calls `mixer(...)` with its own overrides first,
and `a.item().banana()` is the fluent form of the same thing. Name
scenarios after the scenario (`greenTea`, `expiredSession`), never after
what a test checks. The default is only the scenario the invariant test
pins.

Builder setters take the `with` prefix: `withDiscount(x)` reads as a
sentence, the prefix separates setters from scenario methods, and it
keeps builder methods from colliding with the real type's accessors.

### Observers and drivers

The state holds inputs (what you can change) and results (what follows
from them). Getting inputs in and state out is usually free: the call
and the return value for a pure function, the mock responses and the
output for a coordinator. Write something only when it is not free:

- An **observer** returns the subject's state in the factory's shape,
  when that state is not already a value you can compare. A page, a
  process, a store. A class whose state cannot be read as one value is a
  design smell in the class, not a reason for an observer.
- A **driver** applies the input fields through the real interface and
  ignores the result fields, when the inputs cannot be passed as one
  argument. Then one value both drives and describes a test.

Name them for what they do in context; the language conventions give the
idiom. Round floats to a fixed precision in the observer so plain
equality works. A function with several parameters does not need a
driver: a factory can return the arguments and the call spreads them.
Wrapping the call in a function or a dataclass only to adapt its
signature is machinery without a purpose.

### Shape rules

- Flat where possible, so any one field can be overridden alone.
- Every nested group gets its own factory, however small. The parent's
  default calls it and an override calls it, so an override is always
  one level deep at every layer. Never write a nested literal inside an
  override. In the fluent form this is a nested builder:
  `withDiscount(a.discount().shortDate().build())`.
- An override that restates a default value means a factory is missing.
- Expected values are literals, never derived. A helper that computes
  the expected result from the inputs reimplements the code under test.
- State not on the surface (URL, storage, emitted events, recorded
  calls) is another nested group with its own factory and observer, not
  a special case.
- Non-deterministic fields (time, ids) get their source injected so the
  value is a literal. Normalising both sides before comparing is the
  fallback.

### The invariant test

The first test in every file: a clean construction, load, or call with
default arguments reads equal to `noun()` or `a.noun().build()`. Make it
pass against the real thing before writing any other test, so the
default is proven, not assumed. If the defaults drift from reality, this
test says so, and every other test's overrides keep meaning "what
differs". In a sociable test the invariant is the happy path with every
collaborator answering its configured default; there is no empty-input
case to invent.

### Tables

When the same behaviour is proven over several instances of one thing,
put the instances in a table of name, inputs, and expected state, and
loop one group over it. Three or more similar cases is a table; fewer
are individual tests. Every row sets every column of the table. The
expected state in a row is still built from a factory and still shows
only its overrides; "every column" does not mean spelling out fields
that equal the default.

## Writing rules

- Test names are sentences describing the situation and the outcome.
- No conditionals in a test body. Every case runs the same path; vary
  the data, or a strategy function stored in the case.
- Blank lines separate setup, action, and assertion. No section
  comments.
- One comparison per test. If a test needs two, the state object is
  missing a field.

## Procedure

1. Classify the code under test: pure function, coordinator, or wired
   system. If it is none of these cleanly, it mixes concerns; split it
   before testing.
2. Name the state noun. List its fields, split into inputs and results.
   Decide flat versus nested groups.
3. Write the factories, and an observer or driver only where the layer
   needs one.
4. Write the invariant test and make it pass.
5. Every further test: build from default with overrides, drive,
   observe, one comparison.

## Self-check after writing

- Is every solitary unit a pure function with no mock?
- Can every `if` in a coordinator be explained as error handling? If
  not, the sociable test is covering logic and the layers have blurred.
- Could a reader reconstruct the coordinator from its sociable test
  alone?
- Does every mock response come from the test, with no library default?
- Is any mock read for its calls, and is the reason written beside it?
- Does the file start with the invariant test?
- Does any override restate a default?
- Is any expected value computed rather than written?
- Does any test need more than one comparison?
- Does a factory used from two files still live in one of them?

## Reviewing

Flag: per-field assertions that should be one state comparison; derived
expectations; helpers named after mechanism rather than concept; a
missing invariant test; an override that restates a default; a solitary
test with a mock; a sociable test with a real collaborator; a mock with
a default response; a mock read for its calls with no stated reason; a
higher-layer test that re-proves a lower-layer rule; rule cases in a
black-box suite with no unit test beneath them; a raw literal where a
builder exists. Procedure and output format are in
`references/review.md`.

## Languages

Detect the language from the files under test and read its conventions
before writing. Each conventions file maps the concepts above to the
language's idioms and lists its own deeper references. Read them
directly, without asking for permission.

- Go: `references/go/conventions.md`
- Node: `references/node/conventions.md`
- Python: `references/python/conventions.md`

Any other language: apply the concepts directly and name the idioms you
chose in the file header.

Tests are written in the language of the code under test. When the rules
live where no unit test can call them, in shell or tangled with calls to
an external tool, they still do not fall to the black-box layer. Tangled
logic is extracted into pure functions, as in Layers. Shell is for glue
that a black-box check covers. Logic that needs a unit test (parsing,
escaping, validation, decisions) is not glue, so a shell script that
holds it is first migrated to the project's main language (the one most
of its code is in), as its own structural commit before the behaviour
change. The pass that adds the unit tests removes the black-box cases
they replace. When the main language would be a bad fit for the script
(rare; a project mostly in shell is one), suggest Python to the user
instead of migrating. Moving code to any other language, or adding a
test dependency, is the user's call.

## Install / Update (`/test-design install`)

When the user runs `/test-design install` or `/test-design update`,
manage the CLAUDE.md section for the current project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## TEST DESIGN` heading
3. **If found**: replace everything from the heading up to (but not
   including) the next same-or-higher-level heading (`## ` or `# `) with
   the section text below
4. **If not found**: insert the section near other workflow/process
   sections, or at the end of the behavioral instructions. Use judgment
   based on the document structure.
5. Confirm what was done: "Installed test-design contract in CLAUDE.md"
   or "Updated test-design contract in CLAUDE.md"

### The section to install

```markdown
## TEST DESIGN

Load the /test-design skill before designing, writing, or reviewing tests. Solitary units are pure functions, sociable tests mock every collaborator and verify output, black-box integration proves the wiring. Every test shows only what differs from a default state.
```
