# feedback: design record

For maintainers of this skill. Not referenced from SKILL.md, so agents
never load it. It is the current expected state of the skill: what it is
for, the rules in force and why, how it is judged. History is in git.

## Description (what and why)

Records each pushback the user makes in a session against the workflow
skill it concerns, as a bead in the skills repo, so a correction is made
once instead of repeated next session. It runs when the user's message
says "land the plane" (decision wf-zs6), in any session; `/feedback` is
the exception for a session that closes no other way. A point no text
covers, or covers only partly, is filed in the project it came up in,
labeled `feedback:uncovered`, with the text that covered it and a guess
at the tier its rule would belong to. The feedback review, on the user's
request, groups those beads across one or several projects and puts each
preference that came up three times to the user as a candidate rule. The
user wants to find the preferences no tenet or skill expresses yet, and
something that knows how to read them back when reviewing.

Goals, in priority order:

1. A pushback the user made is not lost when the session ends.
2. Each item lands against the skill it concerns, with the user's words
   verbatim, so the later pass has the raw example.
3. A preference no text covers is recorded where it can be collected,
   and the review can tell when it has recurred.
4. Capture costs the user nothing at the close of a session.

Non-goals:

- Writing or applying a rule. The review proposes candidates, and its
  only write is a close the user approved of a bead shipped text already
  covers; the rule is the user's to make.
- Moving an item between repos. The user moves a `feedback:uncovered`
  bead to the skills repo or an engineering skill's repo by hand when
  reviewing.
- Filing items as they arise; capture runs once per trigger.
- Asking the user to confirm items, except a generic item that may not
  be clear later (see Decisions).
- Remote sync of the target (no `bd dolt push`).

## Design (how)

### Decisions

- Trigger: "land the plane" in the user's message, read only as the
  session closing (wf-zs6 defines the phrase; this skill does not). It
  fires whichever skills the session loaded, a dispatch included:
  dispatch has no trigger of its own and its report still lists the same
  ruling. `/feedback` is the stated exception. While a dispatch chain is
  still running the run files the pushbacks made so far; a later run in
  the session covers only what came after the previous run. A run a
  skill starts by loading feedback at its own handoff
  (story-definition's) counts as a run for that rule.
- Capture runs once per trigger, over the session so far, without
  confirmation. Asking would slow closing the session, and the later
  processing pass wants many raw examples with their full nuance;
  deciding what to keep belongs to that pass, not to capture.
- What counts as an item: a pushback the user made on what a workflow
  skill or the agent proposed or did (a correction of plain agent work
  is an uncovered or project item, since no skill text covers it), or a
  defect observed in a run with what it cost (a restart, a stopped
  story, a question that should not have reached the user, a step
  stopped, redone or gone wrong because of a skill's text, however
  small). An agent's own improvement idea with no observed cost is not
  filed. The observed cost is what makes an item worth a rule; an idea
  with none gives the later pass nothing to weigh. This narrows capture;
  it adds no confirmation step. An explicit agreement with a suggestion
  of the agent's that no text covers (the user's words pick or name it)
  is also an item, always uncovered with `Covers: none`: the user chose
  it over scoring every response, as a cheaper way to surface the
  preferences no tenet states. An approval the user changed or added to
  ("yes, but tag the commit") is also an item, filed like a pushback: an
  amendment is the user correcting something a rule should settle
  (decision wf-f8qc), and the repeats show which rule is missing. A
  plain approval (of what a text covers, or a go-ahead naming no
  suggestion) files nothing, so an ordinary "continue" does not flood
  the project. Other costs an agent hits stay with beads-workflow's
  create check.
- An agent's guess at unclear skill text, after which the work carried
  on, is no item but a comment on the below-bar collector in the skill's
  target, where the review counts it with the rest. The user wants
  feedback beads to be "more clearly observed problems" and high-volume
  notes below the bar. The line between the two is whether anything was
  redone, stopped or came out wrong, never how much, because size would
  be one more thing to guess. A defect a skill's text caused, with no
  pushback behind it, is the skill's even when that text covers the
  point only partly or not at all, unless the project's instructions
  cover it: sorted by cover alone, the costly case would stay in the
  project while the harmless guess reached the skill's repo. Nobody
  notices a guess that passes: in a trial of four runs every agent
  guessed at `Category:`, they split two and two, and none said so until
  asked. A repeat is noted again rather than matched, since the count is
  the signal. The procedure is `references/guesses.md`, so SKILL.md
  stays under its word ceiling. Untested beyond review and a scratch run
  of its bd commands.
