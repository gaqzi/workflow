# `a.*` Test Builder Pattern

Detailed reference for creating and using shared test builders. See the
Factories section in `SKILL.md` for when a factory graduates to a
builder, and `conventions.md` for the options pattern it grows out of.

## The `test/a/` package convention

Place shared builders in a `test/a/` package. The package name `a` makes
test code read naturally:

```go
review := a.Review().IsValid().IsSaved().Build()
cause := a.ContributingCause().WithName("Third Party Outage").Build()
```

The `a.` prefix reads like an article — "a review", "a contributing
cause". This also gives excellent IDE discoverability: type `a.` and see
all available builders.

______________________________________________________________________

## Builder anatomy

### Struct and constructor

```go
type BuilderReview struct {
    review reviewing.Review
}

func Review() *BuilderReview {
    return (&BuilderReview{}).IsValid().IsSaved()
}
```

The constructor calls the most common concerns so that
`a.Review().Build()` returns a usable, realistic object. Tests that need
specific states override from there.

### Concern methods

Concern methods set groups of related fields to put the object into a
meaningful state. Name them as adjectives or state descriptions:

- **`IsValid()`** — sets all required/validated fields to passing
  values. Does NOT set persistence fields (ID, timestamps).
- **`IsSaved()`** — sets a static ID and timestamps, representing an
  object that has been persisted.
- **`IsNotSaved()`** — clears ID and timestamps, representing a new
  unsaved object.
- **`IsInvalid()`** — returns the object in a state that fails
  validation (typically zeroed out).

```go
func (b *BuilderReview) IsValid() *BuilderReview {
    b.review.URL = "https://example.com/reviews/1"
    b.review.Title = "Something"
    b.review.Description = "At the bottom of the sea"
    return b
}

func (b *BuilderReview) IsSaved() *BuilderReview {
    b.review.ID = uuid.MustParse("0193dd86-b07e-7e73-a77e-724bee1fa176")
    b.review.CreatedAt, _ = time.Parse(time.RFC3339, "2024-12-17T18:50:02Z")
    b.review.UpdatedAt = b.review.CreatedAt
    return b
}

func (b *BuilderReview) IsNotSaved() *BuilderReview {
    b.review.ID = uuid.Nil
    b.review.CreatedAt = time.Time{}
    b.review.UpdatedAt = time.Time{}
    return b
}
```

Concerns are composable — `IsValid().IsSaved()` gives a valid, persisted
object. `IsValid().IsNotSaved()` gives a valid object ready to be saved
for the first time.

**Start with panicking stubs** for concerns you haven't implemented yet:

```go
func (b *BuilderItem) IsApproved() *BuilderItem {
    panic("BuilderItem.IsApproved() not implemented")
}
```

This forces you to implement the concern when you first need it, rather
than guessing.

### `With*` field modifiers

One method per field that tests commonly need to customize:

```go
func (b *BuilderReview) WithID(id uuid.UUID) *BuilderReview {
    b.review.ID = id
    return b
}

func (b *BuilderReview) WithURL(url string) *BuilderReview {
    b.review.URL = url
    return b
}
```

Add `With*` methods as tests need them. **If you find yourself
constructing raw struct literals in a test because the builder is
missing a `With*` method, add the method** — don't work around the
builder.

### `Modify()` escape hatch

For rare one-off customizations that don't warrant a named method:

```go
func (b *BuilderReview) Modify(fns ...func(r *reviewing.Review)) *BuilderReview {
    for _, fn := range fns {
        fn(&b.review)
    }
    return b
}
```

If you find yourself using `Modify()` for the same field across multiple
tests, extract it into a `With*` method.

### `Build()`

Returns the final constructed object. No `*testing.T` parameter —
builders are pure data construction, not assertion.

```go
func (b *BuilderReview) Build() reviewing.Review {
    return b.review
}
```

### No comments on builder methods

Builder methods are self-documenting through their names. Don't add doc
comments.

______________________________________________________________________

## Composing nested builders

When a domain object contains other domain objects, create separate
builders and compose them:

```go
// Nested builder for a relationship
type BuilderBoundCause struct {
    bc reviewing.BoundCause
}

func BoundCause() *BuilderBoundCause {
    return &BuilderBoundCause{bc: reviewing.BoundCause{
        ID:    uuid.MustParse("0194abcd-1234-7000-8000-000000000001"),
        Cause: ContributingCause().Build(),
        Why:   "because things happen",
    }}
}

func (b *BuilderBoundCause) WithCause(c contributing.Cause) *BuilderBoundCause {
    b.bc.Cause = c
    return b
}

func (b *BuilderBoundCause) Build() reviewing.BoundCause {
    return b.bc
}
```

The parent builder accepts built child objects:

```go
func (b *BuilderReview) WithContributingCause(causes ...reviewing.BoundCause) *BuilderReview {
    b.review.BoundCauses = causes
    return b
}

// Usage — reads as a specification
review := a.Review().
    WithContributingCause(
        a.BoundCause().WithCause(a.ContributingCause().WithName("DNS Failure").Build()).Build(),
    ).
    Build()
```

______________________________________________________________________

## Static UUIDs

Use static UUIDs for reproducibility. Each builder should have its own
unique static UUID so that objects are distinguishable in test output:

```go
func (b *BuilderReview) IsSaved() *BuilderReview {
    b.review.ID = uuid.MustParse("0193dd86-b07e-7e73-a77e-724bee1fa176")
    // ...
}

func (b *BuilderCause) IsSaved() *BuilderCause {
    b.review.ID = uuid.MustParse("0193ddee-c2e6-72d6-ad36-9d4cee8a5e2f")
    // ...
}
```

When you need a random UUID in tests (e.g., for uniqueness), provide a
helper:

```go
func UUID() uuid.UUID {
    return uuid.Must(uuid.NewV7())
}
```

______________________________________________________________________

## Smell: raw struct literals

If a builder exists for a type and you're constructing that type with a
raw struct literal in a test, that's a smell:

```go
// SMELL — builder exists but not used. What fields matter here?
expected := reviewing.Review{ID: id, URL: "http://example.com/"}

// BETTER — builder shows only what changed
expected := a.Review().WithID(id).WithURL("http://example.com/").Build()
```

The builder version is clearer because it starts from known defaults and
only shows the override. If the `With*` method doesn't exist, add it to
the builder rather than falling back to raw struct literals.

______________________________________________________________________

## Creating a new builder

When creating a builder for a new domain type:

01. Create the file in `test/a/<entityname>.go`
02. Define the `Builder<EntityName>` struct holding the entity
03. Create the constructor that calls `IsValid().IsSaved()` (or whatever
    the common default concerns are)
04. Implement `IsValid()` — set all required/validated fields
05. Implement `IsSaved()` — set a static UUID and timestamps
06. Implement `IsNotSaved()` — clear persistence fields
07. Add `With*` methods for fields that tests will commonly customize
08. Add `Modify()` for the escape hatch
09. Add `Build()` to return the entity
10. Add `IsInvalid()` if tests need to verify validation failures
