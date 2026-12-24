"""Relational binding and scope checks. No S18 mode, target, endpoint or cut is named here."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import json

from supply import static_run

COMPLETE = "COMPLETE_WITHIN_SCOPE"
INCOMPLETE = "INCOMPLETE"
UNKNOWN = "UNVERIFIED"


def load_data(folder):
    return {f.stem: json.loads(f.read_bytes()) for f in sorted(Path(folder).glob("*.json"))}


def incoming_paths(edges, nodes, receiver, medium, origin, trail=()):
    if receiver in trail:
        raise ValueError(f"Cycle requires dynamic semantics: {trail + (receiver,)}")
    if receiver == origin:
        return [([], [receiver])]
    result = []
    for edge in edges:
        if edge["medium"] == medium and edge["dst"] == receiver:
            for links, chain in incoming_paths(edges, nodes, edge["src"], medium, origin, trail + (receiver,)):
                result.append((links + [edge], chain + [receiver]))
    return result


def upstream_interfaces(edges, chain, demand):
    """Structural context only. Reachability licenses no signal-to-failure propagation."""
    seen = set(chain)
    queue = list(chain)
    selected = {}
    while queue:
        item = queue.pop()
        for edge in edges:
            if demand not in edge.get("demand_context", [demand]):
                continue
            if edge["dst"] != item or edge["medium"] not in {"electric", "signal", "control", "feedback"}:
                continue
            selected[edge["id"]] = edge
            if edge["src"] not in seen:
                seen.add(edge["src"])
                queue.append(edge["src"])
    return [selected[k] for k in sorted(selected)]


def disconnected_region(edges, source, receiver, medium):
    def reachable(seed, start, end):
        seen, todo = {seed}, [seed]
        while todo:
            n = todo.pop()
            for edge in edges:
                if edge["medium"] == medium and edge[start] == n and edge[end] not in seen:
                    seen.add(edge[end])
                    todo.append(edge[end])
        return sorted(seen)
    return {"from_source": reachable(source, "src", "dst"),
            "to_receiver": reachable(receiver, "dst", "src")}


def identity(n, side, wheel):
    suffix = {"common": "", "per-side": "_" + side, "per-wheel": "_" + wheel}
    return n["asset"] + suffix[n["scope"]]


def pair_dependencies(paths):
    groups = defaultdict(lambda: {"assets": set(), "resources": set(), "events": set()})
    for p in paths:
        group = groups[p["mode"]]
        for field in group:
            group[field].update(p[field])
    return [{"modes": [a, b], **{k: sorted(groups[a][k] & groups[b][k]) for k in groups[a]}}
            for a, b in combinations(sorted(groups), 2)]


def analyze(data, goal_id):
    goal = data["sfha"][goal_id]
    facts = data["allocations"]
    arch = data["architecture"]
    nodes, edges = arch["nodes"], arch["connections"]
    assumptions = data["assumptions"]
    evidence = data["sources"]["locations"]
    if len({e["id"] for e in edges}) != len(edges):
        raise ValueError("Duplicate connection identity")
    for e in edges:
        if e["src"] not in nodes or e["dst"] not in nodes or not e["basis"] or set(e["basis"]) - evidence.keys():
            raise ValueError(f"Unbound connection: {e}")
    records = [goal, *nodes.values(), *edges, *facts["functions"].values()]
    for table in ("deliveries","availability","providers","operating_equipment","station_interfaces"):
        records.extend(facts[table])
    records.extend(data["coverage_evidence"]["services"].values())
    records.append(arch["population"])
    for row in records:
        if not row.get("basis") or set(row["basis"]) - evidence.keys():
            raise ValueError(f"Missing source for design record: {row}")
    missing, open_items = [], []
    function = facts["functions"].get(goal["function"])
    service = function["delivery"] if function else None
    if not function:
        missing.append({"function": goal["function"], "need": "SFHA function allocation"})
    contract = data["coverage_evidence"]["services"].get(service, {})
    expected = set(contract.get("modes") or ())
    if not expected or not contract.get("mode_basis"):
        open_items.append({"need": "Independent design mode inventory"})
    banks = set(contract.get("terminal_banks") or ())
    if not banks or not contract.get("bank_basis"):
        open_items.append({"need": "Independent inventory of required receiving interfaces"})
    for field in ("mode_basis", "bank_basis", "population_basis"):
        if contract.get(field) and contract[field] not in evidence:
            raise ValueError(f"Unknown scope evidence: {field}")
    if banks and any(i["medium"]=="pressure" and i["service"]==service for i in facts["deliveries"]):
        if not contract.get("braked_wheels") or not contract.get("population_basis"):
            open_items.append({"need": "Independent population coverage requirement"})
    groups = arch["population"]["groups"]
    wheels = [w for group in groups.values() for w in group]
    if contract.get("braked_wheels") and (len(wheels) != contract["braked_wheels"] or len(set(wheels)) != len(wheels)):
        missing.append({"need": "Wheel population differs from design inventory"})
    allocated = []
    for delivery in facts["deliveries"]:
        if delivery["service"] != service:
            continue
        for availability in facts["availability"]:
            if availability["system"] != delivery["system"]:
                continue
            mode = availability["mode"]
            providers = [p for p in facts["providers"] if p["mode"] == mode
                         and p["subfunction"] == delivery["subfunction"]]
            stations = {x["station"]: x for x in facts["operating_equipment"] if x["mode"] == mode}
            interfaces = [i for i in facts["station_interfaces"] if i["station"] in stations
                          and i["medium"] == delivery["medium"]]
            if not providers or not interfaces:
                missing.append({"mode": mode, "need": "Missing provider allocation or operating interface binding",
                                "subfunction": delivery["subfunction"], "basis": availability["basis"]})
            for provider in providers:
                for interface in interfaces:
                    premises = [delivery, availability, provider, stations[interface["station"]], interface]
                    allocated.append({**delivery, **availability, **provider, **interface,
                                      "basis": sorted({b for row in premises for b in row["basis"]}),
                                      "join_premises": premises})
    registered = {m["mode"] for m in allocated}
    for mode in sorted(expected - registered):
        missing.append({"mode": mode, "need": "Required mode has no functional implementation", "basis": contract.get("mode_basis")})
    if registered - expected:
        open_items.append({"modes": sorted(registered - expected), "need": "Mode absent from independent scope evidence"})
    paths, bindings, qualified = [], [], set()
    events = {}
    graph_reach = set()
    # Demand and quantitative credit are views; they never erase the design inventory.
    for m in allocated:
        if m["medium"] == "pressure" and assumptions["pressure_demand"] not in m["demand"]:
            open_items.append({"mode": m["mode"], "need": "Demand outside supported hydraulic scope"})
            continue
        terminals = sorted(n for n, row in nodes.items() if row.get("role") == m["receiver_role"]
                           and row.get("medium") == m["medium"] and row.get("bank") == m["bank"])
        binding = {"mode": m["mode"], "service": service, "source": m["resource"], "trigger": m["trigger"],
                   "allocation_join": m["join_premises"], "subfunction": m["subfunction"], "design_demand": m["demand"], "receiver_role": m["receiver_role"], "bank": m["bank"],
                   "candidate_receivers": terminals, "basis": m["basis"], "connected_receivers": []}
        bindings.append(binding)
        if not terminals or m["resource"] not in nodes:
            missing.append({"mode": m["mode"], "need": "Missing receiver port or allocated source",
                            "source": m["resource"], "bank": m["bank"], "basis": m["basis"]})
        for terminal in terminals:
            routes = incoming_paths(edges, nodes, terminal, m["medium"], m["resource"])
            if not routes:
                missing.append({"mode": m["mode"], "source": m["resource"], "receiver": terminal,
                                "need": "No directed connection to required receiver", "basis": m["basis"],
                                "connected_regions": disconnected_region(edges, m["resource"], terminal, m["medium"])})
                continue
            binding["connected_receivers"].append(terminal)
            qualified.add(m["bank"])
            graph_reach.add((m["resource"], terminal))
            population = groups if nodes[terminal]["scope"] == "per-wheel" else {"system": ["system"]}
            for links, chain in routes:
                demand = assumptions["pressure_demand"] if m["medium"] == "pressure" else m["demand"][0]
                context = upstream_interfaces(edges, chain, demand)
                for side, positions in population.items():
                    for wheel in positions:
                        assets, event_ids = [], []
                        for obj in chain:
                            n = nodes[obj]
                            resolved = identity(n, side, wheel)
                            assets.append(resolved)
                            for rule in data["knowledge"]["rules"]:
                                if m["medium"] != "pressure" or n["type"] not in rule.get("types", ()) or n["scope"] not in rule["scopes"]:
                                    continue
                                if rule["effect"] != "unavailable":
                                    raise ValueError("Unsupported physical failure effect")
                                event = resolved + "." + rule["event"]
                                events[event] = {"id": event, "rule": rule["id"], "asset": resolved,
                                                 "basis": rule["source"]}
                                event_ids.append(event)
                        resources = set()
                        for edge in context:
                            other = nodes[edge["src"]]
                            resource_population = groups if side == "system" and other["scope"] != "common" else {side: [wheel]}
                            for group, members in resource_population.items():
                                resources.update(identity(other, group, member) for member in members)
                        resources = sorted(resources)
                        paths.append(dict(mode=m["mode"], side=side, wheel=wheel, receiver=terminal,
                                          nodes=chain, assets=assets, events=event_ids, resources=resources,
                                          connections=[e["id"] for e in links], interfaces=[e["id"] for e in context],
                                          basis=sorted({b for e in links + context for b in e["basis"]} | set(m["basis"]))))
    if banks - qualified:
        missing.append({"need": "Required receiver family has no demonstrated realization",
                        "banks": sorted(banks - qualified), "basis": contract.get("bank_basis")})
    # Any other source that can reach a target bank needs a design interpretation.
    for terminal in {p["receiver"] for p in paths if nodes[p["receiver"]].get("medium") == "pressure"}:
        for src, n in nodes.items():
            if n["type"] == "pressure-source" and (src, terminal) not in graph_reach:
                if incoming_paths(edges, nodes, terminal, "pressure", src):
                    open_items.append({"need": "Reachable source has no admitted mode-to-bank assignment",
                                       "source": src, "receiver": terminal})
    population_checks = []
    for binding in bindings:
        actual = sorted({p["wheel"] for p in paths if p["mode"] == binding["mode"]
                         and p["receiver"] in binding["connected_receivers"]})
        if contract.get("braked_wheels"):
            population_checks.append({"mode": binding["mode"], "represented": actual,
                                      "expected": contract["braked_wheels"], "basis": contract["population_basis"]})
            if len(actual) != contract["braked_wheels"]:
                missing.append({"mode": binding["mode"], "need": "Wheel interface coverage",
                                "found": len(actual), "required": contract["braked_wheels"]})
    status = INCOMPLETE if missing else UNKNOWN if open_items else COMPLETE
    # Only the supply lemma supports a capability-loss conclusion.
    applicable = (goal["quantity"] == "wheel_brake_capacity" and goal.get("unit") == "percent_loss"
                  and assumptions["phase"] == goal["phase"] and assumptions["validNewDemand"]
                  and assumptions["pressure_demand"] == "manual")
    static = None
    if status == COMPLETE and applicable and paths and assumptions["credit"] == "all_design_modes":
        ir = {"events": [events[i] for i in sorted(events)],
              "paths": [{"blockers": p["events"]} for p in paths], "threshold": goal["threshold"]}
        gates = {k: assumptions[k] for k in ("validNewDemand","noUsableResidual","faultsPersist","componentBindingsAccepted")}
        static = static_run(ir, dict(gates, completeSupplyBoundary=True))
    used = {n for p in paths for n in p["nodes"]}
    context_ids = {k for p in paths for k in p["interfaces"]}
    context_nodes = {n for e in edges if e["id"] in context_ids for n in (e["src"],e["dst"])}
    uncertain_nodes = set()
    for issue in missing + open_items:
        source, receiver = issue.get("source"), issue.get("receiver")
        uncertain_nodes.update(n for n in (source, receiver) if n in nodes)
        if source in nodes and receiver in nodes:
            for _, chain in incoming_paths(edges, nodes, receiver, "pressure", source):
                uncertain_nodes.update(chain)
    shared_index = defaultdict(list)
    for index, path in enumerate(paths,1):
        path["path_id"] = f"path-{index}"
        for asset in set(path["assets"]):
            shared_index[asset].append(path["path_id"])
    credited = sorted(registered if assumptions["credit"] == "all_design_modes" else
                      registered & set(assumptions["credited_modes"]))
    event_impact = {}
    for event in sorted(events):
        event_impact[event] = {}
        for p in paths:
            key = p["receiver"]
            group = event_impact[event].setdefault(key, {"blocked_paths": [], "not_excluded_paths": []})
            field = "blocked_paths" if event in p["events"] else "not_excluded_paths"
            group[field].append(p["path_id"])
    return {"single_event_local_impact": event_impact, "goal": goal_id, "function": goal["function"], "service": service, "goal_facts": goal,
            "function_basis": function["basis"] if function else [], "coverage_reference": contract,
            "coverage": status, "coverage_checks": {"required_modes": sorted(expected),
                "allocated_modes":sorted(registered), "required_banks":sorted(banks),
                "reachable_banks":sorted(qualified), "wheel_projection":population_checks},
            "system_failure_cause_coverage": UNKNOWN, "missing": missing,
            "unverified": open_items, "assumptions": assumptions, "bindings": bindings,
            "credited_modes": credited, "receivers": sorted({p["receiver"] for p in paths}),
            "paths": paths, "direct_nodes": sorted(used), "context_only": sorted(context_nodes-used),
            "unresolved_candidates": sorted(uncertain_nodes-used-context_nodes),
            "outside": sorted(nodes.keys()-used-context_nodes-uncertain_nodes),
            "shared_path_assets": {k:v for k,v in sorted(shared_index.items()) if len(v)>1}, "shared": pair_dependencies(paths),
            "shared_semantics": "assets: shared physical objects. resources: upstream candidates only. events: common modelled blockers.",
            "events": events, "combinations": static["minimal"] if static else None,
            "evaluated_subsets": static["results"] if static else None,
            "rule_trace": ["Function to service allocation", "Service and demand to mode and receiver",
                           "Directed medium-specific paths and shared asset identities", "Check independent scope and wheel coverage",
                           "Apply conditional supply test only within scope"], "interpretation": contract.get("scope", "Missing scope evidence")}
