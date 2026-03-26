---
name: review-go-tests
description: Review and write Go test code for structure, readability, and mock hygiene. Trigger this skill when writing, modifying, or reviewing Go tests — including when the user asks to "write tests", "design tests", "implement with tests", "implement in a TDD style", or "review tests". Also trigger when generating Go code that includes test files. Apply these rules as you write, not just as a post-hoc review. If you're about to write a Go test, read this first and follow the rules during generation.
argument-hint: "[file path, package path, or blank for auto-detect]"
---

# /review-go-tests

Write and review Go tests that are maintainable, readable, and well-structured.

## Philosophy: why these rules exist

These rules exist to make tests that are simple to change and maintain over years. The core insight is:

**Every object should either do business logic OR coordinate collaborators — never both.**

- **Business logic** is ideally a pure function: you pass in all the data, some computation happens, and you get a result. No side effects, no dependencies. These are trivially testable with real inputs and outputs.
- **Coordination** is calling other objects, passing data between them, and handling their errors. Coordinators are simple — they don't compute, they orchestrate. These are tested with mocks.

When you mix the two, mocks become painful: you end up chasing cascading failures when real logic changes, writing dozens of tests for one method, and cursing the test suite you built. Keeping them separate makes both the tests and the production code simpler.

The cardinal rule for mocks: **only use mocks for testing coordination, and when you do, mock ALL direct collaborators or none.** Mixing real and mocked collaborators is the single most common source of mock pain. For the full set of mock rules, smells, and examples, read `references/mocks.md` when the code under test has collaborators.

### Reference files

This skill includes reference files in `references/`. They are part of the skill — read them directly as needed, without asking the user for permission.

- `references/mocks.md` — read when the code under test has collaborators or uses mocks
- `references/builders.md` — read when creating or reviewing `a.*` builders
- `references/compliance-tests.md` — read when testing interface implementations

### Decision tree: before writing or reviewing any test

```
Is the code under test calling other objects and passing data between them?
├── YES → It's a COORDINATOR
│   ├── Read references/mocks.md for the full mock rules
│   ├── Mock ALL direct collaborators (or none)
│   ├── Test only data flow and error handling
│   ├── Expect ~2 tests per collaborator (happy + error)
│   └── The only acceptable `if` is `if err != nil`
│
└── NO → It's BUSINESS LOGIC
    ├── Use real inputs and outputs, NO mocks
    ├── Test the computation thoroughly
    └── These should be pure functions where possible
```

If you can't clearly classify the code, that's a smell — it's probably mixing concerns and should be refactored.

---

## When writing tests: principles to follow during generation

When generating or modifying Go test code, apply every principle below. Do not write code that violates these rules with the intention of fixing it later — write it correctly the first time.

1. **Package**: Put tests in `package foo_test`. Import the package under test.
2. **Classify first**: Before writing a test, decide — is this testing business logic or coordination? This determines whether you use mocks. If coordination, read `references/mocks.md`.
3. **Naming**: Outer function: `Test<Type>_<Method>`. Subtest/table case names: BDD-style scenario describing the situation and expected outcome.
4. **No conditionals in test bodies**: Every test case must execute the same code path through the test body. Use strategy functions, not `if`/`else`.
5. **All fields required**: Every field in a table test struct must be set in every test case. No optional/zero-value fields.
6. **Compare whole objects, not individual fields**: Assert on complete objects to catch unintended changes. Use builders to construct expected values.
7. **Highlight differences**: Use default builders so each test case only shows what it overrides.
8. **Given/When/Then spacing**: Organize test bodies with blank lines between setup, action, and assertions.
9. **Table tests when ≥3 cases**: For 1–2 cases, individual test functions are clearer.
10. **`require.*` over `assert.*`**: Use `require.*` by default. `assert.*` only when explicitly collecting multiple independent failures (rare).
11. **`t.Helper()` in all test helpers**: Any function that calls `t.Fatal`, `t.Error`, `require.*`, or `assert.*`.
12. **Assertion messages with "expected" phrasing**: Use the message parameter in `require.*`/`assert.*`. Phrase as "expected X to Y" not "should Y".

### Example: well-structured test following these principles

