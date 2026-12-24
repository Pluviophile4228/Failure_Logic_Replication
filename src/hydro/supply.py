"""Static-demand subset used by coverage.py."""
from itertools import combinations

GUARDS = ("validNewDemand","noUsableResidual","completeSupplyBoundary","faultsPersist","componentBindingsAccepted")


def static_run(ir, conditions):
    events = [e["id"] for e in ir["events"]]
    if len(events)>16 or not ir["paths"] or not 0<ir["threshold"]<=100:
        raise ValueError("Unsupported size or missing criterion")
    results, minimal = [], []
    for n in range(len(events)+1):
        for combo in combinations(events,n):
            remaining = sum(not set(combo).intersection(p["blockers"]) for p in ir["paths"])
            missing = [k for k in GUARDS if conditions.get(k) is not True]
            if remaining:
                verdict = dict(state="POSSIBLE_PATH",open=remaining)
            elif missing:
                verdict = dict(state="UNRESOLVED",missing=missing)
            else:
                verdict = dict(state="CONDITIONALLY_SUFFICIENT",loss=100,threshold=ir["threshold"])
            row = dict(faults=list(combo), **verdict)
            results.append(row)
            if verdict["state"]=="CONDITIONALLY_SUFFICIENT" and not any(set(old["faults"]) <= set(combo) for old in minimal):
                minimal.append(row)
    return dict(ir=ir,conditions=conditions,results=results,minimal=minimal)
