"""CLI pro parser ``dataset/`` → kanonický JSONL a FHIR R4 Bundles."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .build import build_all, write_bundles, write_canonical
from .ingest import parse_dataset
from .load import load_directory
from .model import Issue
from .report import build_report, write_report
from .spec import DEFAULT_SPEC_DIR, SpecManager
from .timeanchor import get_timezone, parse_anchor
from .validate import validate_bundle, validate_directory


def _resolve_dataset(value: str) -> Path:
    path = Path(value)
    if path.exists():
        return path
    raise FileNotFoundError(f"Dataset {value!r} neexistuje.")


def _print_issue_summary(issues: list[Issue], limit: int = 10) -> None:
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity == "warning"]
    print(f"  issues: {len(errors)} error, {len(warnings)} warning", file=sys.stderr)
    for issue in errors[:limit]:
        location = issue.file or ""
        if issue.document:
            location += f"#doc{issue.document}"
        print(f"  ERROR {issue.code} {location}: {issue.message}", file=sys.stderr)


def _load_spec(args: argparse.Namespace) -> SpecManager:
    return SpecManager(
        spec_dir=Path(args.spec_dir) if args.spec_dir else DEFAULT_SPEC_DIR,
        update=not args.no_spec_update,
    )


def _filter_cases(patients, cases_file: str | None):
    """Keep only pseudonyms listed in ``cases_file`` (one per line)."""
    if not cases_file:
        return patients
    path = Path(cases_file)
    if not path.exists():
        raise FileNotFoundError(f"Soubor s případy neexistuje: {cases_file}")
    wanted = {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}
    selected = [patient for patient in patients if patient.pseudonym in wanted]
    missing = wanted - {patient.pseudonym for patient in selected}
    if missing:
        print(
            f"  cases-file: {len(missing)} případů není v datasetu: {', '.join(sorted(missing)[:10])}",
            file=sys.stderr,
        )
    return selected


def _load_patients(args: argparse.Namespace, spec: SpecManager, issues: list[Issue]):
    patients = parse_dataset(_resolve_dataset(args.dataset), args.limit, issues)
    patients = _filter_cases(patients, getattr(args, "cases_file", None))
    issues.extend(spec.register_patients(patients))
    return patients


def _resolved_config(args: argparse.Namespace, spec: SpecManager) -> tuple:
    anchor = parse_anchor(args.anchor or spec.anchor)
    tz = get_timezone(args.tz or spec.timezone)
    base_url = args.base_url or spec.base_url
    version = args.version or spec.version
    return anchor, tz, base_url, version


def cmd_parse(args: argparse.Namespace) -> int:
    spec = _load_spec(args)
    issues: list[Issue] = []
    patients = _load_patients(args, spec, issues)
    path = write_canonical(patients, Path(args.out))
    if not args.no_spec_update:
        spec.save()
    print(
        f"Načteno {len(patients)} pacientů, "
        f"{sum(len(p.operation.documents) for p in patients)} dokumentů"
    )
    print(f"Kanonický výstup: {path}")
    _print_issue_summary(issues)
    return 1 if any(issue.severity == "error" for issue in issues) else 0


def cmd_build(args: argparse.Namespace) -> int:
    spec = _load_spec(args)
    anchor, tz, base_url, version = _resolved_config(args, spec)

    issues: list[Issue] = []
    patients = _load_patients(args, spec, issues)
    print(
        f"Načteno {len(patients)} pacientů, "
        f"{sum(len(p.operation.documents) for p in patients)} dokumentů"
    )

    results, mapper_issues, stats = build_all(
        patients,
        spec=spec,
        anchor=anchor,
        tz=tz,
        base_url=base_url,
        version=version,
    )
    issues.extend(mapper_issues)

    validation_issues: list[Issue] = []
    for result in results:
        validation_issues.extend(
            validate_bundle(result.bundle, f"{result.pseudonym}.json")
        )

    out_dir = Path(args.out)
    bundle_summary = write_bundles(results, out_dir)
    report = build_report(
        patients,
        results,
        issues,
        validation_issues,
        stats,
        bundle_summary,
        spec,
        version,
        anchor.isoformat(),
        base_url,
    )
    report_json, report_md = write_report(report, out_dir)
    if not args.no_spec_update:
        spec.save()

    print(
        f"Vytvořeno {bundle_summary['bundle_count']} bundlů, "
        f"{bundle_summary['entry_count']} entry"
    )
    print(f"Resource: {stats['resource_counts']}")
    print(f"Report: {report_json} / {report_md}")
    _print_issue_summary(issues + validation_issues)
    all_issues = issues + validation_issues
    return 1 if any(issue.severity == "error" for issue in all_issues) else 0


def cmd_validate(args: argparse.Namespace) -> int:
    directory = Path(args.input)
    issues = validate_directory(directory)
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity == "warning"]
    print(f"Validace {directory}: {len(errors)} error, {len(warnings)} warning")
    for issue in errors[:30]:
        print(f"  ERROR {issue.code} {issue.file}: {issue.message}", file=sys.stderr)
    return 1 if errors else 0


def cmd_load(args: argparse.Namespace) -> int:
    base_url = args.base_url
    try:
        results = load_directory(
            Path(args.input),
            base_url=base_url,
            user=args.user,
            password=args.password,
            timeout=args.timeout,
            workers=args.workers,
            force=args.force,
            progress=print,
        )
    except KeyboardInterrupt:
        print(
            "\nPřerušeno. Při dalším spuštění se už nahrané případy přeskočí.",
            file=sys.stderr,
        )
        return 130
    uploaded = [result for result in results if not result.skipped and not result.error]
    skipped = [result for result in results if result.skipped]
    failed = [result for result in results if result.error]
    print(
        f"Nahráno {len(uploaded)} bundlů, přeskočeno {len(skipped)} "
        f"(už v IRIS), chyb {len(failed)} → {base_url}"
    )
    return 1 if failed else 0


def cmd_stats(args: argparse.Namespace) -> int:
    spec = _load_spec(args)
    issues: list[Issue] = []
    patients = _load_patients(args, spec, issues)
    docs = [doc for patient in patients for doc in patient.operation.documents]
    print(f"Soubory: {len(patients)}")
    print(f"Dokumenty: {len(docs)}")
    print(f"Itemy: {sum(len(doc.items) for doc in docs)}")
    from collections import Counter

    types = Counter(doc.typ for doc in docs)
    for key, value in types.most_common():
        print(f"  {key}: {value}")
    _print_issue_summary(issues)
    return 1 if any(issue.severity == "error" for issue in issues) else 0


def cmd_spec(args: argparse.Namespace) -> int:
    spec = _load_spec(args)
    issues: list[Issue] = []
    patients = _load_patients(args, spec, issues)
    if not args.no_spec_update:
        spec.save()
    summary = spec.spec_summary()
    print(f"Spec: {spec.spec_dir}")
    print(
        "Typy dokumentů: "
        f"{summary['document_types_mapped']}/{summary['document_types_total']} mapované"
    )
    print(
        "Item klíče: "
        f"{summary['item_keys_mapped']}/{summary['item_keys_total']} mapované/raw"
    )
    if summary["document_types_unmapped"]:
        print("Nemapované typy: " + ", ".join(summary["document_types_unmapped"]))
    if summary["item_keys_unmapped"]:
        print("Nemapované klíče: " + ", ".join(summary["item_keys_unmapped"]))
    _print_issue_summary(issues)
    return 1 if any(issue.severity == "error" for issue in issues) else 0


def build_arg_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--dataset",
        default=argparse.SUPPRESS,
        help="Adresář s XML (default: dataset)",
    )
    common.add_argument(
        "--out",
        default=argparse.SUPPRESS,
        help="Výstupní adresář (default: out)",
    )
    common.add_argument(
        "--limit",
        type=int,
        default=argparse.SUPPRESS,
        help="Omezit počet XML souborů (pro vývoj)",
    )
    common.add_argument(
        "--cases-file",
        default=argparse.SUPPRESS,
        help="Soubor s pseudonymy (jeden na řádek); zpracují se jen tyto případy",
    )
    common.add_argument(
        "--spec-dir",
        default=argparse.SUPPRESS,
        help="Adresář se spec JSON soubory (default: src/xml_parser/spec)",
    )
    common.add_argument(
        "--no-spec-update",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Nezapisovat nové neznámé typy/klíče do spec souborů",
    )
    common.add_argument(
        "--anchor",
        default=argparse.SUPPRESS,
        help="Datum pro D+0 (YYYY-MM-DD); default ze spec/dataset.json",
    )
    common.add_argument(
        "--tz",
        default=argparse.SUPPRESS,
        help="Časová zóna; default ze spec/dataset.json",
    )
    common.add_argument(
        "--base-url",
        default=argparse.SUPPRESS,
        help="Základní URL lokálních systémů; default ze spec/dataset.json",
    )
    common.add_argument(
        "--version",
        default=argparse.SUPPRESS,
        help="Verze výstupu; default ze spec/dataset.json",
    )

    parser = argparse.ArgumentParser(
        prog="xml-parser",
        description="Převod dataset/synthetic XML na FHIR R4 transaction Bundles.",
        parents=[common],
    )
    parser.set_defaults(
        dataset="dataset",
        out="out",
        limit=None,
        spec_dir=None,
        no_spec_update=False,
        anchor=None,
        tz=None,
        base_url=None,
        version=None,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    parse_parser = sub.add_parser(
        "parse", parents=[common], help="Načíst XML do kanonického JSONL"
    )
    parse_parser.set_defaults(func=cmd_parse)

    build_parser = sub.add_parser(
        "build", parents=[common], help="Vytvořit FHIR Bundles a report"
    )
    build_parser.set_defaults(func=cmd_build)

    validate_parser = sub.add_parser(
        "validate", parents=[common], help="Validovat vygenerované Bundly"
    )
    validate_parser.add_argument("--input", default="out/fhir", help="Adresář s Bundly")
    validate_parser.set_defaults(func=cmd_validate)

    load_parser = sub.add_parser(
        "load", help="Nahrát Bundly do FHIR serveru (IRIS)"
    )
    load_parser.add_argument("--input", default="out/fhir", help="Adresář s Bundly")
    load_parser.add_argument(
        "--base-url",
        default="http://localhost:52773/fhir/r4",
        help="FHIR base URL serveru",
    )
    load_parser.add_argument("--user", default="SuperUser", help="FHIR uživatel")
    load_parser.add_argument("--password", default="SYS", help="FHIR heslo")
    load_parser.add_argument("--timeout", type=int, default=600, help="Timeout v sekundách")
    load_parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Počet paralelních uploadů (default 8)",
    )
    load_parser.add_argument(
        "--force",
        action="store_true",
        help="Nahrát i případy, které už na serveru existují",
    )
    load_parser.set_defaults(func=cmd_load)

    stats_parser = sub.add_parser(
        "stats", parents=[common], help="Rychlé statistiky datasetu"
    )
    stats_parser.set_defaults(func=cmd_stats)

    spec_parser = sub.add_parser(
        "spec", parents=[common], help="Zkontrolovat/aktualizovat spec soubory"
    )
    spec_parser.set_defaults(func=cmd_spec)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
