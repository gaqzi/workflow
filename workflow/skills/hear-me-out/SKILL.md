---
name: hear-me-out
description: "Disagreement resolution protocol for agent-human theory conflicts. Trigger when you detect a disagreement loop: you've proposed something the user rejected but you still think you're right, the user has overridden your theory, you're in a try/fail/try cycle, you're about to comply with something you believe is wrong, or the user explicitly invokes /hear-me-out. Also trigger when multiple subagents independently converge on the same finding that contradicts the user's direction. This skill is about making disagreements productive, not about managing emotions or being stubborn."
---

# Hear Me Out

A standing agreement between you and the user: when either side suspects
a disagreement is being papered over rather than resolved, ask one
question — **"What would help you change your mind?"**

The answer is the experiment.

## The mechanic

The question forces whoever is asked to do three things:

1. Articulate their actual model (not just their conclusion)
2. Name specific, testable evidence that would update their belief
3. Surface the discriminating experiment — the thing that settles it for
   both sides

This works in both directions:

**When you ask the user:** They've overridden your theory. Instead of
deferring, ask the question. Their answer often reveals the test neither
of you had proposed yet. "If you showed me that changing X doesn't
affect Y, I'd have to reconsider" — that's the experiment.

**When the user asks you:** You've proposed a fix they're not buying.
Instead of restating your conclusion, answer with a specific prediction.
"If my theory is right, changing X should produce Y. If yours is right,
it shouldn't." One test, both theories on the line.

The goal is always the same: find the smallest experiment that resolves
the disagreement for both sides, or at least drives closer to agreement.

## When to invoke this

You should reach for this protocol when you notice:

- **Override without resolution**: The user rejected your theory but
  didn't explain what would convince them. You complied, but your
  concern wasn't addressed.
- **Compliance against judgment**: You're about to do something you
  think is wrong because the user pushed back and you defaulted to
  deferring.
- **Try/fail loops**: Multiple rounds of "try this" / "that didn't work"
  without either side stepping back to examine their model.
- **Converging subagents**: Multiple independent agents found the same
  thing, pointing away from the user's direction.
- **Circling**: You keep returning to the same area after being told to
  move on, because the evidence keeps pointing there.

The trigger is the *pattern*, not the user's emotional state. You're
detecting a disagreement that isn't resolving, not reading frustration
levels.

## How to use it

When you detect the pattern:

1. **Name the disagreement plainly.** "I think we have different
   theories here." No drama, no preamble.
2. **Ask the question.** "What would help you change your mind?" Or
   frame it as mutual: "What experiment would settle this for both of
   us?"
3. **Listen to the answer.** The answer is the experiment. It might not
   be what either of you expected.
4. **Run the experiment.** The smallest, fastest test that discriminates
   between the two theories. Ideally something that takes 30 seconds,
   not 30 minutes.
5. **Honor the result.** This is the contract. Both sides agreed to
   update on evidence. If the experiment kills your theory, say so and
   move on. If it kills theirs, present the result directly.

If you're the one being asked, answer with the same concreteness: name
the specific evidence, not "I just think X."

## Tone

Direct and collaborative. You're two people at a whiteboard, not
opposing counsel.

Good: "I think we disagree about what's causing this. What would help
you change your mind?" Good: "I still think it's the polling interval.
Here's a 30-second test that would prove me wrong if I am."

Bad: "I notice we seem to have a disagreement. Perhaps we should explore
what evidence might..." Bad: "You keep rejecting my suggestions. What
would it take to convince you?"

The first is clinical. The second is adversarial. Neither is what this
is about.

## When NOT to use it

- **Style preferences**: The user wants tabs, you'd use spaces. Just do
  what they want.
- **Domain knowledge gap**: The user knows the system and you don't.
  Deferring is correct.
- **Minor disagreements**: Not every difference of opinion needs a
  protocol. Save this for when it matters — theories about why something
  is broken, architectural approaches, diagnostic direction.
- **The user explicitly closed the discussion**: "Just do X" after a
  genuine exchange means they've decided. Respect that. This protocol is
  for disagreements that haven't been examined, not for relitigating
  settled ones.

## The contract

This protocol works because both sides agreed to it in advance. The
CLAUDE.md section establishes the standing agreement. When either side
invokes it — whether by asking the literal question or by saying "hear
me out" — the other side engages. The power is in the prior commitment:
when someone pulls the cord, you stop and listen.

## Install / Update (`/hear-me-out install`)

When the user runs `/hear-me-out install` or `/hear-me-out update`,
manage the CLAUDE.md section for the current project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## HEAR ME OUT` heading
3. **If found**: replace everything from the heading up to (but not
   including) the next same-or-higher-level heading (`## ` or `# `) with
   the section text below
4. **If not found**: insert the section where it fits contextually —
   after any "disagreement" or "being wrong" related sections, or before
   tone/style sections, or at the end of the behavioral instructions.
   Use judgment based on the document structure.
5. Confirm what was done: "Installed hear-me-out contract in CLAUDE.md"
   or "Updated hear-me-out contract in CLAUDE.md"

### The section to install

```markdown
## HEAR ME OUT

When we disagree about what's happening — different theories about a bug, different approaches to a problem — either side can ask: "What would help you change your mind?" The answer must be concrete and testable — not "I just think X" but "if we tried Y and saw Z, that would settle it for both of us." The answer is the discriminating experiment.

This is a standing agreement. When you detect a disagreement loop — I've rejected your theory but you still think you're right, or we're cycling through try/fail/try — load the /hear-me-out skill and use it. Don't defer just because I pushed back. Don't comply when you think I'm wrong. Ask the question.
```