```go
package cart_test

import (
    "testing"

    "myapp/cart"

    "github.com/stretchr/testify/require"
)

func TestCalculator_Calculate(t *testing.T) {
    tests := []struct {
        name         string
        calculator   *cart.Calculator
        items        []cart.LineItem
        assertError  func(*testing.T, error)
        assertResult func(*testing.T, *cart.Result)
    }{
        {
            name:         "an empty cart sums to zero",
            calculator:   defaultCalculator(),
            items:        []cart.LineItem{{}},
            assertError:  noError,
            assertResult: totals(0, 0),
        },
        {
            name:         "a single item calculates total and tax",
            calculator:   defaultCalculator(),
            items:        []cart.LineItem{banana(1)},
            assertError:  noError,
            assertResult: totals(1.0, 0.1071),
        },
        {
            name:         "an unknown tax rate returns an error",
            calculator:   defaultCalculator(withTaxRates(cart.NewStaticTaxRates())),
            items:        []cart.LineItem{banana(1)},
            assertError:  isUnknownTaxRate,
            assertResult: emptyResult,
        },
    }

    for _, tc := range tests {
        t.Run(tc.name, func(t *testing.T) {
            result, err := tc.calculator.Calculate(tc.items)

            tc.assertError(t, err)
            tc.assertResult(t, result)
        })
    }
}

// --- Helpers ---

func noError(t *testing.T, err error) {
    t.Helper()
    require.NoError(t, err)
}

func isUnknownTaxRate(t *testing.T, err error) {
    t.Helper()
    require.ErrorIs(t, err, &cart.UnknownTaxRate{})
}

func totals(totalAmount, totalTaxAmount float64) func(*testing.T, *cart.Result) {
    return func(t *testing.T, result *cart.Result) {
        t.Helper()
        require.True(t, result.Valid, "expected result to be valid")
        require.Equal(t, totalAmount, result.TotalAmount, "expected total amount to match")
        require.Equal(t, totalTaxAmount, result.TotalTaxAmount, "expected total tax amount to match")
    }
}

func emptyResult(t *testing.T, result *cart.Result) {
    t.Helper()
    require.Empty(t, result, "expected empty result on error")
}

func defaultCalculator(options ...calculatorOption) *cart.Calculator {
    calc := calculatorConfig{
        taxRates:  swedishTaxRates(),
        discounts: nil,
    }
    for _, opt := range options {
        opt(&calc)
    }
    return cart.NewCalculator(calc.taxRates, calc.discounts)
}

type calculatorConfig struct {
    taxRates  cart.TaxRates
    discounts []cart.Discounter
}

type calculatorOption func(*calculatorConfig)

func withTaxRates(tr cart.TaxRates) calculatorOption {
    return func(c *calculatorConfig) { c.taxRates = tr }
}
```

This example demonstrates all 12 principles — study it before writing tests.

### After writing: self-check

After writing or modifying test code, re-read what you wrote and verify:

1. Did you classify each test as business logic or coordination?
2. Are all table test struct fields set in every case (no zero-value defaults)?
3. Are there any `if`/`else` in test bodies? Replace with strategy functions.
4. Are you comparing whole objects or cherry-picking fields?
5. Does every helper that calls `require.*`/`assert.*` have `t.Helper()`?
6. Do assertion messages use "expected X to Y" phrasing?
7. If the code under test has collaborators, did you read `references/mocks.md` and mock ALL of them?

Fix violations now, not in a follow-up.

---

## Rules

### STRUCTURE RULES

#### Rule 1: Use `_test` package

Tests should be in `package foo_test`, not `package foo`. This forces testing through the public API and prevents coupling to implementation details.

```go
// BAD
package cart

func TestCalculate(t *testing.T) {
    c := &Calculator{taxRates: myPrivateMap}  // accessing unexported field
}

// GOOD
package cart_test

import "myapp/cart"

func TestCalculate(t *testing.T) {
    c := cart.NewCalculator(cart.SwedishTaxRates())
}
```

**Exception**: Testing unexported logic is acceptable when it lives in an `internal/` package and is public there, or for rare cases where testing internals is genuinely necessary (note it as a deliberate choice).

---

#### Rule 2: BDD-style test naming

Outer function: `Test<Type>_<Method>`. Subtest/table case names describe the scenario in BDD style — the situation, the action (often implicit from the outer function name), and the expected outcome. The name should read as a sentence.

