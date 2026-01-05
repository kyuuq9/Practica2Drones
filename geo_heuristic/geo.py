import json
import time
import random


def load_instance(path):
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    nodes = {n["id"]: (n["x"], n["y"], n["z"]) for n in d["nodes"]}
    edges = {(e["u"], e["v"]): (e["distance"], e["risk"], e["battery"]) for e in d["edges"]}
    return d, nodes, edges


# --- Geometría 2D ---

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

    # Caso general
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True

    # Casos colineales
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


# --- Restricción no-fly en 3D simplificada (polígono XY + rango de Z) ---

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

        # Si umbral es bajo, solo será viable si se llega a un nodo de recarga
        if bat < thr:
            if v in recharge:
                rec += 1
                bat = cap
            else:
                return False, dist, risk, rec

    return True, dist, risk, rec


# --- Construcción de ruta (greedy con variación para evitar bloqueos) ---

def greedy_route_try(d, nodes, edges):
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


def solve(path):
    t0 = time.perf_counter()
    d, nodes, edges = load_instance(path)

    best = None
    best_score = float("inf")

    # Probar varias construcciones para intentar obtener ruta factible
    tries = 60
    for _ in range(tries):
        route = greedy_route_try(d, nodes, edges)
        feasible, dist, risk, rec = eval_route(d, nodes, edges, route)

        # Score simple para comparar intentos
        score = dist + risk * 2 + rec * 200
        if not feasible:
            score += 10**7

        if score < best_score:
            best_score = score
            best = (feasible, dist, risk, rec)

        if feasible:
            break

    feasible, dist, risk, rec = best

    t1 = time.perf_counter()
    return {
        "algo": "geo",
        "time_ms": int((t1 - t0) * 1000),
        "solutions": 1,
        "best_distance": round(dist, 3),
        "best_risk": round(risk, 3),
        "best_recharges": int(rec),
        "feasible_best": bool(feasible),
    }
