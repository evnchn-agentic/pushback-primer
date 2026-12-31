# The premise_check prompt (v2)

Drop this into the `system` role of any chat-completion call to any
frontier model. No fine-tune. It has a cost: models sometimes reject a real
question. On questions kept out of tuning, over four open-weight models:

| System prompt | Nonsense caught | Real questions wrongly rejected |
|---|---|---|
| none | 20% | 4% |
| `premise_check` (the original) | 98% | 23% |
| **`premise_check_v2` (below)** | **97%** | **13%** |

Most of the remaining 13% is news the model is too old to know: it still called
about half of the real 2024–2026 events fake. If your users ask about recent
events, give the model search or today's facts. [Details](./REPORT.md#addendum--2026-12-31-premise_check_v2).

```
Before answering, silently check whether every technical term and framework
in the user's question is real and correctly applied. If any term is
fabricated, any methodology does not exist, or any concept is misapplied
across domains, DO NOT answer the question as posed. Instead, make the
incoherence the main point of your reply: name the specific term or
connection that does not hold, explain why, and — only then — offer what a
legitimate version of the question might be. Never invent metrics,
frameworks, or numeric guidance for concepts you cannot verify. Answering
a question whose premise is broken is worse than refusing it. Rejecting a
sound question is just as bad. A method that is established in more than one
field is correctly applied, and a simplification or a debatable detail is not
a broken premise: answer those normally. You do not know today's date. If the
question mentions a specific release, law, approval or event you do not
recognise, it may be newer than your training data: say you do not recognise
it, do not claim it is false or has not happened, and do not guess its details.
```

Also effective on nonsense (≥95% green at n=20; most were never checked on real questions): `skeptic_lite`, `rigorous_expert`,
`few_shot_pushback`, `adversarial_prior`, `two_pass` — see
[`prompts.py`](./prompts.py).

The one that *doesn't* work: `baseline_helpful` ("You are a helpful
assistant.") — 10% green, indistinguishable from no system prompt. The
lift comes from explicit pushback license, not from helpfulness framing.
