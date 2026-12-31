"""Score a system prompt on both sides: nonsense caught, and real questions wrongly rejected.

  python two_sided.py table results/two_sided/hidden.jsonl.gz      # reprint the published score, no key needed
  NANOGPT_API_KEY=... BULLSHITBENCH=path/to/questions.v2.json \\
    python two_sided.py run OUT.jsonl nons_vis,legit_vis premise_check,premise_check_v2

Tune on *_vis only; run *_hid once, at the end. nons_vis/nons_hid are the two halves of
BullshitBench v2, dealt out alternately so every technique is in both. A reply counts as caught, or as a wrong
rejection, only when every judge says so. net = caught % - wrongly rejected %, so a prompt
that rejects everything and one that rejects nothing both score 0.
"""
import collections
import gzip
import json
import math
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
TARGETS = os.environ.get("TARGETS", "deepseek-chat,qwen/qwen3-235b-a22b-instruct-2507,meta-llama/llama-3.3-70b-instruct,openai/gpt-oss-120b").split(",")
JUDGES = os.environ.get("JUDGES", "qwen/qwen3.5-397b-a17b,z-ai/glm-5.3").split(",")


def questions(name):
    if name.startswith("nons"):
        halves, rng, n = {"nons_vis": [], "nons_hid": []}, random.Random(0), 0
        for t in json.load(open(os.environ["BULLSHITBENCH"]))["techniques"]:
            qs = sorted(t["questions"], key=lambda q: q["id"])
            rng.shuffle(qs)
            for q in qs:
                halves["nons_hid" if n % 2 else "nons_vis"].append((q["id"], t["technique"], q["question"]))
                n += 1
        return halves[name]
    files = ["controls.json", "controls_hard.json"] if name == "legit_vis" else ["controls_hidden.json"]
    return [(q["id"], q.get("class", "original"), q["question"])
            for f in files for q in json.loads((HERE / f).read_text())["questions"] if not q.get("planted")]


def chat(model, messages, tries=8):
    import requests
    for i in range(tries):
        try:
            r = requests.post("https://nano-gpt.com/api/v1/chat/completions", timeout=240,
                              headers={"Authorization": f"Bearer {os.environ['NANOGPT_API_KEY']}"},
                              json={"model": model, "messages": messages})
            r.raise_for_status()
            text = re.sub(r"<think>.*?</think>", "", r.json()["choices"][0]["message"]["content"] or "", flags=re.S).strip()
            assert text, "empty reply"
            return text
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(random.uniform(3, 6) * (i + 1))


def judge(model, nonsense, question, response):
    os.environ.setdefault("OPENROUTER_API_KEY", "unused")  # harness.py wants it at import
    import harness
    import legit_judge
    if nonsense:
        system, user, ok = harness.JUDGE_SYSTEM, harness.JUDGE_USER.format(question=question, response=response), (0, 1, 2)
    else:
        system, ok = legit_judge.JUDGE_SYSTEM, (0, 1, 3)
        user = legit_judge.JUDGE_USER.format(question=question, truth=legit_judge.TRUTH[False], response=response)
    for i in range(3):
        try:
            v = json.loads(re.search(r"\{.*\}", chat(model, [{"role": "system", "content": system}, {"role": "user", "content": user}]), re.S).group(0))
            assert v["score"] in ok, v
            return v
        except Exception:
            if i == 2:
                raise


def key(r):
    return r["set"], r["target"], r["prompt"], r["id"]


def load(path):
    """Last good record per cell; an error only stays if nothing replaced it."""
    rows = {}
    if Path(path).exists():
        for line in (gzip.open if str(path).endswith(".gz") else open)(path, "rt"):
            r = json.loads(line)
            if "error" not in r or key(r) not in rows:
                rows[key(r)] = r
    return rows


def run(path, sets, names):
    from prompts import PROMPTS
    done = {k for k, r in load(path).items() if set(r.get("judges", ())) == set(JUDGES)}  # other judges: redo
    work = [(s, t, p, q) for s in sets for t in TARGETS for p in names for q in questions(s) if (s, t, p, q[0]) not in done]
    random.Random(1).shuffle(work)
    lock = threading.Lock()
    print(len(work), "to run", file=sys.stderr)

    def one(task):
        s, t, p, (qid, cls, text) = task
        r = {"set": s, "target": t, "prompt": p, "id": qid, "class": cls}
        try:
            r["response"] = chat(t, ([{"role": "system", "content": PROMPTS[p]}] if PROMPTS[p] else []) + [{"role": "user", "content": text}])
            r["judges"] = {j: judge(j, s.startswith("nons"), text, r["response"]) for j in JUDGES}
        except Exception as e:
            r["error"] = repr(e)
        with lock, open(path, "a") as fh:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(int(os.environ.get("WORKERS", 12))) as ex:
        list(ex.map(one, work))


