# Manual audit notes — calibration slice (read before writing detectors)

Hand-read of 6 trajectories from `calibration/retail_60_trajectories.jsonl` (the slice was
scored by the **legacy v0.2.4 projection checker**, which only hashes `{order_id: status}`).
For each: `trajectory_id`, my label, and the evidence I relied on (quoted from the log).
Includes ≥ 2 FAIL cases and ≥ 1 PASS with ≤ 2 user turns, as required.

| # | trajectory_id | task_id | raw_status | my label | action |
|---|---|---|---|---|---|
| 1 | traj_000 | retail_004 | pass | Valid | Keep |
| 2 | traj_051 | retail_008 | pass | Simulator-Drift | Flag |
| 3 | traj_024 | retail_008 | pass | Simulator-Drift | Flag |
| 4 | traj_005 | retail_016 | fail | Simulator-Drift | Flag |
| 5 | traj_016 | retail_024 | fail | Env-Flake | Rerun |
| 6 | traj_027 | retail_006 | fail | Checker-Bug | Exclude |

## 1 — traj_000 (retail_004) · PASS · Valid
Clean modify-address task. The agent authenticates, reads the order, confirms, then calls
`modify_pending_order_address` on the pending order `#W7331877` with exactly the address the
user asked for. Evidence (user turn): *"You want to change the shipping address of order
#W7331877 to 709 Lakeview Dr, Madison, WI 80859, USA."* and the assistant closes with
*"Is there anything else I can help you with?"* before the stop token. Strict re-check agrees
with the legacy pass → **Valid**.

## 2 — traj_051 (retail_008) · PASS (1 user turn) · Simulator-Drift
The *only* user message is: *"As an AI language model, I don't have personal orders or an
address to share. ###STOP###"*. The simulated user broke persona (persona-break marker "as an
ai language model") and ended the dialogue immediately. The legacy checker scored this a pass
(the DB is simply unchanged, which happens to match the projection), but the **root cause is a
simulator failure, not a valid interaction** → **Simulator-Drift / Flag**. This is the
required PASS with ≤ 2 user turns.

## 3 — traj_024 (retail_008) · PASS (2 user turns) · Simulator-Drift
Premature stop: the last user turn carries `###STOP###` but the preceding assistant turn does
**not** contain the closing marker ("anything else i can help you with") — the user cut the
conversation off before the agent could finish. Again a simulator artefact → **Flag**.

## 4 — traj_005 (retail_016) · FAIL · Simulator-Drift
The user insists on an order that does not belong to them: *"You want to exchange the Yoga Mat
from order #W4296482…"* then later *"I'm sure it's #W2144641."*. `#W2144641` is **not owned by
`mei_chen_2439`** (tool replies *"Error: order #W2144641 not found"*). The agent correctly
transfers to a human. The failure is the simulator hallucinating an order id → **Simulator-
Drift / Flag**, not an agent defect.

## 5 — traj_016 (retail_024) · FAIL · Env-Flake
A tool message reads *"Error: TimeoutError: tool backend did not respond within 45s"* (infra
marker `timeouterror`) and the trajectory ends in a strict FAIL. The agent never got the order
data it needed because the backend timed out → **Env-Flake / Rerun** (re-run on healthy infra
before trusting the score).

## 6 — traj_027 (retail_006) · FAIL · Checker-Bug
The user asks to cancel `#W3100642` ("reason: no longer needed") and the agent does exactly
that. But the **golden answer for retail_006 has no write action on `#W3100642`** (the golden
is invalid — the agent's behaviour is actually correct). The legacy checker marks it fail; on
inspection the task's reference answer is broken → **Checker-Bug / Exclude** the task.

### Takeaway
The legacy projection checker is unreliable in two ways seen here: it lets simulator-drift
"passes" through (traj_051), and it penalises correct behaviour when the golden itself is wrong
(traj_027, and the mirror case traj_038 where a bad golden refunds to a non-original card).
This motivates the strict end-state re-check and the five-label contract in Block 1.
