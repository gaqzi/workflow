# Mock Rules for Coordinator Tests

These rules apply when the code under test is a **coordinator** — an object that calls other objects, passes data between them, and handles their errors. If you're testing business logic (pure computation), these rules don't apply — use real inputs and outputs instead.

## The core principle

**Mock ALL direct collaborators or none.** Mixing real and mocked collaborators is the root cause of most mock pain. When the real logic changes, you end up chasing cascading failures updating mock return values across your codebase.

---

## Rules

### Mock Rule 1: Only mock for coordination, never for business logic

Business logic (pure computation, no side effects) is tested with real inputs/outputs — no mocks. Coordination (calling other objects, passing outputs around) is tested with mocks.

```go
// BAD — mocking inside a pure calculation
func TestLineItem_TotalPrice(t *testing.T) {
    mockTax := new(mockTaxCalc)
    mockTax.On("Rate", 0.12).Return(0.1071)
    item := LineItem{Price: 1, Quantity: 2, TaxCalc: mockTax}

    require.Equal(t, 2.0, item.TotalPrice())
}

// GOOD — TotalPrice is business logic, test with real values
func TestLineItem_TotalPrice(t *testing.T) {
    item := LineItem{Price: 1, Quantity: 2}

    require.Equal(t, 2.0, item.TotalPrice())
}
```

If you find yourself needing a mock to test a computation, the design is mixing concerns and should be refactored.

---

### Mock Rule 2: Mock ALL direct collaborators or none

In a coordinator test, every collaborator must be a mock. Mixing real and mocked collaborators means logic changes in the real one cascade failures into this test.

```go
// BAD — real filter + mocked report = mixed collaborators
report := NewCommentsReport(FilterOnlySurveyComments, mockReportOutput)

// GOOD — both collaborators mocked
report := NewCommentsReport(mockFilter, mockReportOutput)
```

This is the single most common source of mock pain. It often happens because you started with everything real and gradually mocked things out as maintenance got harder. The fix is to be intentional from the start: if you're testing coordination, everything is mocked.

---

### Mock Rule 3: Mock direct collaborators, not transitive dependencies

Don't reach past your collaborator to mock its internal dependency. Mock the collaborator itself. If you're passing a mock into a constructor that isn't your direct dependency, you know too much about that collaborator's internals.

```go
// BAD — reaching into catalog's and offers' internals
s := cart.NewService(
    catalog.NewService(mockCatalogFetcher),
    offers.NewService(mockOffersFetcher),
)

// GOOD — mock the direct collaborators of cart.Service
s := cart.NewService(mockCatalogService, mockOffersService)
```

---

### Mock Rule 4: Coordinator test count heuristic — investigate if significantly above ~2 tests per collaborator

For a coordinator with N collaborators, roughly 2N tests is typical (one happy path, one error per collaborator). If you significantly exceed this, investigate — it usually means business logic has leaked into the coordinator.

```
Collaborators: filter, report, store
Expected: ~6 tests
Actual: 15 → SMELL: investigate whether computation is mixed with coordination
```

This is a heuristic, not a hard ceiling. A collaborator with multiple distinct error modes may legitimately need more tests. But "15 tests for 3 collaborators" warrants a design review.

---

### Mock Rule 5: Max 3–4 collaborators per coordinator

More than 3–4 dependencies suggests some collaborators are tightly coupled and should be combined, or that the coordinator is doing too much.

---

## Coordinator smells

These are patterns in production code that make coordinator tests painful. When you see them during a review, flag them — they indicate business logic is leaking into coordination.

### Smell 1: If-statements beyond error handling

In a coordinator, the only acceptable `if` is `if err != nil`. Other conditionals mean business logic has leaked into the coordination layer.

```go
// BAD — filtering logic in coordinator
func (r *CommentReport) Create(comments []Comment, out io.Writer) error {
    var kept []Comment
    for _, c := range comments {
        if c.Author != "World" { // ← business logic leaked in
            continue
        }
        kept = append(kept, c)
    }
    return r.report(out, kept)
}

// GOOD — filtering extracted to collaborator
func (r *CommentReport) Create(comments []Comment, out io.Writer) error {
    comments = r.filter(comments)
    return r.report(out, comments)
}
```

---

### Smell 2: Collaborating with passed-in objects

If a coordinator calls methods on an argument (beyond reading fields), that argument is a hidden collaborator. Extract the behavior into a named, injectable dependency so it can be tested separately and mocked in the coordinator test.

```go
// BAD — calling methods on the passed-in review
// This is hidden coordination: the coordinator depends on Review's
// internal behavior but doesn't declare it as a collaborator
func (s *Service) Save(ctx context.Context, review Review) error {
    review.updateTimestamps()
    return s.store.Save(ctx, review)
}

// GOOD — extract the behavior into a function type collaborator
// PrepareBeforeSave encapsulates the pre-save logic (validation,
// timestamps, etc.) and is testable independently
type PrepareBeforeSave func(Review) Review

func (s *Service) Save(ctx context.Context, review Review) error {
    review = s.prepareBeforeSave(review)
    return s.store.Save(ctx, review)
}

// The real implementation is a standalone function that owns the logic
func DefaultPrepareBeforeSave(review Review) Review {
    review.UpdatedAt = time.Now()
    if review.CreatedAt.IsZero() {
        review.CreatedAt = review.UpdatedAt
    }
    return review
}

// In production wiring:
svc := NewService(store, DefaultPrepareBeforeSave)

// In coordinator tests: mock it as a simple function
preparer := func(r Review) Review { return r } // just pass through
svc := NewService(mockStore, preparer)
```

