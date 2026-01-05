import sys
import json
from geo import solve

if __name__ == "__main__":
    path = sys.argv[1]
    res = solve(path)
    print(json.dumps(res))
