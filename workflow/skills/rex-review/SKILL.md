---
name: rex-review
description: Show a long text to the human in a Rex tab beside the session instead of printing it, and get their notes back as their next message. Use when a plan, design, diff summary or other long output needs the human's review and feedback, and the session runs inside Rex.
---

# Review in a Rex tab

Put a long text where the human reads it beside the session, so it stays
out of your context. Their notes come back as their next message.

## Open a review

1. Write the text to a file. The file stands alone, since the human
   reads it in a tab without the session: it opens with each question
   it asks in full with its full options, then holds the text itself,
   never a path, line range or bare id in place of the text, and never
   what only the session said. At most one line comes before the
   questions.
2. Run the helper with the file and a thread text that names the story.
   The helper is scripts/review in this skill's folder. Use its absolute
   path (this skill's base directory plus /scripts/review), never a
   relative path or ~.

   ```
   <absolute path>/scripts/review open <file> --thread "<story id>: <what is reviewed>"
   ```

   The thread holds only letters, digits, spaces and `. , : - _ / # ' "`;
   leave other punctuation out (story titles often hold `?`, `!`, `&` or
   parentheses).

   To open a review, call only this helper; never call rex
   yourself.
   Run every helper command (open, held, release, replace) as the whole
   Bash call, with nothing chained to it (no `; echo`, `&&`, pipe,
   redirect, `cd` or `$(...)`): the sandbox exclusion matches only when
   every part of the call matches.
3. Exit 0: end the turn with no further tool calls, because the human's
   notes are submitted as your next prompt and must meet an idle prompt.
   Do not wait or poll. The notes arrive as the human's next message,
   headed by the thread text.
4. Non-zero exit: show the text as you would have without this skill.

## When the answer arrives

- Notes: act on them. When they give no clear answer to a question in the
  reviewed text, ask the human again instead of guessing.
- The notice `review: aborted, no notes`: stop. Ask the human what to do
  next before you act on the reviewed text. When the notice also ends with
  a held line (next bullet), ask first as well: run
  `<absolute path>/scripts/review held`,
  `<absolute path>/scripts/review release` and
  `<absolute path>/scripts/review replace` only after the human answers,
  and their answer decides which.
- Notes, or the abort notice, that end with a line starting `review: held`
  (`review: held <n> items for recheck; run review held`, or `held 1 item`
  for one): your other queued reviews are held until you recheck them
  against the notes. For the abort notice, the bullet above comes first.
  Run `<absolute path>/scripts/review held`. It prints one line per held
  item, `<id><TAB><thread><TAB><absolute file path>`, in queue order; an
  empty result ends the recheck. For each item do one of these:
  - The notes change nothing in it:
    `<absolute path>/scripts/review release <id>`.
  - The notes change it: write the rewritten text to a file (new or the
    same path), then
    `<absolute path>/scripts/review replace <id> <file>`. The thread stays
    the same.

  A released or replaced item opens at once when no review is open, else
  it waits its turn. End the turn after the last one, as when you open a
  review. These commands act only on items you queued.

## Settings, once

When the helper call is blocked or asks for permission, tell the human,
once per session, to add this to their user settings. Do not edit
settings yourself. A blocked call also follows step 4. Show it with the
helper's real absolute path from step 2 in all four places, its plugin version
folder replaced by a literal `*`, never a short name standing for the
path. For example, with the helper at
`/Users/ana/.claude/plugins/cache/acme/workflow/1.2.0/skills/rex-review/scripts/review`
you show:

```json
{"sandbox":{"excludedCommands":["/Users/ana/.claude/plugins/cache/acme/workflow/*/skills/rex-review/scripts/review","/Users/ana/.claude/plugins/cache/acme/workflow/*/skills/rex-review/scripts/review *"]},"permissions":{"allow":["Bash(/Users/ana/.claude/plugins/cache/acme/workflow/*/skills/rex-review/scripts/review)","Bash(/Users/ana/.claude/plugins/cache/acme/workflow/*/skills/rex-review/scripts/review *)"]}}
```

Write it absolute, never with `~`: an exclusion with `~` does not match a
call by absolute path.

Remote Control: a one-time step for the human, not for you. The human turns
on Remote Control in Rex (Settings, under Rex Server). The jump key `gc` in
the review notes window needs it, and so does the view moving to a review and
back; without it, vim (or the helper, on stderr) shows `review: cannot show
pane P; turn on Remote Control in Rex Settings, under Rex Server`.
