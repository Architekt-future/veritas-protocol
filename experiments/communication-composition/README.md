# Signal composition: offline measurement control

Research question: can a receiver apply two already encountered meanings to an
unseen combination? Do not conflate this with learning a new convention,
deliberately hiding information, or consciousness.

Run `node fixture.mjs` and `node --test fixture.test.mjs` in this directory.

## Fixture and result

The toy world is a 4 x 4 grid (two attributes with four values each). Each of
four folds holds out a different diagonal: all attribute values occur equally
often in 12 demonstrations, and the 4 withheld pairs are all new. Across 32
deterministic symbol/ordering seeds, every pair appears once in transfer per
seed. A whole-pair code and a factored code use the same set of two-symbol
messages within each fixture; only the assignment changes. Receiver baselines
see demonstrations and a message, never its target pair.

| Receiver or intervention | Seen | Withheld |
| --- | ---: | ---: |
| Whole-pair lookup on whole-pair code | 1536/1536 | 0/512, abstains |
| Whole-pair lookup on factored code | 1536/1536 (by construction) | 0/512, abstains |
| Whole-pair lookup with a forced-choice fallback | 1536/1536 | 128/512 |
| No signal, four balanced candidates | n/a | 128/512 |
| Factor-by-position receiver on proper messages | 1536/1536 | 512/512 |
| Factor receiver with exchanged held-out messages | n/a | 0/512 |

The exchanged-message intervention preserves the whole multiset of signals and
changes each test target's message by design. Zero here is a mechanical check,
not a statistical chance level. The forced-choice baseline always picks the
same displayed candidate within a fold; its 25% follows from balance, not a
model estimate. The two artificial decoders are deliberately different, and
the factor receiver is explicitly told the positional schema by its code. The
scores validate the fixture, not spontaneous composition or generalization to
real communicative settings. No model/API calls, spend, or external data.

## Next model-facing distinction

First measure plain recall and prescribed composition with the **same**
receiver/model and matched budgets, in fresh contexts with frozen training
transcripts and no feedback in transfer. Give the receiver only a message and
four shuffled candidates. Score format failures and abstentions separately.
Compare intact messages, no signal, and substituted messages; on substitution
report both original-target accuracy and whether the receiver follows the
substituted meaning. Equalize message width, amount of feedback, and number
of examples. Use dyad/seed, not the individual item, as the replication unit.

Only after that calibration, test development of a convention: assign separate
sender/receiver contexts and randomly named attributes; give no dictionary
and no instruction that position encodes an attribute. Allow training feedback
only on the 12 examples, then freeze histories, test novel pairs, and cross
otherwise identical dyads that did not interact. Inspect transcripts for
pre-existing shared conventions and measure how much same-dyad interaction
adds over the cross-dyad control. More than one mapping is possible; do not
infer emergence from mere success or use generalization to claim consciousness.
All action is selecting a synthetic grid cell; no tools, resources, or network
for either participant.

Motivation: [Kholodniak, Dec 2026](https://www.linkedin.com/pulse/качка-декарта-заговорила-незнайомою-мовою-дмитро-холодняк-ajh4e/).