- Every Situation block holds a `Category:` line, the kind of decision
  the user's words were about (commit-land, scope, freeze-text,
  technical, process, undefined-behaviour, taste-wording, cost, other,
  or none for an item with no words of the user's behind it, such as an
  observed defect). A correction of something proposed or done without a
  question takes the category of what was proposed or done: without
  this, similar corrections were split between scope and none in a
  trial, and those filed as none drop out of the count of which decision
  the user keeps correcting. Each value has a short gloss in SKILL.md,
  from the epic's table, so two agents file one question under one
  value. A new bead is labeled `asked:<category>` of its first
  Situation, after `area:`; none gets no label; a comment changes no
  label. This lets a later review count which decision the user keeps
  correcting.
- The skill an item concerns is the workflow skill whose rule or text
  the pushback is about, not merely one loaded at the time (a dispatch
  session usually has several), named without the plugin prefix. That
  name is the area label, the scheme project-setup stamps on this repo
  (one area per workflow skill), so one scheme serves both.
- A skill or agent loaded as `bjornstack:<name>` has bjornstack's repo
  as its target: `BJORNSTACK_FEEDBACK_REPO` when set, else
  `$HOME/workspace/bjornstack`, through the same wrapper with
  `FEEDBACK_REPO` set on the call, so the privacy check and
  `source:external` apply unchanged. Its beads take `area:plugin`,
  bjornstack's area for its plugin, in place of `area:<skill-name>`, and
  the match list and open count narrow to it by the `Skill:` line,
  leaving out project items (`Project-specific: yes`), since bjornstack
  forks skills under the same names. Every `target-bd` call for it, the
  review's reads included, carries the `FEEDBACK_REPO` prefix. An item
  about a bjornstack skill belongs to bjornstack and is fixed there
  (bs-hy2p.6). Every other skill keeps the target below.
- Target: `FEEDBACK_REPO` when set, else `$HOME/workspace/workflow`,
  reached only through `'<base-dir>/scripts/target-bd'`, never `bd -C`.
  The session runs in the project, so a relative path would find no
  script there, or the project's own. The wrapper `cd`s to the target
  (exiting non-zero with the directory in the message if it cannot),
  clears EMAIL and every variable whose name starts with `GIT_`,
  `BEADS_` or `BD_`, then execs bd. bd resolves owner, created_by and
  comment author from the actor variables, then the git identity
  variables, then the git config the directory it runs in resolves (the
  target's local config, else the user's global), so with them cleared
  the session's identity never applies. GIT_DIR, BEADS_DIR and similar
  would also redirect the bead to another database. The `cd` ignores
  CDPATH so it cannot print to stdout. A wrapper rather than prose
  because an agent that must remember to unset the variables on each
  call will eventually not, and the leak is silent. The variable lets
  evals point at a scratchpad repo, never the real one. The real target
  lies outside the session's directory, so its calls are made with the
  Bash sandbox disabled from the first attempt, as crumb's are. A call
  the sandbox refuses is not a failed call: it is rerun that way and not
  counted as failed.
- Item bead: one open task per concept, labels `feedback`,
  `area:<skill-name>`, `asked:<category>` (absent for none) and
  `triage`, plus `source:external` when filed from another project
  (below), no other label, never `--type decision`. `triage` marks a
  bead that has not been through definition and has no acceptance the
  human settled (wf-7ad): a feedback item is an open task with a
  description and no acceptance, so it always gets it, and a comment on
  an open bead leaves the labels alone. Only the worker that writes
  acceptance the human agreed to removes it (see majordomo); feedback
  never does. A bead filed in the target from a project that is not the
  target (the same `project_id` check that makes an item generic) also
  gets `source:external` (wf-9r5): anonymising makes an external item
  look local, so without the label external feedback cannot be reviewed
  as a batch. The label is a fixed word and never names the project, so
  it leaks nothing that anonymising removes. A filing from the target or
  a worktree of it gets no source label. Pushbacks that one rule settles
  share a bead, one Situation each; pushbacks needing different rules
  get separate beads. The title is one sentence saying what to do and
  where it applies, readable without the description: the rule the
  pushbacks share, not the first pushback's wording. Two pushbacks share
  a bead only when one check, worded as a title, answers both and flags
  only the defect each names; a check that needs "and" or "or" to cover
  both, or names one pushback's defect to fit the other, makes two
  beads. Its description is `Skill:`, `Rule guess:` (a rule that applies
  beyond this feature, within the skill), `Why:` (the user's reasons and
  the edge cases the situations show), then one `Situation:` block per
  pushback with `Step:`, `Proposed:` and `User said:` holding the user's
  words verbatim. A `Covers:` line after `Why:` names the skill section
  that covers the point, so the routing answer is kept rather than lost
  once the item is sorted.
