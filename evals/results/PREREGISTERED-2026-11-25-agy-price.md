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

## Note of 26 November 2026, before any run: three versions, two kinds of agent

Nothing above was run. Two facts arrived overnight. agy updated itself to **1.5.18** (26 Nov, 13:48; its release notes say
nothing about quota), and a public report, [#1890](https://github.com/google-antigravity/antigravity-cli/issues/1890) (26 Nov),
measured **exactly 4.00 times** the Gemini quota per token on 1.5.17 against 1.5.16 **for a custom agent only** (`--agent`); agy's
default agent cost the same on both. Every bench run uses a custom agent (eval-runner). So the test now asks three questions, and
replaces the rules above:

| Arm (two runs each) | File | Agent |
|---|---|---|
| 1.5.15 own agent | kept copy, sha256 8097b24de18a | eval-runner |
| 1.5.17 own agent | the pin, sha256 e6cabc85878e | eval-runner |
| 1.5.18 own agent | kept copy of 26 Nov, sha256 89d0b97a9ebc (`private/agy-bin-next`, locked) | eval-runner |
| 1.5.18 default agent | the same | agy's default |

Order, mirrored: 1.5.15 own, 1.5.17 own, 1.5.18 own, 1.5.18 default, then the same backwards. Eight runs, one five-hour window.

**Price** (changed): five-hour points per 1,000 *weighted* tokens over an arm's two runs, where a weighted token is one input
token, a cached input token counts a tenth and an output token five (Neon's list prices, the weighting of #1890). Output alone
would make the default agent look dear, because its start text is twice as long. Part C on 1.5.15: about 0.010; part C17 on
1.5.17: about 0.040. **Cheap** is at most 0.016, **dear** at least 0.025.

**Answers.** When 1.5.15 is not cheap, nothing is measured against it: unclear. Otherwise, each arm by itself:
1.5.17 dear = the version is the cause of C17's price (cheap = not the version, or fixed on Google's side); 1.5.18 own agent
dear = not fixed (cheap = fixed); 1.5.18 default agent dear = the owner's normal use pays the same (cheap = not hit). An arm
between the two lines is unclear. Faults (a run that is not valid, a refilled window, an unreadable meter) give no answer.

**Cost:** 4 to 5 weekly points, about 30 minutes. Google reset the meters on 26 Nov (weekly 100% at 13:53, next weekly
refresh 3 Dec). C17 stays paused at 9 of 44 runs.

## Result, 26 November 2026, 14:03 to 14:29 (eight valid runs, no fault)

Five-hour points per 1,000 weighted tokens, over each arm's two runs (runs in order; agy's logs: two model calls per run, the
right version each time, no safety-monitor model call; agy's setup unchanged):

| Arm | Run 1 | Run 2 | Price | Level |
|---|---|---|---|---|
| 1.5.15 own agent | 0.0147 | 0.0137 | 0.0142 | cheap |
| 1.5.17 own agent | 0.0398 | 0.0371 | 0.0385 | dear |
| 1.5.18 own agent | 0.0397 | 0.0353 | 0.0375 | dear |
| 1.5.18 default agent | 0.0121 | 0.0116 | 0.0119 | cheap |

**Answers by the rules:** 1.5.17 is dear with the bench's own agent, so the version is the cause of C17's price. 1.5.18 is still
dear with an own agent: not fixed. 1.5.18's default agent is cheap: the owner's normal use is not hit. Same tokens in every
own-agent run (input about 19,800, cached 9,200, output 9,500 to 11,700). The meter: weekly 100.00% to 94.42%.

The ratio is about 2.7 here, not the 4.00 of #1890: the cheap runs all read 1.007 five-hour points, which looks like the meter's
smallest step, so a cheap run's true cost may be lower. The answers do not depend on it.

