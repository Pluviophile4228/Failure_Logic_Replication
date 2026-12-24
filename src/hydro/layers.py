"""O input -> allocations -> directed candidates -> scoped occurrences.

Pure Python, no archive or project imports. Only the charged reference context
licenses the design routes. Its separate mode snapshots do not constrain the
joint system response. As in the original study, a wheel is a logical index.
"""
from collections import defaultdict


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(items, field):
    require(items and len(items) == len(set(items)), f"Missing or duplicate {field}")


def basis(rows):
    return sorted({item for row in rows for item in row["basis"]})


def routes(incoming, nodes, receiver, trail=()):
    """Keep parallel edges. Stop at the first upstream source of each branch."""
    require(receiver not in trail, f"Need cycle semantics at {receiver}")
    if nodes[receiver]["type"] == "pressure-source":
        yield receiver, []
        return
    for edge in incoming[receiver]:
        for source, edges in routes(incoming, nodes, edge["src"], trail + (receiver,)):
            yield source, edges + [edge]


def context(data, mode):
    cond = data["conditions"]
    state = dict(cond["snapshots"][mode])
    charged = cond["scenarios"]["charged"]
    # E131 conditional inventory interpretation, restricted to the charged view.
    require(charged["current_full"] is True and charged["demand_within_design"] is True
            and ("deliverable_observation" not in charged or charged["deliverable_observation"] is True), "Storage context unresolved")
    state["deliverable_at_demand"] = True

    def holds(rule):
        return all(k in state and state[k] == v for k, v in rule.items())

    entry = cond["entry"][mode]
    require(any(holds(r) for r in entry["any_of"]), f"Mode entry unproved: {mode}")
    for avoid in cond["excluded"]:
        # Retain exclusions as constraints. Never assign missing fields from a default.
        require(not holds(avoid["when"]), f"Forbidden mode assignment: {mode}")
    return state


def authorize(data, mode, state, edges):
    overlay = data["O"]
    details, proofs = [], []
    for e in edges:
        link = overlay["links"][e["id"]]
        endpoints = [e[k] for k in ("src", "outlet", "dst", "inlet")]
        require(link["endpoints"] == endpoints, f"Endpoints differ: {e['id']}")
        rule = data["relations"][link["template"]]
        require(rule.get("qualification") != "candidate" and mode in rule["modes"]
                and rule["kind"] in ("transfer", "discharge"),
                f"Transfer permission missing: {mode} {e['id']}")
        require(all(k in state and state[k] == v for k, v in rule["requires"].items()),
                f"Unresolved local conditions: {mode} {e['id']}")
        details.append(dict(edge=e["id"], endpoints=endpoints, template=link["template"],
                            requires=rule["requires"], basis=basis([e, link, rule])))
        proofs.extend([e, link, rule])
    inside = []
    for a, b in zip(edges, edges[1:]):
        links = [row for row in overlay["internal"]
                 if row["node"] == a["dst"] == b["src"]
                 and row["inlet"] == a["inlet"] and row["outlet"] == b["outlet"]]
        require(len(links) == 1, f"Missing or ambiguous port transfer at {a['dst']}")
        inside.extend(links)
        proofs.extend(links)
    return dict(links=details, internal=inside), proofs


