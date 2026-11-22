"""Preserve descriptive 1024-to-16384 and updated 4096-based forecasts."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import mean, median

from audit_qualification import file_hash
from first_use_policy import DISCARD
from qualification_budget_evidence import load


ANCHORS = (1024, 4096)
TARGET = 16384
WORKFLOW = ("model", "device", "kernel", "arm")
ROOT = Path(__file__).resolve().parents[2]


def key(row):
    return tuple(row[name] for name in WORKFLOW)


def positive_affine(points, x):
    """Fit two measured medians with a nonnegative intercept and slope."""
    (a, va), (b, vb) = points
    if a == b:
        return mean((va, vb))
    slope = (vb-va)/(b-a)
    intercept = va-slope*a
    if intercept >= 0 and slope >= 0:
        return intercept+slope*x
    fixed = mean((va,vb))
    through_zero = (a*va+b*vb)/(a*a+b*b)
    candidates = ((fixed,0.), (0.,through_zero))
    fit = min(candidates,key=lambda p:sum((p[0]+p[1]*n-y)**2 for n,y in points))
    return fit[0]+fit[1]*x


def predict(rows, revised, anchor, target=TARGET):
    budget = {n:[row for row in rows if row["retained"]==n] for n in (ANCHORS if revised else (anchor,))}
    if any(not group for group in budget.values()):
        raise ValueError("Each projected workflow needs both corresponding anchors for an update")

    def med(records, name):
        return median(row[name] for row in records)

    def scale(name, *, discarded):
        extra = DISCARD if discarded else 0
        return (target+extra)*median(med(group,name)/(n+extra) for n,group in budget.items())

    rounds = scale("executed_rounds",discarded=True)

    def unknown(name, *, by_round=False):
        if not revised:
            fixed = med(budget[anchor],name)
            factor = (rounds/med(budget[anchor],"executed_rounds") if by_round else target/anchor)
            variable = fixed*factor
            return dict(point=fixed, lower=min(fixed,variable), upper=max(fixed,variable))
        points = [(med(group,"executed_rounds") if by_round else n,med(group,name)) for n,group in budget.items()]
        point = positive_affine(points,rounds if by_round else target)
        return dict(point=point, lower=None, upper=None)

    clock = dict(startup_target=median(med(group,"setup_seconds") for group in budget.values()),
                 incremental_probe=median(med(group,"probe_seconds") for group in budget.values()),
                 sampling_and_fallback=scale("sampling_seconds",discarded=True),
                 diagnostic_delivery=unknown("diagnostic_delivery_seconds"), other=unknown("other_seconds"))
    asset = dict(path_arrays=scale("path_bytes",discarded=True),
                 retained_diagnostics=scale("retained_diagnostic_bytes",discarded=False),
                 solver_record=unknown("solver_record_bytes",by_round=True),other=unknown("other_bytes"))
    shared = dict(actual_tape=math.ceil(scale("shared_tape_bytes",discarded=True)),
                  other=math.ceil(median(med(group,"shared_other_bytes") for group in budget.values())))

    def total(parts, name):
        values = [part[name] if isinstance(part,dict) else part for part in parts.values()]
        return None if any(value is None for value in values) else sum(values)

    logical_bytes = {k:total(asset,k) for k in ("point","lower","upper")}
    logical_bytes = {k:math.ceil(n) if n is not None else None for k,n in logical_bytes.items()}
    return dict(wall_seconds={k:total(clock,k) for k in ("point","lower","upper")},
                attempt_bytes=logical_bytes, clock_components=clock, archive_components=asset,
                projected_executed_rounds=rounds, shared_input_bytes=shared,
                independent_input_counts={str(n):len(group) for n,group in budget.items()})


def forecasts(observations, previous=None, *, target=TARGET):
    revised = previous is not None
    if target not in (4096,TARGET) or (revised and target!=TARGET):
        raise ValueError("Only the planned intermediate and longest forecast stages are supported")
    anchor = 256 if target==4096 else 1024
    required = ANCHORS if revised else (anchor,)
    if not observations or any(row["retained"] not in required for row in observations):
        raise ValueError("Only the prespecified measured anchor budgets may enter this revision")
    inputs = list(observations)
    assignments = set()
    by_workflow = defaultdict(list)
    for row in inputs:
        identity = (key(row),row["tape_sha256"])
        if identity in assignments:
            raise ValueError("The same saved random input cannot count twice within a workflow")
        assignments.add(identity)
        by_workflow[key(row)].append(row)
    inputs.sort(key=lambda row:(key(row),row["retained"],row["task_id"]))
    if revised and (previous["revision"]!="1024_anchor" or previous["target_retained"]!=TARGET
                    or previous["observations"]!=[row for row in inputs if row["retained"]==1024]):
        raise ValueError("The update must preserve the original measured anchor")
    rows = [dict(dict(zip(WORKFLOW, identity, strict=True)),**predict(observed,revised,anchor,target))
            for identity,observed in sorted(by_workflow.items())]
    return dict(identity="prospective-first-use-v1",scope="descriptive workload forecasts only",
                revision="with_measured_4096" if revised else f"{anchor}_anchor",
                target_retained=target, discard=DISCARD, observations=inputs, estimates=rows,
                convention=("nonnegative affine delivery and solver record projection" if revised
                            else "point keeps unidentified costs fixed; sensitivity assigns them wholly to growth"),
                logical_bytes_exclude_shared_inputs=True, statistical_intervals=False,
                volume_capacity_verified=False, new_sampling_calls=0)


def evaluate(observed, original, updated):
    if (original["revision"],updated["revision"]) != ("1024_anchor","with_measured_4096"):
        raise ValueError("Comparison requires both crossing-budget forecast revisions")
    first = {key(row):row for row in original["estimates"]}
    second = {key(row):row for row in updated["estimates"]}
    comparisons = []
    for row in observed:
        if row["retained"]!=TARGET or key(row) not in first or key(row) not in second:
            raise ValueError("Observed target workflow is not matched to both frozen projections")

        def compare(metric, actual, limit):
            a,b = first[key(row)][metric]["point"],second[key(row)][metric]["point"]
            ratios = (actual/a,actual/b)
            absolute_log_error = [abs(math.log(ratio)) for ratio in ratios]
            return dict(actual_over_prediction=list(ratios), absolute_log_error=absolute_log_error,
                        update_error_change=absolute_log_error[1]-absolute_log_error[0],
                        outside_symmetric_factor=[ratio>limit or ratio<1/limit for ratio in ratios],
                        factor=limit)

        comparisons.append(dict(task_id=row["task_id"],time=compare("wall_seconds",row["wall_seconds"],1.25),
                                bytes=compare("attempt_bytes",row["logical_attempt_bytes"],1.10)))
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--batch", type=Path, required=True, nargs=2, action="append", metavar=("RESULT","REPLAY"))
    common.add_argument("--model", required=True)
    common.add_argument("--output", required=True, type=Path)
    commands = parser.add_subparsers(dest="command",required=True)
    project = commands.add_parser("project",parents=[common])
    project.add_argument("--target", type=int, choices=(4096,TARGET), default=TARGET)
    project.add_argument("--updated-from", type=Path)
    compare = commands.add_parser("compare",parents=[common])
    compare.add_argument("--original", type=Path, required=True)
    compare.add_argument("--updated", type=Path, required=True)
    args = parser.parse_args()
    observations = [row for root,replay in args.batch for row in load(root,replay) if row["model"]==args.model]
    if args.command=="project":
        previous = json.loads(args.updated_from.read_bytes()) if args.updated_from else None
        report = forecasts(observations,previous,target=args.target)
        report["prior_forecast_sha256"] = file_hash(args.updated_from) if args.updated_from else None
    else:
        original, updated = (json.loads(path.read_bytes()) for path in (args.original,args.updated))
        original_sha = file_hash(args.original)
        if updated["prior_forecast_sha256"]!=original_sha or not observations:
            raise ValueError("The updated forecast does not bind the original or no outcomes were read")
        report = dict(identity="prospective-first-use-v1",scope="measured workload forecast replay",
                      original_forecast_sha256=original_sha,updated_forecast_sha256=file_hash(args.updated),
                      observed=observations,comparisons=evaluate(observations,original,updated),
                      bytes_are_uncompressed_attempt_assets=True,new_sampling_calls=0)
    report.update(decisions_sha256=file_hash(ROOT/"docs/prospective-first-use-v1/DECISIONS.md"),
                  source_hashes={name:file_hash(ROOT/"scripts/prospective_plan"/name) for name in (
                      "qualification_budget_forecast.py","qualification_budget_evidence.py")})
    with args.output.open("x",encoding="utf-8",newline="\n") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