The key insight: by making `PrepareBeforeSave` a function type, the logic lives in `DefaultPrepareBeforeSave` which is tested as business logic (with real inputs/outputs, no mocks). The coordinator test only verifies that `prepareBeforeSave` was called and its result was passed to the store.

---

### Smell 3: Global/package-level collaborators

Global dependencies are hidden collaborators that can't be mocked. Inject them instead.

```go
// BAD — validate is a package-level dependency
func (s *Service) Save(ctx context.Context, review Review) error {
    if err := validate.Struct(ctx, review); err != nil { return err }
    return s.store.Save(ctx, review)
}

// GOOD — validator is an injected collaborator
func (s *Service) Save(ctx context.Context, review Review) error {
    if err := s.validator.Validate(ctx, review); err != nil { return err }
    return s.store.Save(ctx, review)
}
```

**Exception**: Logging and metrics — and only those two — are acceptable as globals in coordinators because the trade-off of injecting them rarely pays off. Every other global dependency must be injected. "The scope is small" or "it's only used here" is not a valid reason to keep a global — the point is testability and explicit dependencies, not scope size.

---

## Mock style

### Prefer function types for single-method dependencies

When a dependency has only one method, a function type is simpler than an interface. Less boilerplate to mock, less ceremony to implement.

```go
// VERBOSE — interface for one method
type CatalogFetcher interface {
    Fetch(code string) (Product, error)
}

// SIMPLER — function type
type CatalogFetcher func(code string) (Product, error)

// Mocking is just an inline function:
fetcher := func(code string) (Product, error) {
    return Product{Code: "banana"}, nil
}
```

### Use `mock.Test(t)` with testify mocks

When using `testify/mock`, always call `.Test(t)` after creating the mock. Without it, unexpected calls cause panics instead of clean test failures.

```go
// BAD — unexpected calls will panic
m := new(mockService)
m.On("Fetch", "banana").Return(Product{}, nil)

// GOOD — unexpected calls become test failures
m := new(mockService)
m.Test(t)
m.On("Fetch", "banana").Return(Product{}, nil)
```

### Builder pattern for complex mock setups

For coordinators with several collaborators or multi-step interactions, raw `.On()` calls become unreadable fast. Use a builder that reads as a sequence of events — what happened, in what order, and what was the outcome. This is the same principle as the `a.*` builders for domain objects (see Rule 7 in SKILL.md), applied to coordinator test setup.

**When to use**: inline mocks are fine for 1–2 simple collaborators. Reach for a builder when the mock setup obscures what the test is actually verifying.

Simple case — the service got a review, then getting the trigger failed:

```go
service := newService().
    getReview(review).
    getTriggerFail().
    Build(t)

result, err := service.Execute(ctx, review.ID)

require.ErrorIs(t, err, reviewing.ErrTriggerNotFound, "expected trigger lookup failure to propagate")
```

Complex case — the full happy path with data flowing through multiple collaborators:

```go
service := newService().
    getReview(review).
    getTrigger(review.BoundTriggers[0].Trigger).
    updateBoundTriggerAction(review, updatedTrigger).
    saveAction(review).
    saveReview((func(r reviewing.Review) reviewing.Review {
        r.BoundTriggers[0] = updatedTrigger
        return r
    })(review)).
    Build(t)

result, err := service.Execute(ctx, review.ID)

require.NoError(t, err, "expected full execution to succeed")
require.Equal(t, expectedResult, result, "expected result to reflect updated trigger")
```

The builder reads as a story: get a review, get its trigger, update the bound trigger action, save the action, save the modified review. Each step encodes both which collaborator is called and what data it receives or returns.

Implementation sketch:

```go
type serviceBuilder struct {
    reviewStore   *mockReviewStore
    triggerStore  *mockTriggerStore
    actionStore   *mockActionStore
}

func newService() *serviceBuilder {
    return &serviceBuilder{
        reviewStore:  new(mockReviewStore),
        triggerStore: new(mockTriggerStore),
        actionStore:  new(mockActionStore),
    }
}

func (b *serviceBuilder) getReview(r reviewing.Review) *serviceBuilder {
    b.reviewStore.On("Get", r.ID).Return(r, nil)
    return b
}

func (b *serviceBuilder) getTriggerFail() *serviceBuilder {
    b.triggerStore.On("Get", mock.Anything).Return(triggers.Trigger{}, reviewing.ErrTriggerNotFound)
    return b
}

func (b *serviceBuilder) Build(t *testing.T) *reviewing.Service {
    b.reviewStore.Test(t)
    b.triggerStore.Test(t)
    b.actionStore.Test(t)
    return reviewing.NewService(b.reviewStore, b.triggerStore, b.actionStore)
}
```

`Build(t)` takes the testing.T so it can call `.Test(t)` on all mocks internally — unexpected calls become test failures, not panics.