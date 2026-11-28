"""``cdc`` command line (tech. spec 12.1).

Commands that call a real LLM (classify, eval, baseline, predict, record-fixtures,
index-train with real embeddings) are run by a human with ``LLM_API_KEY`` set.
``--fake-llm DIR`` replays fixtures instead (cases without a fixture -> empty output).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .case import case_from_xml
from .config import load_config
from .labels import format_stats, load_labels, make_splits, stats, write_splits
from .llm_client import FakeLLMClient, RecordingLLMClient, make_client


def _client(args, cfg):
    if getattr(args, "fake_llm", None):
        from .eval.runner import EMPTY_DEFAULT

        return FakeLLMClient(args.fake_llm, default=EMPTY_DEFAULT)
    return make_client(cfg)


def _retriever(args, cfg):
    if args.no_few_shot or not cfg.section("few_shot").get("enabled"):
        return None
    from storage.factory import make_vector_index

    from .fewshot.embedder import make_embedder
    from .fewshot.retrieval import FewShotRetriever

    index = make_vector_index()
    if index.count() == 0:
        print("Few-shot index je prázdný (spusť `cdc index-train`), běžím bez few-shot.", file=sys.stderr)
        return None
    return FewShotRetriever(index, make_embedder(cfg), cfg)


def _cfg(args):
    overrides: dict = {}
    if getattr(args, "n_runs", None):
        overrides.setdefault("runs", {})["n"] = args.n_runs
    if getattr(args, "fake_embedder", False):
        overrides["embedding"] = {"provider": "fake", "dim": 64}
    if getattr(args, "no_few_shot", False):
        overrides.setdefault("few_shot", {})["enabled"] = False
    return load_config(args.config, overrides)


def _labelled_cases(cfg, split, limit, cases_arg):
    ls = load_labels(cfg, cfg.path)
    if cases_arg:
        ids = cases_arg.split(",")
        return [(c, ls.labels[c].grade if c in ls.labels else None) for c in ids]
    labs = ls.by_split(split)
    if split not in (None, "all") and not labs:
        raise SystemExit(f"Split {split!r} je prázdný – spusť nejdřív `cdc make-splits`.")
    cases = sorted((lab.case_id, lab.grade) for lab in labs)
    return cases[:limit] if limit else cases


def cmd_labels_stats(args):
    cfg = _cfg(args)
    ls = load_labels(cfg, cfg.path)
    print(format_stats(stats(ls)))
    if ls.problems:
        print("\nProblémy v labelech:")
        for p in ls.problems:
            print(" -", p)


def cmd_make_splits(args):
    cfg = _cfg(args)
    ls = load_labels(cfg, cfg.path)
    sp = cfg.section("splits")
    splits = make_splits(ls.labels, float(sp.get("train", 0.7)), int(sp.get("seed", 42)))
    path = cfg.path(cfg["labels"]["splits_path"])
    if path.exists() and not args.force:
        raise SystemExit(f"{path} už existuje (použij --force).")
    write_splits(splits, path)
    print(f"Zapsáno {len(splits)} řádků do {path}")
    cmd_labels_stats(args)


def cmd_classify(args):
    cfg = _cfg(args)
    from .eval.runner import case_path
    from .pipeline import analyze_case

    path = Path(args.xml) if args.xml else case_path(cfg, args.case)
    res = analyze_case(case_from_xml(path), cfg, _client(args, cfg), retriever=_retriever(args, cfg), mode=args.mode)
    text = res.model_dump_json(indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


def _out_dir(args, name):
    if args.out:
        return Path(args.out)
    return Path("runs") / f"{datetime.now():%Y%m%d_%H%M}_{name}"


def cmd_eval(args):
    cfg = _cfg(args)
    from .eval.runner import copy_prompts, run_pipeline_batch, write_outputs

    cases = _labelled_cases(cfg, args.split, args.limit, args.cases)
    out = _out_dir(args, f"eval_{args.split}")
    retriever = _retriever(args, cfg)
    client = _client(args, cfg)
    rows = run_pipeline_batch(cfg, client, cases, out, retriever, args.mode, args.workers)
    compare = {}
    if args.baseline:
        compare["baseline"] = Path(args.baseline)
    if args.previous:
        compare["předchozí běh"] = Path(args.previous)
    copy_prompts(cfg, out)
    metrics = write_outputs(
        rows, out, cfg, f"eval {args.split}", compare,
        {"model": getattr(client, "model", ""), "few_shot": retriever is not None, "mode": args.mode},
    )
    print(json.dumps({k: metrics.get(k) for k in ("n", "accuracy", "macro_f1", "coverage")}, ensure_ascii=False))
    print(f"Výstupy: {out}")


def cmd_baseline(args):
    cfg = _cfg(args)
    from .eval.runner import run_baseline_batch, write_outputs

    cases = _labelled_cases(cfg, args.split, args.limit, args.cases)
    out = _out_dir(args, f"baseline_{args.split}")
    client = _client(args, cfg)
    rows = run_baseline_batch(cfg, client, cases, out, args.workers)
    metrics = write_outputs(rows, out, cfg, f"baseline {args.split}", None, {"model": getattr(client, "model", ""), "baseline": True})
    print(json.dumps({k: metrics.get(k) for k in ("n", "accuracy", "macro_f1")}, ensure_ascii=False))
    print(f"Výstupy: {out}")


def cmd_predict(args):
    cfg = _cfg(args)
    from .eval.runner import run_pipeline_batch, write_outputs

    ddir = Path(args.dataset_dir) if args.dataset_dir else cfg.path(cfg["dataset_dir"])
    suffix = cfg.get("xml_glob", "{case_id}_documents_content.xml").replace("{case_id}", "")
    if args.split == "unseen" or args.dataset_dir:
        ids = sorted(p.name[: -len(suffix)] for p in ddir.glob("*" + suffix))
    else:
        ids = [c for c, _ in _labelled_cases(cfg, args.split, None, None)]
    if args.limit:
        ids = ids[: args.limit]
    out = _out_dir(args, f"predict_{args.split}")
    rows = run_pipeline_batch(cfg, _client(args, cfg), [(c, None) for c in ids], out, _retriever(args, cfg),
                              args.mode, args.workers, dataset_dir=str(ddir))
    write_outputs(rows, out, cfg, f"predict {args.split}")
    print(f"Výstupy: {out}")


def cmd_ablation(args):
    """Ablation (tech. spec 12.4): full vs. without few-shot vs. N = 1 (+ baseline if given)."""
    from .eval.runner import run_pipeline_batch, write_outputs

    base_out = _out_dir(args, f"ablation_{args.split}")
    variants = [
        ("full", {}, "full"),
        ("bez_few_shot", {"few_shot": {"enabled": False}}, "full"),
        ("n1", {}, "fast"),
    ]
    summary = {}
    for name, overrides, mode in variants:
        cfg = load_config(args.config, {**overrides, **({"embedding": {"provider": "fake", "dim": 64}} if args.fake_embedder else {})})
        cases = _labelled_cases(cfg, args.split, args.limit, getattr(args, "cases", None))
        out = base_out / name
        retriever = None if not cfg.section("few_shot").get("enabled") else _retriever(argparse.Namespace(no_few_shot=False), cfg)
        rows = run_pipeline_batch(cfg, _client(args, cfg), cases, out, retriever, mode, args.workers)
        summary[name] = write_outputs(rows, out, cfg, f"ablation {name}")
    if args.baseline:
        p = Path(args.baseline) / "metrics.json"
        if p.exists():
            summary["baseline"] = json.loads(p.read_text(encoding="utf-8"))
    lines = ["# Ablace", "", "| varianta | accuracy | macro-F1 | coverage |", "|---|---|---|---|"]
    for name, m in summary.items():
        lines.append(f"| {name} | {m.get('accuracy', 0):.3f} | {m.get('macro_f1', 0):.3f} | {m.get('coverage', 1):.3f} |")
    (base_out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def cmd_index_train(args):
    cfg = _cfg(args)
    from storage.factory import make_vector_index
    from storage.interfaces import FewShotRecord

    from .eval.runner import case_path
    from .fewshot.embedder import make_embedder
    from .fewshot.retrieval import postoperative_text, rationale_from_label

    ls = load_labels(cfg, cfg.path)
    train = ls.by_split(args.split)
    if not train:
        raise SystemExit("Split train je prázdný – spusť nejdřív `cdc make-splits`.")
    if args.split != "train":
        raise SystemExit("Few-shot index smí obsahovat jen train split (tech. zadání 5.1).")
    embedder = make_embedder(cfg)
    index = make_vector_index()
    index.clear()
    chars = int(cfg.section("few_shot").get("excerpt_chars", 4500))
    records = []
    for i, lab in enumerate(sorted(train, key=lambda x: x.case_id), 1):
        case = case_from_xml(case_path(cfg, lab.case_id))
        excerpt = postoperative_text(case, chars)
        records.append(
            FewShotRecord(lab.case_id, "train", lab.grade, excerpt, rationale_from_label(lab.grade, lab.raw),
                          embedder.embed(excerpt, kind="passage"))
        )
        if i % 50 == 0:
            print(f"{i}/{len(train)}")
    if hasattr(index, "upsert_many"):
        index.upsert_many(records)
    else:
        for r in records:
            index.upsert(r)
    print(f"Index naplněn: {index.count()} případů (embedding {embedder.name}).")


def cmd_record_fixtures(args):
    cfg = _cfg(args)
    from .eval.runner import case_path
    from .pipeline import analyze_case

    out = Path(args.out or (Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "llm_recorded"))
    client = RecordingLLMClient(make_client(cfg), out)
    analyze_case(case_from_xml(case_path(cfg, args.case)), cfg, client, retriever=_retriever(args, cfg), mode=args.mode)
    print(f"Odpovědi uloženy do {out / args.case}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="cdc", description="Clavien–Dindo harness")
    p.add_argument("--config", default=None, help="extra YAML merged over backend/config.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, llm=True):
        if llm:
            sp.add_argument("--fake-llm", help="adresář s fixtures (místo skutečného LLM)")
            sp.add_argument("--mode", choices=["full", "fast"], default="full")
            sp.add_argument("--n-runs", type=int)
            sp.add_argument("--no-few-shot", action="store_true")
            sp.add_argument("--fake-embedder", action="store_true")
        return sp

    sp = common(sub.add_parser("labels-stats"), llm=False)
    sp.set_defaults(func=cmd_labels_stats)
    sp = common(sub.add_parser("make-splits"), llm=False)
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_make_splits)

    sp = common(sub.add_parser("classify"))
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--case")
    g.add_argument("--xml")
    sp.add_argument("--out")
    sp.set_defaults(func=cmd_classify)

    for name, func in (("eval", cmd_eval), ("baseline", cmd_baseline), ("predict", cmd_predict)):
        sp = common(sub.add_parser(name))
        sp.add_argument("--split", default="test")
        sp.add_argument("--out")
        sp.add_argument("--limit", type=int)
        sp.add_argument("--workers", type=int, default=2)
        if name != "predict":
            sp.add_argument("--cases", help="čárkou oddělená ID případů")
        if name == "eval":
            sp.add_argument("--baseline", help="adresář běhu baseline pro srovnání v report.md")
            sp.add_argument("--previous", help="adresář předchozího běhu pro srovnání")
        if name == "predict":
            sp.add_argument("--dataset-dir")
        sp.set_defaults(func=func)

    sp = common(sub.add_parser("ablation"))
    sp.add_argument("--split", default="test")
    sp.add_argument("--out")
    sp.add_argument("--limit", type=int)
    sp.add_argument("--cases", help="čárkou oddělená ID případů (např. dev sada)")
    sp.add_argument("--workers", type=int, default=2)
    sp.add_argument("--baseline")
    sp.set_defaults(func=cmd_ablation)

    sp = sub.add_parser("index-train")
    sp.add_argument("--split", default="train")
    sp.add_argument("--fake-embedder", action="store_true")
    sp.set_defaults(func=cmd_index_train)

    sp = common(sub.add_parser("record-fixtures"))
    sp.add_argument("--case", required=True)
    sp.add_argument("--out")
    sp.set_defaults(func=cmd_record_fixtures)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
