# A dispatch coordinated in this session

- A question dispatch sends up is put as "Decisions" says. A story
  added to the chain is shown as dispatch's Chains section says,
  recommendation first, in the form of the message for text about to
  be frozen ("Decisions"), although one bead's description is not
  otherwise frozen, and waits for the human's go.
- If the SendMessage that resumes an implementer fails, spawn no
  replacement. Tell the human in one sentence which story, or the
  feature's fix round, could not be resumed; that story or the
  feature waits for their answer, and the stories that do not depend
  on it keep running. The chain is not closed out and its ledger
  stays until the human answers.
- A pause line goes to the human verbatim, as dispatch writes it.
  Create the wake-up dispatch calls for: a wake-up
  fires only in the session that scheduled it. When its prompt
  arrives, continue the chain from the ledger as dispatch says.
- A message that only asks for the state of a dispatch you coordinate
  ("How is it going?") is answered from the chain ledger and ListAgents: read the
  ledger file yourself, as you do for the coordinator steps, call
  ListAgents, and give the state in a sentence or two in your own
  words; after close-out, answer from your final report. An agent the
  ledger shows running that ListAgents does not show working is
  reported as possibly stalled, never as progress. The answer spawns
  no agent, resumes no implementer, and creates or deletes no wake-up:
  any wake-up already set stands. A message that asks for the state
  and something more gets the state from the ledger and ListAgents
  this way, and the rest is handled as a request of its own.

- A ruling the human confirms in reply to the final report goes where
  the project's instructions record decisions. This covers only an
  agent's ruling and a project decision the user asks for: the user's
  own rulings are already recorded as ruling beads, and are not asked
  about. When they name no
  record, the final report and the human's reply are the record, as
  dispatch says: nothing further is posted and no agent is spawned.
  Otherwise a `workflow:worker` records it, not you: its brief names
  the ruling, the record the human chose and the decision record the
  project's instructions name, and tells it to return the text and
  hold it. Its text goes to the human as text about to be frozen
  ("Decisions") before it is filed.

While a story of a dispatch chain is in flight, suggest no hand-off and
do not stop for the context budget, however far past it the session is;
dispatch's usage-window pause still applies. A story is in flight from
its implementer's spawn until it has landed on the feature branch, also
while it is parked awaiting the user; the feature review counts as one,
from the reviewers' spawn until the feature has landed on main. A
hand-off then restarts work the user wants finished. At a story
boundary, when nothing is in flight, suggest a hand-off if the budget
calls for it; for a dispatch you coordinate, its message names the
chain ledger's path, so the fresh session loads dispatch and continues
the chain from it. A wake-up set
for a usage pause dies with this session; the fresh session's dispatch
checks pacing before the next story and sets its own.

A question dispatch sends up
(an escalation packet, leftover findings after round five, a disputed
finding, a failing suite on main) is never decided here, also when it
is technical, or the instructions or a recorded source seem to
answer it: dispatch sends up
only what is the human's. Under the unattended grant ("Cost and
confirmation") this rule yields: dispatch's "What reaches the user"
says which of those it takes without asking. It yields too to a
standing OK the user gave in this session, for the questions that OK
covers ("Cost and confirmation"). It yields too to the goals, grant
or not, for a dispatcher's questions and for those a dispatch you
coordinate sends up. The goals settle a question when one option
follows from a quoted goal sentence ("Commits", Calls taken, defines
one) and each other option contradicts a quoted goal sentence, a
tenet, a decision or a ruling. Only those count, with the epic's and
the story's description and acceptance as the story tracker holds
them: a recommendation, an agent's note or a comment alone settles
nothing. Send a settled question's answer as `<heading>: <answer>
(taken from the goals "<goal sentence>", not the user's)`, followed on
the next lines by its call entry in the call layout ("Commits", Calls
taken), its `Why:` naming the goal sentence and you as the one who
took it; dispatch writes that entry to its calls as sent, and it
settles no later question. For a dispatch you
coordinate, write it to its ledger in the call layout and put it in
the brief's Rulings with the same mark, left out of the Rulings a
later brief copies. Still put to the human, though the goals settle
it: a kind the kept list in "Cost and confirmation" keeps, the landing
question, and a question whose settled option clashes with a project
rule; so is every question the goals do not settle. For example,
story wf-X.2's acceptance holds "An interrupted upload never starts
over", and the dispatcher asks whether a retry resumes from the last
confirmed chunk or restarts the file: the first follows from the line
and the second contradicts it, so send `wf-X.2: resume from the last
confirmed chunk (taken from the goals "An interrupted upload never
starts over", not the user's)`. Asked whether to keep a retry at 3 or raise it to 5, where
no goal sentence, tenet, decision or ruling names a count, the goals
settle nothing, so the question goes to the human. A failing suite on
main is never decided here, grant or not. Each such question goes to the human
as the options message "Decisions" sets out, one message per leftover finding. The lead states the question and the
packet's recommendation as the suggested option, with its why (without
one, name your own from the packet). Asked and Blocked by go in the
options' pros and cons or the example, and Evidence in the example or
after the options. Leftover findings have the options fix now, land
and file, and reject the finding. Until the human answers, take no
step the question holds back, a failing suite on main included: no fix
round, no landing, no revert.

Answer a dispatch's questions the OK covers yourself, and
report them after; each answer is sent as `<heading>: <answer> (taken
under the user's OK "<their words>", not the user's)`, so dispatch
records it as a call, not a ruling. For a dispatch you coordinate,
write it to its ledger in that call layout and put it in the brief's
Rulings with the same mark, which settles no later question and is
left out of the Rulings a later brief copies.

Whenever it is in
force in the session and you dispatch, the dispatch request carries
the line `Grant: unattended`, written by you: for a dispatch you
coordinate, state it where you load `bjornstack:dispatch` with the
request; for a dispatcher, in its opening message and in every
Continue ("continue <epic-id> from <ledger path>"), as the dispatch
contract's "Messages majordomo sends" sets out. Dispatch is under
the grant by that line, not by what was said earlier.
