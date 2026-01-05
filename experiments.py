import os
import json
import random
import csv
import subprocess
import sys

SIZES = [10, 15, 20, 25]
REPS = 5


def ensure_dirs():
    os.makedirs("data", exist_ok=True)


def dist3(a, b):
    dx = a["x"] - b["x"]
    dy = a["y"] - b["y"]
    dz = a["z"] - b["z"]
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def gen_instance(n, seed=42):
    random.seed(seed + n)

    # N incluye el hub (id=0). Los destinos son 1..n-1
    nodes = []
    for i in range(n):
        nodes.append(
            {
                "id": i,
                "x": random.uniform(0, 100),
                "y": random.uniform(0, 100),
                "z": random.uniform(10, 40),
            }
        )

    hub = 0
    battery_capacity = 120.0
    battery_threshold = 15.0

    recharge_nodes = {hub}
    if n > 6:
        recharge_nodes.add(2)
        recharge_nodes.add(n // 2)

    # Zonas no-fly (rectángulos en XY con rango de altura)
    zones = []
    for _ in range(3):
        x0 = random.uniform(20, 70)
        y0 = random.uniform(20, 70)
        w = random.uniform(10, 25)
        h = random.uniform(10, 25)
        poly = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]]
        zones.append(
            {
                "min_z": 0,
                "max_z": 60,
                "polygon_xy": poly,
            }
        )

    # Grafo completo dirigido: aristas u->v para u != v
    # distance: distancia euclídea en 3D
    # risk: valor simple basado en cercanía al centro del mapa
    # battery: proporcional a la distancia
    edges = []
    for u in range(n):
        for v in range(n):
            if u == v:
                continue

            duv = dist3(nodes[u], nodes[v])

            mx = (nodes[u]["x"] + nodes[v]["x"]) / 2
            my = (nodes[u]["y"] + nodes[v]["y"]) / 2
            center_pen = ((mx - 50) ** 2 + (my - 50) ** 2) ** 0.5
            risk = 1.0 + (70 - min(70, center_pen)) / 10.0

            battery = duv * 0.9

            edges.append(
                {
                    "u": u,
                    "v": v,
                    "distance": round(duv, 3),
                    "risk": round(risk, 3),
                    "battery": round(battery, 3),
                }
            )

    return {
        "hub": hub,
        "battery_capacity": battery_capacity,
        "battery_threshold": battery_threshold,
        "recharge_nodes": sorted(list(recharge_nodes)),
        "nodes": nodes,
        "edges": edges,
        "no_fly_zones": zones,
    }


def write_instances():
    for n in SIZES:
        inst = gen_instance(n)
        path = f"data/instance_{n}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(inst, f, indent=2)
        print("Instancia generada:", path)


def run_solver(cmd):
    # Imprimir una línea JSON final por stdout
    out = subprocess.check_output(cmd, text=True)
    line = out.strip().splitlines()[-1]
    return json.loads(line)


def main():
    ensure_dirs()
    write_instances()

    csv_path = "results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "algo",
                "N",
                "rep",
                "time_ms",
                "solutions",
                "best_distance",
                "best_risk",
                "best_recharges",
                "feasible_best",
            ]
        )

        for n in SIZES:
            inst_path = f"data/instance_{n}.json"

            for rep in range(1, REPS + 1):
                for algo, run_py in [
                    ("bb", "exact_bb/run.py"),
                    ("geo", "geo_heuristic/run.py"),
                    ("meta", "metaheuristic/run.py"),
                ]:
                    cmd = [sys.executable, run_py, inst_path]
                    res = run_solver(cmd)

                    w.writerow(
                        [
                            algo,
                            n,
                            rep,
                            res.get("time_ms", 0),
                            res.get("solutions", 0),
                            res.get("best_distance", ""),
                            res.get("best_risk", ""),
                            res.get("best_recharges", ""),
                            res.get("feasible_best", False),
                        ]
                    )

                    print("OK", algo, n, rep, "time_ms=", res.get("time_ms"))

    print("\nGuardado:", csv_path)
    print("Nota: si ejecutas metaheuristic, se generan ficheros Pareto en la carpeta out/.")


if __name__ == "__main__":
    main()
