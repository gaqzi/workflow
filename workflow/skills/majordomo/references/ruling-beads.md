# Recording a ruling bead

An answer to a question a dispatch sent up goes to the ledger as
"Decisions" says, and close-out records it. Run `bd create`, then
`bd close`, in the project's beads, with no approval message: the bead
holds no agent wording to approve. It is type task; its title is the
question as it was asked; its description holds, in this order,
`Question:` the question as asked, `Options:` each option as put, one
per line, `Answer:` the user's words, verbatim, in quotes, `Picked:` the
option answered, quoted as put, only when the answer is "yes" or a pick,
`Why:` the user's why, verbatim, in quotes, or `Why: not given.`, and
`Story:` the bead id the question concerned, when there is one. Its
labels are `ruling`, `asked:<category>` (the nearest of the values
"Decisions" lists, never another), the area labels of the bead the
question concerned (with none, the `area:<area>` labels of the areas the
work touches), and any label the project's instructions require on every
bead. Only the user's own answer is recorded, a pick of the option you
suggested included: not a call you took, a landing yes with or without
an amendment, or an agent's ruling the user agreed to in reply to a
final report. A ruling bead the tracker refuses (its `bd create` or
`bd close` fails) is listed with its full text in your next message, and
nothing is retried.

User text reaches `bd` through a file, never the shell. Write the
description to the session scratchpad with the Write tool and pass it as
`--body-file`; the answer and the question may hold backticks, `$(` or
quotes that a shell would run or break on. Only the title goes on the
command line, through a quoted heredoc, as feedback does:

```bash
bd create "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels '<labels>' \
  --body-file <scratchpad file holding the description>
```

Then `bd close <id>`.
