# Slop-to-simple substitutions

This table is ours, not the ASD dictionary. It maps the words AI-generated docs overuse to plain replacements. If the word carries no fact, delete it instead of replacing it.

| Slop | Write instead |
|---|---|
| leverage, utilize | use |
| in order to | to |
| prior to | before |
| ensure | confirm, verify, check, or determine in Plain mode (never replace `confirm` with `verify`). Use `make sure that` in Strict mode. |
| `verify whether` | check whether, determine whether |
| verify [unexpected/anomalous/malicious indicator] | identify, locate, look for |
| it is worth noting that | (delete) |
| it's important to | (delete, then state the fact) |
| simply, just, easily, seamless, seamlessly, effortlessly | (delete) |
| robust, powerful, comprehensive, performant | (delete, or give the measurable property) |
| functionality | function, feature |
| enables you to, allows you to | you can |
| is designed to, aims to | (delete, then say what it does) |
| facilitate | help, make possible |
| dive into, delve into | read, examine |
| when it comes to | for |
| in the event that | if |
| due to the fact that | because |
| as needed, as necessary | (state the condition) |
| and/or | Pick one, or write "X, or Y, or both" |
| e.g. / i.e. / etc. | for example / that is / (name the items) |
| gracefully handles | (say what it does: "retries three times, then stops") |
| out of the box | by default |
| under the hood | internally |
| blazingly fast | fast (give the number) / (delete) |
| streamline | make simpler, make faster |
| plethora, myriad | many |
| addresses the issue, tackles | corrects the fault, removes the error |
| pivotal, crucial, crucially, paramount | important |
| tapestry, testament, synergy | (delete) |
| interplay | interaction (or delete) |
| intricate | complex |
| vibrant, nuanced, multifaceted | (delete, or name the parts) |
| realm, landscape (metaphorical) | area |
| groundbreaking, cutting-edge, state-of-the-art, innovative, unprecedented | new (or delete) |
| transformative, game-changer | (delete, then say what changes) |
| revolutionize | change |
| showcase, underscore, emphasize | show |
| foster, empower, bolster | help, support, let |
| harness | use |
| enhance | improve |
| elevate | increase |
| furthermore, moreover | also |
| in conclusion, in summary, at the end of the day | (delete) |
| embark, endeavor | start, try |
| meticulous, meticulously | careful, carefully |
| holistic | full |
| paradigm | model |
| navigate (metaphorical) | go to |
| boasts | has |
| nestled, in the heart of | (delete, then give the location or the fact) |
| bustling | busy |
| that being said, notwithstanding | but |
| I hope this helps, let's dive in | (delete) |
| closed-loop | gloss on first use, or write plain phrasing ("re-test from the analyst host to confirm that the block works") |

## Verification and inspection verbs (Plain mode)

In Plain practitioner mode, choose precise verbs by intent instead of locking onto `verify` or repeating "make sure that":

- Permitted verbs: `verify`, `confirm`, `check`, `determine`, `identify`, `locate`, `inspect`, and `observe`.
- Never replace `confirm` with `verify`.
- Ban `verify whether`. Write "check whether" or "determine whether".
- Ban "verify [anomalous indicator]". Write "identify", "locate", or "look for".
- Avoid back-to-back "Verify ... Verify that ..." sentences. Do not end more than half of your steps with "Verify that ...".
- In Strict mode, follow the dictionary rulings in `references/strict-vocabulary.md` (`make sure that`, `examine`, `measure`, `do a check of`).

## Prepositions and impersonal phrasing (Plain mode)

- `with` vs `using` or `via`: prefer `with` by default. If `with` clusters three or more times across two adjacent sentences, or sounds awkward before a command, use `using` or `via` or rewrite the clause. In Strict mode, use `with` and no "-ing" verbs.
- Impersonal remediation scope: prefer impersonal phrasing ("that are no longer required" instead of "that you no longer need") in hardening and cleanup scope.
- Active subject: keep the practitioner as the active subject. Do not anthropomorphize log files ("Use these log files to correlate ...", not "These log files correlate ...").