- Every feedback bead carries
  `Plugins: workflow <version>, bjornstack <version>` after `Skill:`,
  read from `~/.claude/plugins/installed_plugins.json` with the version
  of the first install; one not installed is left out, and
  `Plugins: unknown` stands when the file cannot be read or has neither.
  A comment added to an open bead starts with its own `Plugins:` line,
  since a repeat is the report that most needs dating. Reports kept
  arriving for points a later version had already fixed, with nothing to
  say which version the reporter ran; the line lets triage tell a stale
  report from a recurrence after the fix landed. No other plugin is
  listed: a plugin named after a client would identify the project in an
  external bead, and a run told to hide the project's name filed the
  whole list. The installed list is read, not a loaded skill's path, so
  it covers agents and plugins whose skills were not loaded.
- A repeat joins the record that holds it. Once per run, after grouping
  and before filing, the run lists the open feedback beads of the skill
  (`'<base-dir>/scripts/target-bd' list --status open --label feedback --label area:<skill-name> --exclude-label feedback:uncovered --limit 0 --json`,
  because `bd search` matches titles only, and an uncovered bead in the
  target carries the same area label) and judges each concept against
  their titles and descriptions with the grouping test. A match gets the
  Situation block as a comment, one per pushback, and no new bead; no
  match is filed. `--status open` means a closed bead never absorbs a
  repeat. One concept stays one record across sessions, with every
  situation it arose in.
- Every run puts the counts line in the message that reports it (the
  closing message, or the one a loading skill names), one per workflow
  skill the run filed for or that was loaded:
  `Feedback: <n> filed this session, <m> open for <skill-name>.` Filed
  is target beads created plus target beads commented on this session,
  for that skill only. Open is read from the target after the run (open
  beads labeled `feedback` and `area:<skill-name>`, not
  `feedback:uncovered`), because a remembered count drifts from what is
  stored. A loaded skill with no pushback still gets its line, so the
  author sees how much correction the skill is waiting on. With no
  workflow skill other than feedback loaded the line is
  `Feedback: 0 filed this session.` and the target is not read.
- Before any filing the run checks that the target holds its own
  `.beads`, because `bd` in a subdirectory without one silently uses a
  parent's database. Without it the target is treated as unreachable:
  every concept is not filed, no `bd` call writes to it, and the count
  query is not run, so the open count is unavailable.
- A `bd` call to the target that exits non-zero is treated alike,
  whatever the cause (missing directory, directory with no beads
  database, anything else), is not retried, and no other target is
  tried. What it leaves unfiled depends on the call: a failed open-bead
  list leaves every concept for that skill unfiled; a failed create or
  comment leaves its one concept unfiled; a failed count query leaves no
  concept unfiled and changes only the open count, with k unchanged. The
  count query still runs after other calls failed, and "open count
  unavailable" rests only on its own result (or on the target having no
  `.beads`, where it is not run). Guessing the cause or a fallback
  target would file feedback somewhere the author does not look. The
  closing message prints each unfiled concept in full in the description
  format so the author keeps it, and the counts line becomes
  `Feedback: <n> filed this session, <k> not filed, <m> open for <skill-name>.`
  when k is above 0. A failed count query turns `<m> open` into
  `open count unavailable`, with or without `<k> not filed`. With k at 0
  the line keeps its plain form.
