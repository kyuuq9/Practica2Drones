import json
import time
import random
import math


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


# --- Restricción no-fly en 3D simplificada ---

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


# --- Evaluación de ruta ---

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


# --- Ruta inicial greedy ---

def greedy_route(d, nodes, edges):
    hub = d["hub"]
    all_nodes = sorted(nodes.keys())
    to_visit = [x for x in all_nodes if x != hub]

    route = [hub]
    cur = hub

    while to_visit:
        candidates = sorted(to_visit, key=lambda v: edges[(cur, v)][0])
        pool = candidates[:10] if len(candidates) >= 10 else candidates[:]
        random.shuffle(pool)

        chosen = None
        for v in pool:
            if not edge_forbidden(d, nodes, cur, v):
                chosen = v
                break

        if chosen is None:
            chosen = candidates[0]

        route.append(chosen)
        to_visit.remove(chosen)
        cur = chosen

    route.append(hub)
    return route


# --- Pareto básico ---

def dominates(a, b):
    return (
        a[0] <= b[0] and a[1] <= b[1] and a[2] <= b[2]
        and (a[0] < b[0] or a[1] < b[1] or a[2] < b[2])
    )


def pareto_add(front, sol):
    # Si ya está dominada por alguna, no se añade
    for f in front:
        if dominates(f, sol):
            return front

    # Si domina a algunas, se eliminan
    new_front = [f for f in front if not dominates(sol, f)]
    new_front.append(sol)
    return new_front


def solve(path):
    t0 = time.perf_counter()
    d, nodes, edges = load_instance(path)

    random.seed(123)

    cur_route = greedy_route(d, nodes, edges)
    ok, cur_d, cur_r, cur_rec = eval_route(d, nodes, edges, cur_route)

    # Función de score para el SA
    def score(dd, rr, rec, feasible):
        if not feasible:
            return 10**9 + dd + rr + rec * 1000
        return dd + rr * 2 + rec * 200

    cur_s = score(cur_d, cur_r, cur_rec, ok)

    front = []
    if ok:
        front = pareto_add(front, (cur_d, cur_r, cur_rec))

    # Parámetros del simulated annealing
    T = 200.0
    steps = 1500

    inner = cur_route[1:-1]

    for _ in range(steps):
        i = random.randrange(len(inner))
        j = random.randrange(len(inner))
        if i == j:
            continue

        new_inner = inner[:]
        new_inner[i], new_inner[j] = new_inner[j], new_inner[i]
        new_route = [d["hub"]] + new_inner + [d["hub"]]

        nok, nd, nr, nrec = eval_route(d, nodes, edges, new_route)
        ns = score(nd, nr, nrec, nok)

        # Regla de aceptación
        if ns < cur_s or random.random() < math.exp((cur_s - ns) / max(1e-6, T)):
            inner = new_inner
            cur_s = ns
            cur_d, cur_r, cur_rec = nd, nr, nrec
            ok = nok

            if ok:
                front = pareto_add(front, (nd, nr, nrec))

        T *= 0.999

    # Elegir solución representativa del frente
    if front:
        best = min(front, key=lambda x: x[0])
        best_d, best_r, best_rec = best
        feasible_best = True
    else:
        best_d, best_r, best_rec = cur_d, cur_r, cur_rec
        feasible_best = bool(ok)

    # Convertir el frente Pareto a una lista de dicts
    pareto_list = []
    for (dd, rr, rrec) in front:
        pareto_list.append(
            {"distance": float(dd), "risk": float(rr), "recharges": int(rrec)}
        )

    t1 = time.perf_counter()
    return {
        "algo": "meta",
        "time_ms": int((t1 - t0) * 1000),
        "solutions": len(front) if front else 1,
        "best_distance": round(best_d, 3),
        "best_risk": round(best_r, 3),
        "best_recharges": int(best_rec),
        "feasible_best": bool(feasible_best),
        "pareto": pareto_list,
    }