```go
// BAD — vague, doesn't describe the scenario
func TestCalculate(t *testing.T) { ... }
// with subtests: "happy path", "error case", "test 3"

// GOOD — outer function names the type and method
func TestCalculator_Calculate(t *testing.T) {
    tests := []struct{ ... }{
        {name: "an empty cart sums to zero"},
        {name: "a single item calculates total and tax"},
        {name: "an item with multi-purchase discount only gets discount when it has the requisite number of items"},
        {name: "an unknown tax rate returns an error"},
    }
}
```

The outer function provides context (`TestCalculator_Calculate`), so the subtest name focuses on what's unique about the scenario. Long names are fine — clarity beats brevity.

---

#### Rule 3: No if-statements in test body

Test execution should have zero conditional branches. If the test body has `if`/`else` or `switch`, replace them with strategy functions stored in the test case struct.

```go
// BAD
if tc.expectError {
    require.Error(t, err)
} else {
    require.Equal(t, tc.totalAmount, result.TotalAmount)
}

// GOOD — both fields always called, no branching
tc.assertError(t, err)
tc.assertResult(t, result)
```

---

#### Rule 4: No optional fields in table test structs

Every field in the test case struct must be set in every test case. Optional/zero-value fields hide intent and encourage the struct to accumulate fields that only apply to some cases.

```go
// BAD — expectError only set in one case, zero-value elsewhere
{name: "happy path", items: items, totalAmount: 1.0}
{name: "bad tax",    items: items, expectError: true}

// GOOD — every field explicit, using named helpers
{name: "happy path", items: items, assertError: noError, assertResult: totals(1.0, 0.1)}
{name: "bad tax",    items: items, assertError: isUnknownTaxRate, assertResult: emptyResult}
```

---

#### Rule 5: Compare whole objects, not individual fields

Assert on complete objects rather than cherry-picking fields. This catches unintended changes when fields are added or modified — if `ApplyShortDateDiscount` accidentally zeroes out the `TaxRate`, a field-by-field check on `TotalPrice` and `Discount` won't notice. Use builders (see Rules 6–7) to construct expected values so whole-object comparison is easy and readable.

```go
// BAD — only checks two fields, won't catch unintended side effects
require.Equal(t, 0.8, banana.TotalPrice())
require.Equal(t, "Expiring soon", banana.Discount.Description)

// GOOD — whole-object comparison catches any unintended change
banana := a.Item().Banana().Build()

banana = ApplyShortDateDiscount(banana)

require.Equal(t,
    a.Item()
        .Banana()
        . WithDiscount(a.Discount().ShortDate().Build())
        .Build(),
    banana,
    "expected banana to have short date discount applied",
)
```

The expected value is a freshly built object with only the expected change applied. If any other field was unintentionally modified, the comparison will catch it.

For non-deterministic fields (timestamps, UUIDs), either inject the source (a clock, an ID generator) so the value is deterministic, or zero out those fields on both sides before comparison.

```go
// Inject a clock to make timestamps deterministic
svc := defaultService(withClock(fixedClock(jan1)))

// Or when injection isn't practical, use the value from expected but assert they were different
require.NotEqual(t, result.CreatedAt, expected.CreatedAt, "expected an auto-update value to be different")
result.CreatedAt = expected.CreatedAt
require.Equal(t, expected, result, "expected result to match")
```

---

#### Rule 6: Highlight what's different between test cases

Use default builders so each test case only shows what it overrides. The reader should instantly see what makes each case unique.

```go
// BAD — everything repeated, what's actually different?
{name: "A", taxRates: swedishTaxRates(), discounts: noDiscounts(), items: oneItem, ...}
{name: "B", taxRates: swedishTaxRates(), discounts: noDiscounts(), items: twoItems, ...}

// GOOD — default constructor, only override what changes
{name: "A", calculator: defaultCalculator(), items: oneItem, assertResult: totals(1.0, 0.1)}
{name: "B", calculator: defaultCalculator(), items: twoItems, assertResult: totals(2.0, 0.2)}
```

---

#### Rule 7: Provide default constructors and builders

Two patterns, used at different stages:

**Options pattern** — for the system under test and one-off local setup. Lives in the test file. Use this when configuring the SUT or when objects are only used in one test file.

```go
func defaultCalculator(options ...calculatorOption) *cart.Calculator {
    calc := calculatorConfig{
        taxRates:  swedishTaxRates(),
        discounts: nil,
    }
    for _, opt := range options {
        opt(&calc)
    }
    return cart.NewCalculator(calc.taxRates, calc.discounts)
}

type calculatorConfig struct {
    taxRates  cart.TaxRates
    discounts []cart.Discounter
}
type calculatorOption func(*calculatorConfig)

func withTaxRates(tr cart.TaxRates) calculatorOption {
    return func(c *calculatorConfig) { c.taxRates = tr }
}
```

