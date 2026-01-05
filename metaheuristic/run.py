import sys
import json
import os
from meta import solve

if __name__ == "__main__":
    path = sys.argv[1]
    res = solve(path)

    # Guardar el frente Pareto en un fichero aparte
    os.makedirs("out", exist_ok=True)
    name = os.path.basename(path).replace(".json", "")
    out_path = os.path.join("out", f"pareto_{name}.json")

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res.get("pareto", []), f, indent=2)

    # Imprimir un resumen para experiments.py (sin incluir la lista completa)
    res.pop("pareto", None)
    print(json.dumps(res))