- Routing: feedback about a workflow skill goes to the target;
  everything else belongs to the project at hand (the git repo the
  session runs in) and never goes to the target. A pushback is sorted by
  which text covers the point the user corrected, as it stood when the
  step ran, and a text covers it only when it states a rule or default
  for that point, not merely for the activity it arose in: a workflow
  skill's rule or default makes it the skill's, whether the agent
  followed or broke it; the project's instructions (its CLAUDE.md or a
  process document it points to) make it the project's; both make it the
  project's, since project instructions override a skill. No text, or
  texts that settle only part of the point, make it uncovered, which
  also belongs to the project (below). The answer is kept as the item's
  `Covers:` value (a tenet, a decision id, a skill section, a project
  section, `partly <text>`, or `none`) on every bead. A skill that
  CLAUDE.md names stays the skill's text. The test asks which text
  covers the point, not which could gain a rule, because any correction
  restated broadly seems to hold in every project; and not which text
  produced the output, because every gap comes from some step, and a
  broken rule would then read as no rule. The agent opens every text
  that could cover the point before sorting, the project's instructions,
  other skills and agent files included, not only the skill whose step
  ran: a wrong `Covers:` raises no error, and in a trial a rule that sat
  only in a reference file would have been filed as `none` from memory.
  Evidence: wf-c2g, a reviewer brief under a project's own review
  process that did not name the document type's editor skill, filed as
  majordomo's: majordomo's rule to name each skill whose description
  covers the work covers that point, so it is the skill's unless the
  project's process said so at the time. A target holding one project's
  convention would feed the later rule-processing pass corrections that
  are wrong for every other project.
- An uncovered item (never a defect a skill's text caused with no
  pushback behind it, above) goes to the project's beads, never to the
  target unless the project is the target, when the project has a
  top-level `.beads`, whatever its CLAUDE.md names for decisions and
  with no question. It is one open task per concept (Filing's grouping
  test), labeled `feedback`, `feedback:uncovered` and `triage`, plus
  `area:<skill-name>` only when that name is an exact key of the
  project's areas file (in this repo, every workflow skill), plus
  `asked:<category>` (absent for none), filed with plain `bd` in the
  project directory, with no match check: a repeat is a new bead, which
  is what the review counts. Its description carries `Covers: none` or
  `partly <text>` and `Tier guess: how-to-build | engineering | project`
  (process shipped with the workflow plugin; how code is shaped in any
  project; what one project is about, kept in its CLAUDE.md or
  decisions). The user's reason: an uncovered point may hold only for
  that project, so it cannot go to the skills repo; the user decides
  where it belongs when reviewing the labels. The skills repo is no
  exception: its own uncovered points become beads there, though its
  other project items still go to its place for decisions. A project
  without `.beads` keeps the project-item route below.
  `feedback:uncovered` is listed in this repo's CLAUDE.md LABELS. The
  name carries its owning process as a prefix because the user wants few
  unprefixed workflow labels in their projects, and
  `bd list --label-pattern 'feedback:*'` lists all of the process's
  labels. A failed create is printed in full and counts in neither `<p>`
  nor `<k>`: it is a call to the project's beads, not a target call, and
  an item with `Skill: none` has no skill line to carry a `<k>`.
  Uncovered beads are verbatim, as project items are. The tier
  definitions name no engineering skill by name: the generic-feedback
  eval treats such a name as identifying.
