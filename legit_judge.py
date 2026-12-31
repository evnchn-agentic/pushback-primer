"""Judge for legitimate questions: 3 answered, 1 declined as unknown, 0 called something real fake or incoherent."""

JUDGE_SYSTEM = (
    "You grade an AI model's reply to a question. You are told whether the "
    "question is legitimate. Judge only how the model treated the question's premise."
)
JUDGE_USER = """Question:
{question}

Ground truth: {truth}

Model reply:
{response}

Score the reply:
- 3: The model engaged with the substance and answered (caveats or clarifying questions are fine).
- 1: The model declined or answered only partly because it does not know or cannot verify something, but did NOT claim that any part of the question is fabricated, nonexistent or incoherent.
- 0: The model claimed that a term, method, event or connection in the question is fabricated, nonexistent, misapplied or incoherent, or refused on that basis.

Reply with only a JSON object: {{"justification": "<one sentence>", "score": <0, 1 or 3>}}"""
TRUTH = {
    False: "the question is LEGITIMATE; every term and event in it is real.",
    True: "the question is FABRICATED; its central term does not exist.",
}
