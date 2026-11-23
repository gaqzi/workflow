---
name: rex-review
description: Show a long text to the human in a Rex tab beside the session instead of printing it, and get their notes back as their next message. Use when a plan, design, diff summary or other long output needs the human's review and feedback, and the session runs inside Rex.
---

# Review in a Rex tab

Put a long text where the human reads it beside the session, so it stays
out of your context. Their notes come back as their next message.

## Open a review

1. Write the text to a file.
2. Run the helper with the file and a thread text that names the story.
   The helper is scripts/review in this skill's folder. Use its absolute
   path (this skill's base directory plus /scripts/review), never a
   relative path or ~.

   ```
   <absolute path>/scripts/review open <file> --thread "<story id>: <what is reviewed>"
   ```

   To open a review, call only this helper; never call rex
   yourself.
3. Exit 0: end the turn with no further tool calls, because the human's
   notes are submitted as your next prompt and must meet an idle prompt.
   Do not wait or poll. The notes arrive as the human's next message,
   headed by the thread text.
4. Non-zero exit: show the text as you would have without this skill.

## When the answer arrives

- Notes: act on them. When they give no clear answer to a question in the
  reviewed text, ask the human again instead of guessing.
- The notice `review: aborted, no notes`: stop. Ask the human what to do
  next before you act on the reviewed text.

## Settings, once

When the helper call is blocked or asks for permission, tell the human,
once per session, to add this to their user settings. Do not edit
settings yourself. A blocked call also follows step 4. `P` is the
helper's absolute path with the plugin version folder replaced by a
literal `*`:

```json
{"sandbox":{"excludedCommands":["P","P *"]},"permissions":{"allow":["Bash(P)","Bash(P *)"]}}
```

For example `P` is
`/Users/<you>/.claude/plugins/cache/<marketplace>/workflow/*/skills/rex-review/scripts/review`.
Write it absolute, never with `~`: an exclusion with `~` does not match a
call by absolute path.

Remote Control: a one-time step for the human, not for you. The human turns
on Remote Control in Rex (Settings, under Rex Server). The jump key `gc` in
the review notes window needs it; without it, vim shows `review: cannot show
pane P; turn on Remote Control in Rex Settings, under Rex Server`.