**`a.*` builders** — for domain objects that appear across multiple test files. Lives in a shared `test/a` package for reuse and IDE type-ahead discoverability. Extract objects into `a.*` builders when you notice the same domain objects appearing in multiple test files.

```go
// In test/a/item.go
package a

type ItemBuilder struct { item cart.LineItem }

func Item() *ItemBuilder {
    return &ItemBuilder{item: cart.LineItem{
        Description: "Overpriced Banana",
        Quantity:    1,
        TaxRate:     TaxRate().Food().Build(),
        Price:       1,
    }}
}

func (b *ItemBuilder) Banana() *ItemBuilder {
    b.item.Description = "Overpriced Banana"
    return b
}

func (b *ItemBuilder) WithDiscount(d cart.Discount) *ItemBuilder {
    b.item.Discount = d
    return b
}

func (b *ItemBuilder) Build() cart.LineItem { return b.item }
```

```go
// Usage in tests — reads like a specification
banana := a.Item().Banana().Build()
banana = ApplyShortDateDiscount(banana)

require.Equal(t,
    a.Item().
        Banana().
        WithDiscount(a.Discount().ShortDate().Build()).
        Build(),
    banana,
    "expected banana to have short date discount applied",
)
```

The natural progression: start with options for local setup. When the same domain objects appear across test files, extract them into `a.*` builders. Both patterns serve Rule 5 (whole-object comparison) and Rule 6 (highlighting differences) by making it painless to construct complete expected objects.

**Smell: raw struct literals when builders exist** — If tests construct domain objects with raw struct literals and a builder exists for that type, that's a signal to either use the builder or add the missing `With*` method. Falling back to raw literals defeats the purpose of builders and obscures what's important about each test case.

For detailed guidance on creating `a.*` builders — including concern methods (`IsValid`, `IsSaved`), nested/relationship builders, and the `test/a/` package convention — see `references/builders.md`.

---

#### Rule 8: Use table tests for 3+ similar cases; individual tests otherwise

Table-driven tests shine when you have multiple cases exercising the same behavior with different inputs. For 1–2 cases, individual test functions are clearer.

```go
// 1–2 cases: just write them out
func TestLineItem_TotalPrice_ZeroQuantity(t *testing.T) {
    item := cart.LineItem{Price: 10, Quantity: 0}

    require.Equal(t, 0.0, item.TotalPrice(), "expected zero quantity to give zero total")
}

// 3+ cases: table test with t.Run
func TestLineItem_TotalPrice(t *testing.T) {
    tests := []struct { /* ... */ }{ /* 3+ cases */ }
    for _, tc := range tests {
        t.Run(tc.name, func(t *testing.T) { /* ... */ })
    }
}
```

---

#### Rule 9: Given/When/Then spacing

Organize test bodies with clear visual separation between setup, action, and assertions. Blank lines between sections are sufficient — no comments needed.

```go
func TestService_CreateOrder(t *testing.T) {
    svc := defaultService()
    items := []cart.LineItem{banana(2)}

    order, err := svc.CreateOrder(items)

    require.NoError(t, err, "expected order creation to succeed")
    require.Equal(t, 2, order.ItemCount, "expected order to contain all items")
}
```

For longer multi-step tests (e.g. E2E, integration), each step may have its own When/Then pair. Separate these with blank lines. For complex multi-step tests, consider a named step helper to scope and label each phase.

---

#### Rule 10: `require.*` over `assert.*`

Use `require.*` by default. It stops the test immediately on failure, which prevents confusing cascading failures from subsequent assertions operating on invalid state. Use `assert.*` only when you explicitly want to collect multiple independent failures in a single test run — this is rare.

```go
// BAD — test continues after first failure, second error is misleading
assert.NoError(t, err)
assert.Equal(t, 2.0, result.TotalAmount) // runs even if err != nil

// GOOD — stops immediately, failure is clear
require.NoError(t, err, "expected calculation to succeed")
require.Equal(t, 2.0, result.TotalAmount, "expected total to match")
```

---

#### Rule 11: Use `t.Helper()` in test helpers

