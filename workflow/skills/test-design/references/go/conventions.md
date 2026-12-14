# Go conventions

How the concepts in `SKILL.md` are spelled in Go. Read this before
writing or reviewing a Go test. Deeper references, read when the
situation calls for them:

- `mocks.md`: sociable tests. Read when the code under test has
  collaborators.
- `builders.md`: the `a` package of fluent builders. Read when creating
  or reviewing one.
- `compliance-tests.md`: one suite run against several implementations
  of an interface. Read when testing an interface with more than one
  implementation.

Test files match `*_test.go`.

## Mapping

| Concept                | Go                                                                |
| ---------------------- | ----------------------------------------------------------------- |
| Overrides factory      | options function: `defaultCalculator(withTaxRates(x))`            |
| Fluent builder         | `a.Item().Banana().WithDiscount(d).Build()` in package `test/a`   |
| Scenario               | option bundle or builder method: `a.Review().IsValid().IsSaved()` |
| Whole-state comparison | `require.Equal(t, want, got, "expected ...")`                     |
| Table                  | slice of cases with `t.Run`, strategy functions in the struct     |
| Mock                   | `testify/mock` with `.Test(t)`, or a function type                |
| Retrying comparison    | `require.Eventually`                                              |

### Options function

The overrides form in Go. Lives in the test file.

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

### Error plus state

A Go result is a value and an error. A table case therefore holds two
strategy functions, `assertError` and `assertResult`, and both are
always called. This is the one place two assertions stand in for one
comparison. The result assertion still compares the whole value.

```go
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
            items:        nil,
            assertError:  noError,
            assertResult: equals(a.Result().Empty().Build()),
        },
        {
            name:         "an unknown tax rate returns an error",
            calculator:   defaultCalculator(withTaxRates(cart.NewStaticTaxRates())),
            items:        []cart.LineItem{a.Item().Banana().Build()},
            assertError:  isUnknownTaxRate,
            assertResult: equals(nil),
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

func noError(t *testing.T, err error) {
    t.Helper()
    require.NoError(t, err)
}

func isUnknownTaxRate(t *testing.T, err error) {
    t.Helper()
    require.ErrorIs(t, err, &cart.UnknownTaxRate{})
}

func equals(want *cart.Result) func(*testing.T, *cart.Result) {
    return func(t *testing.T, got *cart.Result) {
        t.Helper()
        require.Equal(t, want, got, "expected result to match")
    }
}
```

## Rules

1. **`package foo_test`.** Tests go through the public API. Testing
   unexported code is acceptable in an `internal/` package where it is
   public, or as a noted deliberate choice.

2. **`Test<Type>_<Method>`** for the outer function. Subtest names are
   the sentences `SKILL.md` asks for; the outer name gives the context,
   so the subtest says only what is unique about the case.

3. **`require.*` over `assert.*`.** `require` stops on the first
   failure, which keeps later assertions from reporting nonsense on
   invalid state. `assert` only when deliberately collecting independent
   failures.

4. **`t.Helper()`** first in every function that calls `t.Fatal`,
   `t.Error`, `require.*`, or `assert.*`, so failures point at the case.

5. **Messages say "expected X to Y".** Not "should". The message carries
   the intent, which is why no section comments are needed.

6. **Non-deterministic fields.** Inject a clock or id source. When that
   is impractical, assert the field differs, copy it over, then compare
   the whole value:

   ```go
   require.NotEqual(t, want.UpdatedAt, got.UpdatedAt, "expected UpdatedAt to be touched")
   got.UpdatedAt = want.UpdatedAt
   require.Equal(t, want, got, "expected result to match")
   ```

7. **Raw struct literal where a builder exists** is a smell. Use the
   builder or add the missing `With*` method.

## Interface compliance

When an interface has several implementations, write one exported suite
that takes a factory and run it from each implementation's test:

```go
func StorageTest(t *testing.T, ctx context.Context, newStore func() myapp.Storage) {
    t.Run("Save", func(t *testing.T) {
        t.Run("persists the item", func(t *testing.T) {
            store := newStore()
            item := a.Item().Build()

            require.NoError(t, store.Save(ctx, item))
        })
    })
}

func TestMemoryStore(t *testing.T) {
    StorageTest(t, context.Background(), func() myapp.Storage {
        return storage.NewMemoryStore()
    })
}
```

The full pattern is in `compliance-tests.md`.
