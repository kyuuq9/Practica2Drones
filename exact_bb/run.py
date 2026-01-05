import sys
import json
from bb import solve

if __name__ == "__main__":
    path = sys.argv[1]
    res = solve(path, time_limit_s=2.0)
    print(json.dumps(res))
