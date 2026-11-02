---
name: feedback
description: "Records the session's pushbacks against the workflow skill they concern, as beads in the skills repo, so a correction outlives the session. Trigger when the user writes /feedback. Capture runs once, over the whole session so far, and files without asking for confirmation."
---

# Feedback

Your job is to keep a correction the user made from being lost when
the session ends. Review the whole session once, file each item, and
do not ask the user to confirm them: confirming slows closing the
session, and deciding what to keep happens in a later pass over the
filed items, which wants every raw example with its full nuance.

## What counts as an item

- A pushback the user made: they rejected or corrected what a workflow
  skill proposed or did.
- A defect observed in a run, with what it cost: a restart, a stopped
  story, a question that should not have reached the user.

An improvement idea of your own, with no observed cost, is not an item
and is not filed. Agreement is not a pushback: an approval of what
the skill proposed ("Looks right, continue") files nothing. A session with no items files nothing.

The skill an item concerns is the workflow skill loaded when the
pushback was made, by its name without the plugin prefix:
`story-definition`, not `workflow:story-definition`.

## Where it goes

The target is the repo in `FEEDBACK_REPO` when it is set, else
`$HOME/workspace/skills--private`. Reach it with `bd -C`, from
wherever the session runs:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" <args>
```

The real target lies outside the session's working directory, so
those calls need `dangerouslyDisableSandbox: true`. A target under the
session scratchpad works inside the sandbox.

## Filing

File one open task bead per pushback, labeled `feedback` and
`area:<skill-name>`, with no other label. The title is the constraint
the user's words imply, read aloud: what to do and where it applies,
so it can be followed without reading more ("Make story one a working
slice in the Skeleton phase").

The description holds these lines, in this order:

```
Skill: <skill-name>
Situation:
  Step: <the phase, section or checklist item it arose in>
  Proposed: <what the skill proposed or did, quoting a named item as worded>
  User said: "<the user's words, verbatim>"
```

Write the description to a file in the session scratchpad with the
Write tool, one file per bead, and pass it as a file, so the user's
words never pass through the shell: a line in them that matched a
heredoc terminator would end it early and run the rest as shell. Only
the title, which you wrote, goes on the command line:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" create \
  "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels 'feedback,area:<skill-name>' \
  --body-file <scratchpad file holding the description>
```
