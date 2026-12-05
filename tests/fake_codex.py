#!/usr/bin/env python3.14
"""Reply to scripted RPCs in order, including across App Server restarts."""
import json
import os
from pathlib import Path
import sys
import time

root = Path.home()
if sys.argv[1:3] == ["exec", "resume"]:
    with (root / "sent").open("a") as out:
        print(json.dumps([os.getcwd(), *sys.argv[1:], sys.stdin.read()]), file=out)
    print("PRIVATE-OUTPUT", file=sys.stderr)
    sys.exit(int(os.environ.get("RESUME_EXIT", 0)))

assert sys.argv[1:] == ["app-server", "--stdio"]
steps = root / "steps"
ready = False
for line in sys.stdin:
    msg = json.loads(line)
    method = msg["method"]
    if method == "initialize":
        result = {"result": {}}
    elif method == "initialized":
        ready = True
        continue
    else:
        assert ready
        remaining = json.loads(steps.read_text())
        expected, params, result = remaining.pop(0)
        assert [method, msg["params"]] == [expected, params]
        steps.write_text(json.dumps(remaining))
    if result == "timeout":
        print("{", end="", flush=True)
        time.sleep(30)
    if result == "EOF":
        break
    if result == "malformed":
        print("PRIVATE-OUTPUT", flush=True)
        break
    print(json.dumps({"id": msg["id"] + 100, "result": "wrong response"}))
    print(json.dumps({"method": "notice", "params": {}}))
    print(json.dumps({"id": msg["id"], **result}), flush=True)
