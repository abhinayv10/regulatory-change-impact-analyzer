"""Planted-edit benchmark for the regulatory analyser.

Takes the real circulars in data/circulars/ (scripts/fetch_circulars.py),
plants known edits with benchmark/perturb.py, runs each system, and scores it
against the planted truth. Circulars are split once into development and test
sets; thresholds are tuned on development circulars only and the test set is
scored once with the chosen settings.

    python scripts/run_benchmark.py                # dev tuning + test
    python scripts/run_benchmark.py --variants 10 --seed 0
    python scripts/run_benchmark.py --split-file benchmark/split_v2.json   # fixed dev/test lists

Writes results/benchmark/<date>_seed<seed>/: config.json, dev_grid.json,
test_summary.json, test_variants.jsonl and summary.md.
"""
import argparse
import datetime as dt
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)  # the analyser reads config.yaml from the working directory

from analysis.segmenter import segment_text  # noqa: E402
from benchmark.corpus import load_corpus, render  # noqa: E402
from benchmark.perturb import make_variant, truth_of  # noqa: E402
from benchmark.score import predicted_sets, score_variant, summarise  # noqa: E402
from benchmark.systems import SYSTEMS, run_system  # noqa: E402

SHIPPED_THRESHOLD = 72.0   # config.yaml fuzzy_matching.threshold
GRID = [40, 50, 55, 60, 65, 70, 72, 75, 80, 85, 90]


def split_docs(docs, seed, test_frac=0.4):
    """Split by circular, stratified by source, once per seed."""
    dev, test = [], []
    for src in sorted({d["source"] for d in docs}):
        group = sorted((d for d in docs if d["source"] == src), key=lambda d: d["id"])
        random.Random(f"split-{seed}-{src}").shuffle(group)
        k = max(1, round(len(group) * test_frac))
        test += group[:k]
        dev += group[k:]
    return dev, test


def build_variants(docs, n_variants, seed, n_edits):
    out = []
    for d in docs:
        donors = [u for o in docs if o["id"] != d["id"] for u in o["units"]]
        for k in range(n_variants):
            rng = random.Random(f"variant-{seed}-{d['id']}-{k}")
            v = make_variant(d, donors, rng, n_edits=n_edits)
            old_c, new_c = segment_text(render(v["old"])), segment_text(render(v["new"]))
            assert len(old_c) == len(v["old"]) and len(new_c) == len(v["new"]), d["id"]
            out.append({"doc": d["id"], "k": k, "variant": v, "truth": truth_of(v),
                        "old_c": old_c, "new_c": new_c})
    return out


def evaluate(variants, system, threshold):
    c = Counter()
    for v in variants:
        al = run_system(system, v["old_c"], v["new_c"], threshold)
        c += score_variant(predicted_sets(al, v["old_c"], v["new_c"]), v["truth"])
    return summarise(c)


def fmt(x):
    return "n/a" if x is None else f"{x:.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", type=int, default=10, help="variants per circular")
    ap.add_argument("--edits", type=int, default=4, help="planted edits per variant")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--split-file", help="JSON with 'dev' and 'test' circular ids (default: random split by seed)")
    args = ap.parse_args()

    docs = load_corpus()
    if args.split_file:
        split = json.loads(Path(args.split_file).read_text())
        dev = [d for d in docs if d["id"] in split["dev"]]
        test = [d for d in docs if d["id"] in split["test"]]
    else:
        dev, test = split_docs(docs, args.seed)
    dev_v = build_variants(dev, args.variants, args.seed, args.edits)
    test_v = build_variants(test, args.variants, args.seed, args.edits)

    # 1. Tune each system's threshold on development circulars only.
    grid, chosen = {}, {}
    for name in SYSTEMS:
        if name == "difflib_baseline":
            chosen[name] = None
            continue
        grid[name] = {t: evaluate(dev_v, name, t) for t in GRID}
        chosen[name] = max(GRID, key=lambda t: (grid[name][t]["change_detection"]["f1"] or 0,
                                                grid[name][t]["alignment"]["f1"] or 0))

    # 2. Score the test circulars once.
    runs = [("difflib_baseline", None, "baseline")]
    runs.append(("greedy_fuzzy", SHIPPED_THRESHOLD, "original threshold"))
    for name in ("greedy_fuzzy", "hungarian_fuzzy", "hungarian_tfidf"):
        runs.append((name, chosen[name], "tuned on dev"))
    test_results = [{"system": n, "threshold": t, "setting": s, **evaluate(test_v, n, t)} for n, t, s in runs]

    out = ROOT / "results" / "benchmark" / (f"{dt.date.today().isoformat()}_seed{args.seed}" + (f"_{Path(args.split_file).stem}" if args.split_file else ""))
    out.mkdir(parents=True, exist_ok=True)
    edit_counts = lambda vs: dict(Counter(e["type"] for v in vs for e in v["variant"]["edits"]))
    config = {
        "date": dt.datetime.now().isoformat(timespec="seconds"), "seed": args.seed,
        "variants_per_circular": args.variants, "edits_per_variant": args.edits,
        "threshold_grid": GRID, "selection": "max change-detection F1 on dev, ties by alignment F1",
        "dev_circulars": [d["id"] for d in dev], "test_circulars": [d["id"] for d in test],
        "dev_variants": len(dev_v), "test_variants": len(test_v),
        "dev_planted_edits": edit_counts(dev_v), "test_planted_edits": edit_counts(test_v),
        "chosen_thresholds": chosen, "split_file": args.split_file,
    }
    (out / "config.json").write_text(json.dumps(config, indent=1))
    (out / "dev_grid.json").write_text(json.dumps(grid, indent=1))
    (out / "test_summary.json").write_text(json.dumps(test_results, indent=1))
    with open(out / "test_variants.jsonl", "w", encoding="utf-8") as f:
        for v in test_v:
            f.write(json.dumps({"doc": v["doc"], "k": v["k"], "edits": v["variant"]["edits"]}) + "\n")

    lines = [f"# Planted-edit benchmark, test circulars ({len(test)} circulars, {len(test_v)} variants)", "",
             f"Planted edits on test: {config['test_planted_edits']}", "",
             "| System | Threshold | Alignment F1 | Change P | Change R | Change F1 | Numeric P | Numeric R | Harmless edits flagged |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in test_results:
        cd, nu = r["change_detection"], r["numeric_change"]
        lines.append(f"| {r['system']} ({r['setting']}) | {r['threshold'] or '-'} | {fmt(r['alignment']['f1'])} | "
                     f"{fmt(cd['precision'])} | {fmt(cd['recall'])} | {fmt(cd['f1'])} | {fmt(nu['precision'])} | "
                     f"{fmt(nu['recall'])} | {fmt(r['harmless_false_alarm_rate'])} |")
    lines += ["", "Recall by edit type. The last column covers only planted date changes that follow a deadline "
              "phrase (by, on or before, from, till, extended to...): n = " + str(test_results[0]["date_total"]) + ".", ""]
    types = sorted({t for r in test_results for t in r["recall_by_edit_type"]})
    lines += ["| System | " + " | ".join(types) + " | new deadline date in deadline list |", "|---" * (len(types) + 2) + "|"]
    for r in test_results:
        rb = r["recall_by_edit_type"]
        lines.append(f"| {r['system']} ({r['setting']}) | " + " | ".join(
            f"{fmt(rb[t]['recall'])} (n={rb[t]['n']})" if t in rb else "n/a" for t in types)
            + f" | {fmt(r['deadline_date_new_value_extracted'])} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nchosen thresholds (dev): {chosen}\nwritten to {out}")


if __name__ == "__main__":
    main()