Any function called from a test that calls `t.Fatal`, `t.Error`, `require.*`, or `assert.*` must call `t.Helper()` as its first line. This makes failure output point at the test case, not the helper.

```go
// BAD — failure points at this function, not the test case
func totals(want float64) func(*testing.T, *Result) {
    return func(t *testing.T, r *Result) {
        require.Equal(t, want, r.Total)
    }
}

// GOOD
func totals(want float64) func(*testing.T, *Result) {
    return func(t *testing.T, r *Result) {
        t.Helper()
        require.Equal(t, want, r.Total, "expected total to match")
    }
}
```

---

#### Rule 12: Assertion messages with "expected" phrasing

Use the message parameter in `require.*`/`assert.*` to explain the intent. Phrase as "expected X to Y" — not "should Y" or "X should Y". The message describes what was expected and didn't happen.

```go
// BAD — no message, or "should" phrasing
require.Equal(t, 2.0, result.TotalAmount)
require.Equal(t, 2.0, result.TotalAmount, "total should include both items")

// GOOD — "expected" phrasing
require.Equal(t, 2.0, result.TotalAmount, "expected total to include both items")
```

This replaces the need for section comments in the assertion block. The assertions document themselves, and the message appears in failure output.

---

## Additional patterns

### Interface compliance tests

When a storage interface (or any boundary interface) has multiple implementations — e.g., an in-memory map for unit tests, PostgreSQL for production, a file-based store for local dev — write a shared compliance suite that verifies all implementations behave identically. The suite is an exported test function that accepts a factory for creating fresh instances:

```go
func StorageTest(t *testing.T, ctx context.Context, storeFactory func() myapp.Storage) {
    t.Run("Save", func(t *testing.T) {
        t.Run("persists the item", func(t *testing.T) {
            store := storeFactory()
            item := a.Item().Build()

            require.NoError(t, store.Save(ctx, item))
        })
    })
    // ... Get, All, Delete scenarios
}

// Each implementation wires itself in:
func TestMemoryStore(t *testing.T) {
    StorageTest(t, context.Background(), func() myapp.Storage {
        return storage.NewMemoryStore()
    })
}
```

For the full pattern — standard scenarios, infrastructure wiring, and structure conventions — see `references/compliance-tests.md`.

---

## Argument handling (review mode)

Interpret `$ARGUMENTS` as follows:

1. **File path** (e.g. `internal/server/server_test.go`) — review that file
2. **Package path** (e.g. `./internal/server/...`) — find all `*_test.go` files in that package
3. **Blank / empty** — auto-detect: run `git diff --name-only HEAD` and collect all `*_test.go` files from the output. If none found, run `git diff --name-only HEAD~1` instead. If still none, ask the user which files to review.

## Execution steps (review mode)

### Step 1: Collect files

Based on the argument, collect:
- **Test files**: all `*_test.go` files to review
- **Implementation files**: for each test file, find the corresponding non-test `.go` files in the same directory (needed to evaluate coordinator/collaborator patterns)

Read all collected files.

### Step 2: Determine review scope

By default, review **only changed or added code**. Use `git diff` to identify which lines are new or modified in the test files. This avoids wasting time re-reviewing unchanged code.

- **Changed/added lines**: Evaluate all rules against this code. This is the primary review target.
- **Unchanged code in the same file**: Read for context (existing helpers, test structure), and flag violations if noticed, but don't exhaustively audit unchanged code.
- **Full file review**: Only when explicitly asked (e.g., `--all` flag) or when there are no changes detected (meaning the user wants a full review of existing code).

### Step 3: Classify and evaluate

For every test file:

1. **Classify each test**: Is it testing business logic or coordination? If coordination, read and apply `references/mocks.md`.
2. **Evaluate each rule**: Only report actual violations found in the code. Do not report rules that are followed correctly.

Think carefully about context — not every pattern is a violation in every situation.

### Step 4: Output

Keep the review concise. Every sentence should either identify a problem or show how to fix it. Do not echo the rules back, explain what the rules are for, or add preamble.

**Files reviewed**: List files and review scope (changed-only or full) in a single line or short list.

**Violations**: Group by severity — **Structural**, **Readability**, **Style**. Omit any severity level with no violations.

For each violation, use this format:

> **Rule N: [name]** — `file:line`
> [What's wrong + concrete fix or code snippet]

That's it. No summaries of what each severity level means, no restating rules that were followed, no closing paragraphs. If there are no violations, say "No violations found." and stop.