def identify(objects, rules, p, nodes, events):
    """Determine identity first, then require both type and scope."""
    suffix = {"common": "", "per-side": "_" + p["side"], "per-wheel": "_" + p["wheel"]}
    for i, name in enumerate(p["nodes"]):
        node = nodes[name]
        scope = node["scope"]
        obj = node["asset"] + suffix[scope]
        ident = (node["asset"], scope, suffix[scope])
        require(objects.setdefault(obj, ident) == ident, f"Ambiguous identity: {obj}")
        p["assets"].append(obj)
        matched = []
        for rule in rules:
            if node["type"] not in rule["types"] or scope not in rule["scopes"]:
                continue
            require(rule["effect"] == "unavailable", "Unlicensed blocking effect")
            key = obj + "." + rule["event"]
            # Do not merge two interfaces merely because their assembly is the same.
            role = (name, p["proof"]["links"][i-1]["endpoints"][3] if i else None,
                    p["proof"]["links"][i]["endpoints"][1] if i < len(p["edges"]) else None)
            if key not in events:
                events[key] = dict(id=key, rule=rule["id"], asset=obj, node=name,
                                   type=node["type"], scope=scope, ports=list(role), basis=node["basis"],
                                   knowledge=rule, gates=["faultsPersist", "componentBindingsAccepted"],
                                   window="occurs and on <= demand_start < response_end <= off",
                                   paths=[])
            ev = events[key]
            require(ev["rule"] == rule["id"] and ev["ports"] == list(role),
                    f"Unresolved effect identity: {key}")
            require(p["id"] not in ev["paths"], f"Repeated occurrence: {key}")
            ev["paths"].append(p["id"])
            p["events"].append(key)
            matched.append(rule["id"])
        p["matches"].append(dict(node=name, asset=obj, type=node["type"], scope=scope,
                                 basis=node["basis"], rules=matched))


def prepare(data):
    goal = data["sfha"][data["goal_id"]]
    alloc, arch, prem = data["allocations"], data["architecture"], data["assumptions"]
    function = alloc["functions"][goal["function"]]
    service = function["delivery"]
    inv = data["coverage_evidence"]["services"][service]
    modes, banks = inv["modes"], inv["terminal_banks"]
    groups = arch["population"]["groups"]
    wheels = [w for group in groups.values() for w in group]
    unique(modes, "mode"); unique(banks, "bank"); unique(wheels, "wheel")
    require(len(wheels) == inv["braked_wheels"] and all(groups.values()), "Population mismatch")
    require(goal["quantity"] == "wheel_brake_capacity" and goal["unit"] == "percent_loss"
            and type(goal["threshold"]) is int and 0 <= goal["threshold"] <= 100
            and goal["phase"] == prem["phase"] == "landing" and prem["pressure_demand"] == "manual"
            and prem["credit"] == "all_design_modes", "Goal outside model")
    for field in ("faultsPersist", "componentBindingsAccepted", "validNewDemand", "noUsableResidual"):
        require(prem[field] is True, f"Missing analysis premise: {field}")
    rules = data["knowledge"]["rules"]
    unique([r["id"] for r in rules], "knowledge ID")
    require({r["id"] for r in rules} == {"K1", "K2"}, "Unsupported rule view")
    nodes, edges = arch["nodes"], arch["connections"]
    unique([e["id"] for e in edges], "connection ID")
    incoming = defaultdict(list)
    for e in edges:
        require(e["src"] in nodes and e["dst"] in nodes and e["outlet"] and e["inlet"],
                f"Invalid connection {e['id']}")
        if e["medium"] == "pressure":
            incoming[e["dst"]].append(e)
    for links in incoming.values():
        links.sort(key=lambda e: e["id"])

    # Allocation joins retain all rows and expose unresolved mode and bank coverage.
    deliveries = [r for r in alloc["deliveries"] if r["service"] == service]
    plans = []
    for delivery in deliveries:
        require(delivery["medium"] == "pressure", "Unsupported medium")
        for av in alloc["availability"]:
            if av["system"] != delivery["system"]:
                continue
            m = av["mode"]
            require(m in modes and prem["pressure_demand"] in av["demand"], f"Unlicensed mode {m}")
            providers = [r for r in alloc["providers"] if r["mode"] == m
                         and r["subfunction"] == delivery["subfunction"]]
            ports = [(equip, terminal) for equip in alloc["operating_equipment"]
                     if equip["mode"] == m for terminal in alloc["station_interfaces"]
                     if terminal["station"] == equip["station"] and terminal["medium"] == delivery["medium"]]
            require(providers and ports, f"Provider or interface missing: {m}")
            for provider in providers:
                for equip, port in ports:
                    targets = sorted(k for k, v in nodes.items() if v.get("role") == delivery["receiver_role"]
                                     and v.get("medium") == port["medium"] and v.get("bank") == port["bank"])
                    require(targets and port["bank"] in banks, f"Receiver coverage: {port['bank']}")
                    for receiver in targets:
                        plans.append((m, provider["resource"], receiver, port["bank"],
                                      [function, delivery, av, provider, equip, port]))
    require({r[0] for r in plans} == set(modes) and {r[3] for r in plans} == set(banks),
            "Incomplete mode or bank scope")
    unique([r[:4] for r in plans], "mode/source/receiver/bank binding")

    return locals()


