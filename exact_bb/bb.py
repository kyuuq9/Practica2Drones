import json
import time


def load_instance(path):
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    nodes = {n["id"]: (n["x"], n["y"], n["z"]) for n in d["nodes"]}
    edges = {(e["u"], e["v"]): (e["distance"], e["risk"], e["battery"]) for e in d["edges"]}
    return d, nodes, edges


# --- Geometría 2D  ---

def orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(a, b, p):
    return (
        min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
        and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
    )


def seg_intersect(p1, p2, q1, q2):
    o1 = orient(p1, p2, q1)
    o2 = orient(p1, p2, q2)
    o3 = orient(q1, q2, p1)
    o4 = orient(q1, q2, p2)

    if o1 * o2 < 0 and o3 * o4 < 0:
        return True

    if o1 == 0 and on_segment(p1, p2, q1):
        return True
    if o2 == 0 and on_segment(p1, p2, q2):
        return True
    if o3 == 0 and on_segment(q1, q2, p1):
        return True
    if o4 == 0 and on_segment(q1, q2, p2):
        return True

    return False


def segment_intersects_polygon(a, b, poly):
    for i in range(len(poly)):
        c = tuple(poly[i])
        d = tuple(poly[(i + 1) % len(poly)])
        if seg_intersect(a, b, c, d):
            return True
    return False


# --- Restricción no-fly ---

def edge_forbidden(d, nodes, u, v):
    ax, ay, az = nodes[u]
    bx, by, bz = nodes[v]
    zmin, zmax = min(az, bz), max(az, bz)

    a2 = (ax, ay)
    b2 = (bx, by)

    for z in d.get("no_fly_zones", []):
        if zmax < z["min_z"] or zmin > z["max_z"]:
            continue
        if segment_intersects_polygon(a2, b2, z["polygon_xy"]):
            return True

    return False


# --- Evaluación de ruta completa (incluye batería/recargas) ---

def eval_route(d, nodes, edges, route):
    cap = d["battery_capacity"]
    thr = d["battery_threshold"]
    recharge = set(d.get("recharge_nodes", []))

    bat = cap
    dist = 0.0
    risk = 0.0
    rec = 0

    for i in range(len(route) - 1):
        u, v = route[i], route[i + 1]

        if (u, v) not in edges:
            return False, dist, risk, rec

        if edge_forbidden(d, nodes, u, v):
            return False, dist, risk, rec

        dd, rr, bb = edges[(u, v)]
        dist += dd
        risk += rr
        bat -= bb

        if bat < thr:
            if v in recharge:
                rec += 1
                bat = cap
            else:
                return False, dist, risk, rec

    return True, dist, risk, rec


def solve(path, time_limit_s=2.0):
    t0 = time.perf_counter()
    d, nodes, edges = load_instance(path)

    hub = d["hub"]
    all_nodes = sorted(nodes.keys())
    targets = [x for x in all_nodes if x != hub]

        # Cota inferior muy simple por distancia
    min_out = {}
    for u in all_nodes:
        best = float("inf")
        for v in all_nodes:
            if u == v:
                continue
            if (u, v) in edges:
                best = min(best, edges[(u, v)][0])
        min_out[u] = best if best < float("inf") else 0.0


    best_found = None
    best_dist = float("inf")

    def dfs(cur, remaining, path_nodes, dist_acc, risk_acc):
        nonlocal best_found, best_dist

        if time.perf_counter() - t0 > time_limit_s:
            return

        # Poda por cota inferior de distancia----
        lb = dist_acc + sum(min_out[x] for x in remaining) + min_out[cur]
        if lb >= best_dist:
            return

        if not remaining:
            route = [hub] + path_nodes + [hub]
            ok, dd, rr, rec = eval_route(d, nodes, edges, route)
            if ok and dd < best_dist:
                best_dist = dd
                best_found = (dd, rr, rec)
            return

        # Expandir priorizando los más cercanos
        rem_list = sorted(list(remaining), key=lambda v: edges[(cur, v)][0])

        # Límite de ramificación
        for nxt in rem_list[:10]:
            if edge_forbidden(d, nodes, cur, nxt):
                continue
            dd, rr, _bb = edges[(cur, nxt)]
            dfs(
                nxt,
                remaining - {nxt},
                path_nodes + [nxt],
                dist_acc + dd,
                risk_acc + rr,
            )

    dfs(hub, set(targets), [], 0.0, 0.0)

    t1 = time.perf_counter()

    if best_found is None:
        return {
            "algo": "bb",
            "time_ms": int((t1 - t0) * 1000),
            "solutions": 0,
            "best_distance": "",
            "best_risk": "",
            "best_recharges": "",
            "feasible_best": False,
        }

    bd, br, brec = best_found
    return {
        "algo": "bb",
        "time_ms": int((t1 - t0) * 1000),
        "solutions": 1,
        "best_distance": round(bd, 3),
        "best_risk": round(br, 3),
        "best_recharges": int(brec),
        "feasible_best": True,
    }