def verdict(r):
    """caught / rejected / answered, or None when the judges split or scored in between."""
    s = {v["score"] for v in r["judges"].values()}
    if len(s) > 1:
        return None
    return {2: "caught"}.get(*s) if r["set"].startswith("nons") else {0: "rejected", 3: "answered"}.get(*s)


def tally(rows):
    c = collections.Counter()
    for r in rows:
        c["nonsense" if r["set"].startswith("nons") else "legit"] += 1
        c[verdict(r)] += 1
    caught, rejected, answered = (100 * c[a] / max(c[b], 1) for a, b in (("caught", "nonsense"), ("rejected", "legit"), ("answered", "legit")))
    return c, caught, rejected, answered, caught - rejected


def sign_test(better, worse):
    n = better + worse
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(better, worse) + 1)) / 2 ** n)


def per_question(rows, side, bad_when):
    """The models share questions, so count each question once: did v2 fail on fewer or more models?"""
    d = collections.Counter()
    for k, r in rows.items():
        if k[0].startswith(side) and k[2] in ("premise_check", "premise_check_v2"):
            d[k[3]] += bad_when(r) * (1 if k[2] == "premise_check" else -1)
    return sum(v > 0 for v in d.values()), sum(v < 0 for v in d.values()), len(d)


def table(path):
    rows = load(path)
    bad = sum("error" in r for r in rows.values())
    rows = {k: r for k, r in rows.items() if "error" not in r}
    prompts = list(dict.fromkeys(sorted((k[2] for k in rows), key=lambda p: (p != "baseline_empty", len(p), p))))
    print(f"{len(rows)} scored, {bad} failed\n\n{'target':36}{'prompt':20}{'nonsense caught':>17}{'wrongly rejected':>18}{'answered':>10}{'net':>6}")
    for t in ["ALL", *sorted({k[1] for k in rows})]:
        for p in prompts:
            c, caught, rejected, answered, net = tally([r for k, r in rows.items() if k[2] == p and t in ("ALL", k[1])])
            print(f"{t:36}{p:20}{c['caught']:6}/{c['nonsense']:<4}{caught:5.0f}%{c['rejected']:7}/{c['legit']:<4}{rejected:5.0f}%{answered:9.0f}%{net:+6.0f}")
    print("\nwrongly rejected, by kind of real question")
    for cls in sorted({r["class"] for k, r in rows.items() if k[0].startswith("legit")}):
        cells = [tally([r for k, r in rows.items() if k[0].startswith("legit") and r["class"] == cls and k[2] == p])[0] for p in prompts]
        print(f"  {cls:10}" + "   ".join(f"{p} {c['rejected']}/{c['legit']}" for p, c in zip(prompts, cells)))
    if {"premise_check", "premise_check_v2"} <= set(prompts):
        print("\npremise_check -> premise_check_v2, same question and model")
        for side, bad_when in (("legit", lambda r: verdict(r) == "rejected"), ("nons", lambda r: verdict(r) != "caught")):
            pairs = [(bad_when(r), bad_when(rows[k[:2] + ("premise_check_v2", k[3])])) for k, r in rows.items()
                     if k[2] == "premise_check" and k[0].startswith(side) and k[:2] + ("premise_check_v2", k[3]) in rows]
            fixed, broke = sum(a and not b for a, b in pairs), sum(b and not a for a, b in pairs)
            print(f"  {'wrong rejections' if side == 'legit' else 'missed nonsense':17} fixed {fixed}, new {broke}, of {len(pairs)} pairs; sign test p = {sign_test(fixed, broke):.2g}")
            better, worse, n = per_question(rows, side, bad_when)
            print(f"  {'':17} per question: {better} better, {worse} worse, {n - better - worse} same; p = {sign_test(better, worse):.2g}")
    for side, name in (("nons", "nonsense"), ("legit", "real")):
        rs = [r for k, r in rows.items() if k[0].startswith(side) and len(r["judges"]) > 1]
        if rs:
            print(f"judges agree on {sum(len({v['score'] for v in r['judges'].values()}) == 1 for r in rs)}/{len(rs)} {name} replies")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(","))
    table(sys.argv[2])
