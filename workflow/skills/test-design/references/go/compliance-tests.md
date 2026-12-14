# Interface Compliance Tests

A pattern for testing that multiple implementations of an interface
behave identically.

The canonical example is **storage**. You define a `Storage` interface,
then implement it multiple ways — an in-memory map for fast unit tests,
PostgreSQL for production, maybe a file-based store for local dev. Each
implementation has different internals but must behave the same from the
outside: saving an item and getting it back should work identically
whether the data lives in a `map[uuid.UUID]T`, a database table, or a
JSON file on disk. A compliance suite encodes that "behave the same"
expectation once and runs it against every implementation.

## The pattern

Define an **exported test function** that accepts a factory. Each call
to the factory returns a fresh, isolated instance. The test function
exercises the full expected behavior — every operation, every error case
— using only the public interface.

```go
package storage_test

func StorageTest(t *testing.T, ctx context.Context, storeFactory func() myapp.Storage) {
    t.Run("Save", func(t *testing.T) {
        t.Run("returns an error when ID is not set", func(t *testing.T) {
            store := storeFactory()
            item := a.Item().IsValid().IsNotSaved().Build()

            err := store.Save(ctx, item)

            require.Error(t, err, "expected save to fail without an ID")
        })

        t.Run("persists the item", func(t *testing.T) {
            store := storeFactory()
            item := a.Item().IsValid().IsSaved().Build()

            err := store.Save(ctx, item)

            require.NoError(t, err, "expected save to succeed")
        })
    })

    t.Run("Get", func(t *testing.T) {
        t.Run("returns a not-found error when the item does not exist", func(t *testing.T) {
            store := storeFactory()

            _, err := store.Get(ctx, uuid.Nil)

            require.Error(t, err, "expected get to fail for missing item")
            var notFound *storage.NotFoundError
            require.ErrorAs(t, err, &notFound, "expected a typed not-found error")
        })

        t.Run("returns a previously saved item", func(t *testing.T) {
            store := storeFactory()
            item := a.Item().IsValid().IsSaved().Build()
            require.NoError(t, store.Save(ctx, item))

            actual, err := store.Get(ctx, item.ID)

            require.NoError(t, err, "expected get to succeed")
            require.Equal(t, item, actual, "expected the retrieved item to match what was saved")
        })
    })

    t.Run("All", func(t *testing.T) {
        t.Run("returns an empty slice when nothing is stored", func(t *testing.T) {
            store := storeFactory()

            items, err := store.All(ctx)

            require.NoError(t, err, "expected all to succeed")
            require.Empty(t, items, "expected no items in an empty store")
        })

        t.Run("returns all saved items", func(t *testing.T) {
            store := storeFactory()
            item1 := a.Item().WithID(a.UUID()).Build()
            item2 := a.Item().WithID(a.UUID()).Build()
            require.NoError(t, store.Save(ctx, item1))
            require.NoError(t, store.Save(ctx, item2))

            items, err := store.All(ctx)

            require.NoError(t, err, "expected all to succeed")
            require.Len(t, items, 2, "expected both items returned")
        })
    })
}
```

______________________________________________________________________

## Wiring concrete implementations

Each implementation provides a thin test that plugs its constructor into
the shared suite:

```go
// In the same package as the shared suite, or alongside the implementation
func TestMemoryStore(t *testing.T) {
    StorageTest(t, context.Background(), func() myapp.Storage {
        return storage.NewMemoryStore()
    })
}
```

For implementations that need infrastructure (database, container):

```go
func TestPostgresStore(t *testing.T) {
    ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
    t.Cleanup(cancel)

    connStr, cleanup := startPostgres(ctx, t)
    t.Cleanup(cleanup)

    StorageTest(t, ctx, func() myapp.Storage {
        return storage.NewPostgresStore(connStr)
    })
}
```

______________________________________________________________________

## Why a factory, not a shared instance

Each test case calls `storeFactory()` to get a fresh store. This
ensures:

- **Test isolation** — no state leaks between test cases
- **Parallel safety** — each test can run independently
- **Clear setup** — each test starts from a known empty state

______________________________________________________________________

## Standard scenarios to cover

For a typical CRUD storage interface, the compliance suite should test:

| Operation  | Scenarios                                                         |
| ---------- | ----------------------------------------------------------------- |
| **Save**   | Missing required fields (ID), successful persist, update existing |
| **Get**    | Not found (typed error), retrieve after save                      |
| **All**    | Empty store, single item, multiple items, ordering                |
| **Delete** | Not found, successful delete, verify removal                      |

Not every interface has all operations. Test what the interface
declares.

______________________________________________________________________

## When to use this pattern

- You have an interface with **two or more implementations** (or plan
  to)
- The implementations must be **behaviorally interchangeable**
- The interface is a **boundary** (storage, external service adapter)

Don't use this for interfaces with a single implementation — just test
the implementation directly. Extract the shared suite when the second
implementation arrives.

______________________________________________________________________

## Structure conventions

- Place the shared suite in the same package as the interface, in a
  `storage_test.go` file (or `<domain>_storage_test.go`)
- Name the function `<Interface>Test` (e.g., `StorageTest`,
  `TriggerStorageTest`)
- Use `t.Run` to group by operation, then by scenario
- Follow the same test naming, assertion, and builder rules from the
  core skill
