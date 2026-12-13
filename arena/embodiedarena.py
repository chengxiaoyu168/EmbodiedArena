"""EmbodiedArena Sprint 1 client. Python 3.9+, standard library only."""
import argparse
import json
import ssl
import sys
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://embodiedarena-amr.two13-7887.chatgpt.site"
TASKS = ("crossing", "tote", "dense")


def _call(route, task, data=None, page=0):
    if task not in TASKS:
        raise ValueError(task)
    url = f"{BASE}/api/{route}?task={task}&page={int(page)}"
    body = None if data is None else json.dumps(data, allow_nan=False).encode()
    ctx = ssl.create_default_context()
    if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").is_file():
        ctx.load_verify_locations("/etc/ssl/cert.pem")
    headers = {"User-Agent": "EmbodiedArena-SDK/1.0", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    with urlopen(Request(url, data=body, headers=headers), context=ctx, timeout=20) as response:
        return json.load(response)


def evaluate(theta, task="crossing"):
    return _call("evaluate", task, {"theta": theta})


def submit(theta, task="crossing", *, publish=False):
    """Explicitly publish parameters and evaluation results on the public board."""
    if publish is not True:
        raise ValueError("Public posting requires publish=True")
    return _call("submit", task, {"theta": theta, "publish": True})


def leaderboard(task="crossing", page=0):
    return _call("board", task, page=page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=TASKS, default="crossing")
    parser.add_argument("--theta", nargs=6, type=float, default=[4, 3, .065, .145, 1.3, 1.2])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true", help="publish these parameters and score")
    mode.add_argument("--board", action="store_true")
    args = parser.parse_args()
    if args.board:
        result = leaderboard(args.task)
    elif args.publish:
        result = submit(args.theta, args.task, publish=True)
    else:
        result = evaluate(args.theta, args.task)
    print(json.dumps(result, indent=2))