def construct(data,prepared):
    goal,alloc,arch,prem,function,service,inv,modes,banks,groups,wheels,rules,nodes,edges,incoming,plans=(
        prepared[k] for k in "goal alloc arch prem function service inv modes banks groups wheels rules nodes edges incoming plans".split())
    records = [goal, arch["population"], inv, *nodes.values(), *edges, *data["conditions"]["excluded"]]
    assigned = {(source, receiver) for _, source, receiver, _, _ in plans}
    paths, events, objects, bindings = [], {}, {}, []
    plans.sort(key=lambda row: (modes.index(row[0]), row[1], row[2]))
    for mode, source, receiver, bank, premises in plans:
        state = context(data, mode)
        candidates = list(routes(incoming, nodes, receiver))
        require(all((origin, receiver) in assigned for origin, _ in candidates),
                f"Unallocated reachable source for {receiver}")
        local = [links for origin, links in candidates if origin == source]
        require(local and nodes[receiver]["scope"] == "per-wheel",
                f"Missing wheel route: {mode} {source} {receiver}")
        bid = f"B{len(bindings)+1:03d}"
        entry = data["conditions"]["entry"][mode]
        bindings.append(dict(id=bid, mode=mode, source=source, receiver=receiver, bank=bank,
                             allocation=premises, entry=entry, snapshot=state, routes=len(local)))
        records.extend(premises + [entry])
        for links in local:
            chain = [source] + [e["dst"] for e in links]
            proof, refs = authorize(data, mode, state, links)
            records.extend(refs)
            refs += premises + [entry, arch["population"], inv, goal] + [nodes[n] for n in chain]
            for side, group in groups.items():
                for wheel in group:
                    path = dict(id=f"R{len(paths)+1:03d}", binding_id=bid, mode=mode, side=side,
                                wheel=wheel, bank=bank, receiver=receiver, source=source,
                                nodes=chain, edges=[e["id"] for e in links], assets=[], events=[],
                                matches=[], proof=proof, basis=basis(refs))
                    identify(objects, rules, path, nodes, events)
                    paths.append(path)
    locations = data["sources"]["locations"]
    for row in records:
        require(row["basis"] and set(row["basis"]) <= locations.keys(), "Missing source location")
    for field in ("mode_basis", "bank_basis", "population_basis"):
        require(inv[field] in locations, f"Missing independent {field}")

    mult = {}
    for keys in (("mode", "receiver"), ("mode", "wheel"), ("source", "wheel"),
                 ("mode", "source", "receiver", "wheel"), ("bank", "wheel")):
        group = defaultdict(list)
        for path in paths:
            group[tuple(path[k] for k in keys)].append(path["id"])
        mult["/".join(keys)] = [dict(key=list(k), paths=v, count=len(v)) for k, v in sorted(group.items())]
    require({(r["wheel"], r["bank"]) for r in paths} == {(w, b) for b in banks for w in wheels},
            "Missing wheel-bank scope")
    # Only now use notation to serialize event bits. The generated catalogue must match.
    # Output order only. Source roles first, then common and side valves by first occurrence.
    notation = sorted(events,key=lambda k: (events[k]["type"]!="pressure-source",events[k]["scope"]!="common"))
    return dict(goal_id=data["goal_id"], goal=goal, threshold=goal["threshold"], service=service,
                order=list(notation), events=events, paths=paths, bindings=bindings, wheels=wheels,
                banks=banks, modes=modes, multiplicity=mult, coverage=inv,
                charged_design_context=data["conditions"]["scenarios"]["charged"],
                excluded_design_states=data["conditions"]["excluded"],
                sources=locations, limits=data["limits"][goal["function"]],
                interpretation=data["interpretation"], assumptions=prem)


def build(data):
    try:
        return construct(data,prepare(data))
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError(f"Invalid O design input: {exc}") from exc