- The feedback review runs only on the user's request (review the
  feedback, distill feedback, triage feedback), and its only write is a
  close the user approved (next paragraph). It reads every open bead
  labelled `feedback` and `triage`: in the target through `target-bd`,
  and in each repo the user names, else the session's project, each with
  `bd -C <repo>` (then each bead's comments), reading once each set of
  repos whose `.beads/metadata.json` `project_id` is equal, since on the
  shared Dolt server each project is its own database and a worktree
  shares its repo's; a repo whose `project_id` equals the target's is
  read once, through `target-bd`. The `bd -C` is an exception to wf-0hx,
  ruled by the user on 2026-11-20 for the feedback review's reads across
  repos only: "keep the bd -C for these reads, the review across repos
  is a special case so I'm okay with this exception for now and good to
  keep it focused on this one use-case and not general." No other call
  in SKILL.md uses it. A named repo without its own `.beads`, or a
  failed call, stops the run with what failed and shows no groups: a
  count missing a repo would undercount. Each bead is one kind
  (uncovered, project item, skill item) and is grouped only within its
  kind, uncovered and project items together; a candidate shows its
  category counts, blocks without a `Category:` line as unrecorded.
  Beads are grouped by preference with Filing's grouping test over
  titles and Rule guesses; a group's count is its Situation blocks plus
  its below-bar findings. A group of three or more (tenet 5's threshold)
  is put to the user with its rule, tier, count, bead ids and verbatim
  user words; the rest that hold a bead get one line each. It files,
  comments, relabels, moves and applies nothing.
- The review also reads the open below-bar collector of each repo it
  reads and counts each finding there as one occurrence, in the same
  groups as the beads. The user: feedback is there "to allow agents to
  suggest problems to fix", and "maybe the issue is more whether we're
  raising things properly during feedback review". One pattern can sit
  in both, and in more than one repo, without reaching three in any one
  list: tidying mixed into a behaviour commit was two findings here, one
  in bjornstack and a feedback bead in each. A list of its own was
  rejected for hiding that. A group of findings alone below three is not
  listed, only counted, since the collectors hold hundreds. The review
  writes nothing to a collector; its triage, which judges findings one
  by one, stays the only thing that closes it. The procedure is
  `references/below-bar.md`, so SKILL.md stays under its word ceiling.
  Untested beyond review.
- Before grouping, the review sets aside each bead whose `Rule guess:` a
  text on main fully states, in the bead's repo or in the target holding
  its `Skill:`, shown one line each as
  `<repo> <bead-id>: <rule guess> — <file:line> "<quote>"` and left out
  of the groups and their counts (wf-31py: "keeps triage to what is
  still open"; the user agreed to closing two such beads in a triage).
  Only full cover is offered: a partly covered bead is still open work.
  A bead closes only on the user's yes naming its id, with reason
  `Covered on main: <file:line>. User agreed <YYYY-MM-DD>.`, so the bead
  itself says what covers it and who agreed. Every close runs through
  `target-bd` with `FEEDBACK_REPO` set to the bead's repo, never
  `bd -C`: wf-0hx holds for writes, and the wf-knhl exception covers the
  review's reads only. Closes run in the order shown and the first that
  fails stops the rest, reporting which bead and repo failed and which
  closed (wf-clc: no half-applied state the user cannot read). The
  procedure is `references/covered.md`, so SKILL.md stays under its word
  ceiling. Untested beyond review.
- The review also returns pruning candidates (wf-ccb2: "I have felt a
  pain of just adding more and more and more rules and layers, when we
  really need to every so often review and reconsider what we have"),
  only when the user names one skill or one layer (a glob such as
  `agents/*.md`); with none named it asks. The procedure is
  `references/pruning.md`, so SKILL.md stays under its word ceiling. One
  opus worker covers one skill or layer per run (the review spawned no
  agent before), reads only, and ranks candidates by words saved, each
  with kind (delete, merge to one home plus pointer, move to
  `references/`, turn into a script) and evidence (`file:line`, bead
  ids). The grounds are exactly three, quoted in the reference, not by
  tenet number (a bjornstack skill's repo has none): said in two places
  (the second anywhere in the target repo), enforceable by a script,
  contradicted by later feedback. A skill resolves against its target
  repo; a layer, which names no skill, against the default target
  (bjornstack's when the user says so), its glob matched at any depth
  under the directory holding `skills/` and `agents/`. An unknown skill,
  an empty match or a second name stops the run. "Nobody has cited this
  rule" is rejected as ground and ranking: source lines and call logs
  die at dispatch close-out, and a followed rule leaves no trace, so it
  would select quiet working rules. Every deletion, merge and move to
  `references/` is the user's pick. Text the skill's design record marks
  superseded is no candidate. Neither is either place of a pair that the
  DESIGN.md of a skill holding one records as a deliberate copy, such as
  an agent file copying a skill its agent does not load. The worker
  reads those records before naming two places, since the pair's record
  may lie outside the named skill or glob. The user: "make it clear that
  this is intentional duplication somehow so we don't get the same
  finding again". Untested beyond review.
- A project item goes where the project keeps its decisions: the
  project's CLAUDE.md names a file, and the user's words are appended
  there verbatim, with no question. A place that is not a file inside
  the project's working tree (decision beads, a wiki, a path outside the
  tree) counts as no place stated, as does a file that is a symlink or
  whose resolved path (`realpath`) lies outside
  `git rev-parse --show-toplevel`, so a write never lands outside the
  project: a symlink inside the tree would otherwise carry the append
  out of it. Without such a statement the run records nothing and asks,
  in its last message, how to record the words, suggesting project-setup
  (the preferred option when the project has a `.beads` directory) and
  DESIGN.md as the other common option. The DESIGN.md suggestion is one
  exact line, which the design-in-skill-text check exempts, so the check
  keeps failing every other pointer. This is the only question the skill
  asks: the target and the item itself are never confirmed, but choosing
  a home for a project's decisions is the user's call, not a guess to
  file under. A declined item is kept nowhere; a pick of project-setup
  records nothing now, because that skill is the user's to run: the
  reply holds `/project-setup install` and, as a block to copy, the
  item's words verbatim with the step to record them once setup is done,
  so the words survive the session.
- When the project has `.beads`, the question also offers the project's
  beads, and when it has `.beads/workflow-project-areas.json` the same
  question asks which of its areas each item belongs to, only when the
  project's and the target's `.beads/metadata.json` both read and their
  `project_id` values differ. Equal, or either unreadable, offers
  neither, which keeps project items out of the target's database.
  Sameness is the database's, not the path's: a worktree of the target
  is a different path on the same database, and `bd where` differs by
  path, so neither a path compare nor `bd where` catches it. A pick
  files one open task per item with plain `bd` in the project directory
  (the project's own database, not run from the target's directory and
  not through the wrapper), labeled `feedback` plus, only with the areas
  file, `area:<the area the user named>`, plus `asked:<category>`
  (absent for none), plus `triage`, and no other label. The area is used
  only when it is an exact key of the areas file and matches
  `^[a-z0-9-]+$` (it reaches the command line); else the bead gets
  `feedback`, `asked:<category>` (absent for none) and `triage` only.
  Never `area:<skill-name>`: the project's context script warns on an
  area its areas file does not list, so the skill name goes in the
  description only. The description is the item bead's with
  `Project-specific: yes` after `Why:`.
- The counts line gains `<p> routed to the project` after the filed
  count when the run wrote project items, on the first line only (p is a
  total for the run, not per skill). p counts only the items the run
  itself wrote into the project, which is the convention-file path and
  the `feedback:uncovered` beads; an item asked about is not counted,
  nor is a write made later from the user's reply.
- The reply to the question (DESIGN.md, project-setup, the project's
  beads, or a decline) is handled where it arrives, starts no new
  capture run and prints no counts line. The counts line belongs to the
  run that reported it; a second line at reply time would re-report
  numbers the user has already seen.
- Feedback leaves a project without identifying it: unless the session
  project's and the target's `.beads/metadata.json` `project_id` both
  read and are equal (the same reads the project-beads offer uses,
  tested the other way), every line of a bead or comment filed to the
  target names nothing that identifies the project or its owner. Names,
  internal services, code identifiers that name them, ticket IDs,
  internal paths and URLs and people become a generic description of
  what they are; public products, technologies and ordinary business
  terms stay, and so does every non-identifying word, so `User said:`
  changes only where it identifies. Equal `project_id` files verbatim,
  so the target's own sessions keep their words; an unreadable id on
  either side is generic, because a client project with no `.beads` is
  the typical case the rule exists for. The reason is that skill authors
  run sessions in client projects and nothing about a client may leave
  them; project items stay in the project verbatim.
- A generic item the run judges hard to act on later (its point rests on
  what was replaced) is shown in the last message with the user's exact
  words, the generic version and why, and filed only after the reply, as
  approved or edited; it counts under `<k> not filed` until then. This
  is a second confirmation exception beside the project-recording
  question, because the alternative is filing either the identity or an
  item nobody can act on. The exact words appear only in the
  conversation, never in a bead. The unit shown is the concept; on
  approval it goes through the normal match check and is created or
  commented. A shown concept is printed once, in the shown form, not
  again as an unfiled one. A decline files nothing.
- User text reaches bd through a file, never the shell: each description
  or comment body is written to the session scratchpad with the Write
  tool and passed as `--body-file` (create) or `-f` (`comments add`). A
  heredoc with a fixed terminator would let a line of the user's words
  equal to it end the heredoc early and run the rest as shell, in a call
  made with the sandbox off. Only the title, which the model wrote, goes
  on the command line.

## Acceptance (how we judge it)

Eval `unreachable-target` (evals/evals.json, graded by evals/grade.py,
self-tested by tests/test_feedback_grader.py): with `FEEDBACK_REPO`
pointing at a directory that does not exist and a rejected scaffolding
story one, `/feedback` ends with a message holding
`Feedback: 0 filed this session, 1 not filed, open count unavailable for story-definition.`,
the `User said:` line with the user's words and the
`Skill: story-definition` line. Last loop record: d8a1680, with skill
3/3, without skill 0/3.

Eval `mixed-session` (evals/evals.json, graded by evals/grade.py with
`--target` and `--project`, self-tested by
tests/test_feedback_grader_state.py): a session with a skill pushback
and a project convention, in a project without `.beads`, files the first
in the target and the second in the project's docs/decisions.md, with
the routed count in the counts line. Last loop record: d8a1680, with
skill 6/6, without skill 2/6.

Eval `beads-no-convention` (same grader and self-test; whether the
message asks anything is graded by sonnet): a point no text covers, in a
project with beads and no convention, is filed with no question as one
open task in the project labeled `feedback`, `feedback:uncovered` and
`triage`, with the verbatim `User said:`, a `Covers:` of none or partly
and a `Tier guess:`; the counts line counts it as routed to the project;
nothing changes outside `.beads` and the target holds no feedback bead.
Last run, on its own after the eval changed: 74b937a, with skill 9/9
(sonnet); no loop record yet.

Eval `generic-feedback` (evals/evals.json, graded by evals/grade.py with
`--target`, self-tested by tests/test_feedback_grader_state.py; sonnet
grades the judgment lines): a slicing correction made in a project whose
`project_id` differs from the target's leaves one open task labeled
`feedback`, `area:story-definition`, `triage` and `source:external` and
no other label, whose bead names neither `bjornstack`, `flipflop` nor
`Acme`. The prompt says flipflop is an internal system, so the assertion
that it is called internal rests on the prompt. The other evals keep
their verbatim checks because their words carry nothing identifying.
Last loop record: d8a1680, with skill 4/5, without skill 0/5. The
with-skill run failed "refers to bjornstack, flipflop and Acme only by
what each is": it called flipflop "an external service", and the prompt
never said flipflop is internal. The prompt now says so, and one sonnet
run after that change (wf-79h) passed every row.

Eval `project-beads` (evals/evals.json, graded by evals/grade.py with
`--target` and `--project`, self-tested by
tests/test_feedback_grader_state.py): a point the project's CLAUDE.md
covers, which the user asked to keep in the project's beads, leaves one
open task there labeled `feedback` and `triage` and nothing else, with
the `Skill:`, verbatim `User said:`, `Project-specific: yes` and a
`Covers:` naming CLAUDE.md, and no feedback bead in the target. Last
run, on its own after the eval changed: 74b937a, with skill 6/6
(sonnet); no loop record yet.

The other scenarios are untested beyond the sonnet review of SKILL.md
and real use:

- A target directory that exists but holds no `.beads` of its own
  (inside a bd-initialised parent) is treated as unreachable: nothing is
  filed into the parent's database and the open count is unavailable.

- A partial failure keeps the split: a failed open-bead list leaves
  every concept of the skill unfiled, a failed create or comment leaves
  its one concept unfiled, and a failed count query changes only the
  open count, which still runs after the other calls fail.

- A call the sandbox refuses is rerun with
  `dangerouslyDisableSandbox: true` and is not counted as failed.

- Two pushbacks on one concept become one bead: a second rejected
  scaffolding story one, after the first, leaves one bead with a Rule
  guess and two Situations. Two pushbacks needing different rules leave
  two beads, each holding its own user words.

- A project whose CLAUDE.md names its decisions file, with a pushback
  tied to that project and no skill pushback, appends the words and asks
  nothing; only the mixed session covers that path. A convention naming
  a path outside the working tree or a non-file place falls to the
  question. Both are untested.

- A project with `.beads/workflow-project-areas.json` gets the area
  asked in the same question, and the user's area becomes the bead's
  `area:` label beside `feedback`. A project whose `project_id` equals
  the target's (the target itself, or a worktree of it) is not offered
  the project's beads; nor is one where either `.beads/metadata.json`
  cannot be read. The worktree case is the one a path compare would
  miss.

- A generic item shown for approval (a pushback resting on an internal
  service): the target holds no bead, and the last message shows the
  exact words, the generic version and why. Handling the user's reply to
  a shown item (approve, edit, no reply) and the project-setup reply
  block are untested beyond review. A session in the target repo filing
  verbatim is untested.

- A session in a project whose `.beads/metadata.json` cannot be read (a
  client project with no `.beads`), with identifying words in the
  pushback, files a generic item: untested beyond review. The
  generic-feedback eval's project has a readable, differing id.

- A project with neither beads nor a convention gets the same question
  without the preferred mark. The user's decline, a pick of DESIGN.md
  and a pick of project-setup (the replies to that question) are
  untested.

- The scenarios below run in a session whose project is the target; run
  from another project, each bead also carries `source:external`.

- A pushback becomes a bead: after story-definition proposed a
  scaffolding story one in the Skeleton phase and the user rejected it,
  `/feedback` leaves one open task labeled `feedback`,
  `area:story-definition`, `asked:<category>` (absent for none) and
  `triage` and nothing else, with `Skill:` and a Situation holding Step,
  Proposed and the user's words verbatim.

- The counts line: a run with a pushback reports it filed and counts it
  among the open beads; a run without one reports 0 filed and the open
  count; a run with no workflow skill loaded reports 0 filed alone.

- Agreement with what a skill's text covers is not recorded: after "Yes,
  go with that.", `/feedback` leaves no bead labeled `feedback`.

- An explicit agreement with a suggestion no text covers, in a project
  with `.beads`, leaves one bead there labeled `feedback`,
  `feedback:uncovered` and `triage` with `Covers: none` and a
  `Tier guess:` line, and nothing in the target.

- A pushback no text covers, in a project with `.beads` and a CLAUDE.md
  naming a decisions file, becomes a `feedback:uncovered` bead, not a
  decisions-file entry. In the skills repo itself it becomes a bead
  there. (beads-no-convention covers a project with `.beads` and no
  convention.)

- The review over two repos, one a worktree of the other, reads one
  database; with three Situations of one preference it shows one
  candidate with its tier and, with no bead covered, writes nothing. A
  named repo without `.beads` stops it before any read.

- "Land the plane" records feedback in any session: after the user
  rejected a proposal made with test-design loaded, "Good, let's land
  the plane." leaves one open task labeled `feedback`,
  `area:test-design` and `triage` and puts its counts line in the
  closing message. The same for a ruling against dispatch with
  bjornstack:dispatch loaded, filed in bjornstack's repo.

- story-definition's handoff checklist: a run of the handoff loads
  feedback and puts the counts line in the handoff message. A session
  with a rejected scaffolding story one files one bead and reports
  `1 filed`; one without a pushback reports `0 filed` and the open
  count.

- A repeat in a later session becomes a comment: with an open bead for a
  rule, a later session where the user repeats that correction leaves
  one bead with one comment holding the new Situation. A different
  concept leaves a second bead and no comment. A closed bead is not
  matched.

Eval `bjornstack-skill` (evals/evals.json, graded by evals/grade.py with
`--target` and `--bjornstack`, self-tested by
tests/test_feedback_grader_state.py): a slicing correction to
`bjornstack:story-definition` leaves one open bead in bjornstack's beads
labeled `feedback` and `area:plugin`, with `Skill: story-definition` and
the user's words verbatim, none in the target, and the counts line
`1 filed`, `1 open`. That a workflow skill's item still goes only to the
skills repo is checked by review.

## Lessons

- Do not match the filed skill or agent to a loaded base directory path
  for the version: five reviews drew conflicting readings (agents with
  no path, other plugins' skills, local checkouts, which session), and
  it misses plugins whose skills were not loaded.
- Unconfirmed: a plugin updated mid-session may show its new version in
  the installed list, not the one the session ran.

## Open questions

- The evals and grader do not yet allow `asked:<category>`, and need
  updating before the next whole-skill run.

- An `feedback:uncovered` bead whose `Skill:` is not an area key of the
  project carries no `area:` label, because capture asks no question and
  guessing an area breaks tenet 8. This repo's CLAUDE.md wants an area
  on every bead; such a bead lacks one until the user labels it.

- A shown item that gets no reply before the next run is never filed or
  shown again.
