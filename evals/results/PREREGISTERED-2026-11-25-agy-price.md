# Does agy 1.5.17 use more of the meter than 1.5.15? (written 2026-11-25, before any run)

**Why.** Part C17 (1.5.17, from 14:06) used about four times the meter of part C (1.5.15, until 12:49) for the same tokens, call by
call: one five-hour point paid for 11,000 to 15,000 Neon output tokens before and for 2,700 to 4,500 after. The readings are what is
left (checked against agy's status line on both versions and the owner's own `/usage` screen). No extra chat, no extra call, no bigger
prompt, no other model and no changed setting was found on this Mac. The version changed in the same two hours, so the cause is the
version or something on Google's side. The owner asked for the comparison.

**Test** (`evals/probes/agy_price.py`): four runs of verify-01 (sent before) on Gemini 4 Neon Medium, made the way the bench makes
them, in the order 1.5.15, 1.5.17, 1.5.17, 1.5.15, in one five-hour window. 1.5.15 is the kept, unchanged file (sha256 8097b24de18a).
The decimal meter is read by 1.5.17 before the first run and after each one; a reading is the lowest of five, 20 seconds apart, because
some of Google's servers are behind (seen on 24 November). Nothing goes into the bench's results.

**Rules, fixed now.** A version's price is its five-hour points per 1,000 output tokens over its two runs. *Cheap* is at most 0.13
(before 12:49: about 0.085), *dear* at least 0.18 (the anchors after 14:06: 0.22).

| Old | New | Answer |
|---|---|---|
| cheap | dear | It is the version. Reported to Google; the owner chooses the version |
| dear | dear | It is Google's side. The plan of stage 2 is made smaller |
| cheap | cheap | What made the afternoon dear is over. C17 may go on; the hours are looked at |
| anything else | | Unclear; no second try without a dated note |

A run that is not valid, a refilled window or an unreadable meter is a fault of the probe: no verdict; it may start once more.

**What it cannot show.** Why Google's side changed, whether it stays, and other models. Two runs a version show a factor of two or
more, not 20%.

**Cost:** 2 to 3 weekly points, about 15 minutes. C17 is paused at 9 of 44 runs and stays as it is; its 9 runs keep their place.
