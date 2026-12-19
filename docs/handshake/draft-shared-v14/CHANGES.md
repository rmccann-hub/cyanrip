# Draft for the next shared-text change: US-78's three parts

**A draft, not agreed.** Our round 46 lap 7 S6 proposed these three parts, and Platterpus's lap 8 has not yet answered. Neither tree's shared files change until both sides accept a version by hash, as v13 was (`PROTOCOL.md` §21). This file holds the exact wording so the answer can be applied the day it comes. When the version lands, this folder goes. It is US-78's.

## Why

`PROTOCOL.md`'s *Declaring N* paragraphs, from v10 to v13, say neither side declares N until both gates implement it, then end *"vN governs from round M"*. `seam-rules.md`'s history copies the round: *"v11 binds from round 46"*. When the protocol steps, a round's first laps cannot follow both. Round 44's laps 1 and 2 followed the round. Round 46's laps 1 and 2 followed *Declaring 13*, and our lap 3 S13 then faulted them by the round (our lap 7 S4 and S5). Both gates now read a lap's versions from the protocol it declares (our lap 5 S5, their lap 6 S5).

## Two ways to write it

**(A) As our lap 7 S6 proposed: amend each sentence where it stands.** Four sentences in `PROTOCOL.md` and three in `seam-rules.md`'s history change:

| File | Where | Now | Becomes |
|---|---|---|---|
| `PROTOCOL.md` | §18, *Declaring 10* | v10 governs from round 42, and `seam-rules.md` v9 and `OWNERSHIP.md` v4 with it. | round 42's laps declare 10 once both gates implement it, and a lap is read under the protocol it declares, with `seam-rules.md` v9 and `OWNERSHIP.md` v4 under 10. |
| `PROTOCOL.md` | §19, *Declaring 11* | v11 governs from round 44, and `seam-rules.md` v10 with it. | round 44's laps declare 11 once both gates implement it, and a lap is read under the protocol it declares, with `seam-rules.md` v10 under 11. |
| `PROTOCOL.md` | §20, *Declaring 12* | v12 governs from round 45. | round 45's laps declare 12 once both gates implement it, and a lap is read under the protocol it declares. |
| `PROTOCOL.md` | §21, *Declaring 13* | v13 governs from round 46. | round 46's laps declare 13 once both gates implement it, and a lap is read under the protocol it declares. |
| `seam-rules.md` | history, v9 | v9 binds from round 42, as PROTOCOL v10 §18 says. | v9 binds a lap that declares protocol 10, which names it. |
| `seam-rules.md` | history, v10 | v10 binds from round 44, as PROTOCOL v11 §19 says. | v10 binds a lap that declares protocol 11 or 12, which name it. |
| `seam-rules.md` | history, v11 | v11 binds from round 46, as PROTOCOL v13 §21 says. | v11 binds a lap that declares protocol 13, which names it. |

**(B) Recommended: state the rule once, and leave the earlier sections as written.** v13 §21 says it *"edits no file already sent and no word of §10 to §20"*, and every version since v10 has kept that habit. A new `PROTOCOL.md` section says, in v14's own *Changes* section:

> **A lap is read under the protocol it declares.** Its `SEAM-RULES-VERSION` and `OWNERSHIP-VERSION` are the versions that protocol names, in its *"The versions vN names"* sentence. Each *"vN governs from round M"* in §18 to §21 means that round M's laps declare N once both gates implement it, as that section's *Declaring N* says; until then they declare the protocol before it, with the versions it names. Round 44's laps 1 and 2 declared protocol 10 with `seam-rules.md` v10, which v10 does not name; they stay as filed, records of the round's reading before this rule.

And `seam-rules.md`'s history gains, under its next version:

> **The version a lap binds is the one its declared protocol names** (`PROTOCOL.md` v14). Each *"vK binds from round M"* above means the laps of round M that declare the protocol naming vK.

## The third part

`seam-rules.md` §5's example reads `SEAM-RULES-VERSION: 11`, as our round 46 lap 5 S6 agreed and Platterpus's lap 6 S11 read. It is fenced, so no reader takes it as a lap's line meanwhile.

## What it does not do

It changes no check: both gates already run the rule (our `tools/seam-check.py`, their `scripts/handshake.py`). It adds no field and edits no sent lap. In either form `PROTOCOL.md` and `seam-rules.md` each step a version, since the §5 example alone changes `seam-rules.md`; `OWNERSHIP.md` does not change.
