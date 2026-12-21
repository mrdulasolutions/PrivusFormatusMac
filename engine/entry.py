"""Single-request private pipe entrypoint. No shell expansion or network listener."""
import contextlib
import json
import os
from pathlib import Path
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from formatus.security import Stop, offline, require, verify, install, PACK, write
offline()
from formatus.workspace import Workspace

OBJECTIVE = "Create an AI that extracts purchase-order part numbers and quantities into valid JSON."


def timeout(*args):
    raise Stop("Time budget reached. Start a new job.")


def handle(ws, req):
    require(type(req) is dict and req.get("version") == 1, "Update the application and worker together.")
    method, key = req["method"], req.get("id","")
    if method == "state":
        return ws.state()
    if method in ("pause", "cancel"):
        ws.control(key, method)
        return ws.state()
    with ws.lock():
        if method == "recover":
            pass
        elif method == "add":
            paths = req["paths"]
            require(type(paths) is list and 1 <= len(paths) <= 16, "Choose up to 16 local files.")
            keys = [ws.ingest(p) for p in paths]
            return ws.state() | dict(added=keys)
        elif method == "install":
            install(Path(req["path"]), ws.root)
            with ws.db:
                ws.audit("import", PACK["revision"])
        elif method in ("create", "resume"):
            if method == "create":
                key = ws.create(req["text"], req["sources"], req["mode"])
            signal.alarm(ws.policy["maxSeconds"])
            ws.execute(key)
        elif method == "chat":
            return dict(answer=ws.chat(key,req["text"],req.get("preview",False)))
        elif method == "export":
            return dict(answer=ws.export(key,req["path"]))
        elif method in ("delete", "remove"):
            ws.remove(key, method=="remove")
        elif method == "examples":
            report, adapter = ws.report(ws.get(key))
            require(adapter, "No training examples for this route.")
            data = adapter.parent/"data"
            from formatus.learning import sealed
            sealed(data, json.loads((data.parent.parent/f"dataset{report['selected']-1}.json").read_bytes())["files"])
            rows = json.loads((data/"examples.json").read_bytes())
            return dict(answer="\n\n".join("\n".join(m["content"] for m in x["messages"][1:]) for x in rows[:8]))
        else:
            raise Stop("Unknown worker operation.")
    return ws.state()


def rpc(root):
    answer = {"version":1}
    try:
        raw = sys.stdin.buffer.readline(65537)
        require(len(raw)<=65536, "Request too large.")
        with contextlib.redirect_stdout(sys.stderr):
            result = handle(Workspace(root), json.loads(raw))
        answer["result"] = result
    except Stop as exc:
        answer.update(error=str(exc),code="blocked")
    except Exception as exc:
        answer.update(error="Check local permissions and file format. "+type(exc).__name__,code="worker")
    print(json.dumps(answer, allow_nan=False),flush=True)


def bench(pack, fixtures, dest, dataset="mixed-orders.csv"):
    dest.mkdir(mode=0o700)
    ws = Workspace(dest/"workspace")
    with ws.lock():
        install(pack,ws.root)
        ids = [ws.ingest(fixtures/name) for name in ("handbook.txt",dataset)]
        job = ws.create(OBJECTIVE, ids, "train")
        ws.execute(job)
        ws.db.close()
    ws = Workspace(dest/"workspace")
    with ws.lock():
        row = ws.get(job)
        print(row["state"], row["summary"])
        print(ws.chat(job, "Send 27 units of CK-620.", True))
        print(ws.export(job, dest))


if __name__ == "__main__":
    signal.signal(signal.SIGALRM,timeout)
    signal.alarm(120)
    if sys.argv[1:] == ["rpc"]:
        rpc(Path.home()/"Library/Application Support/Privus Formatus")
    elif sys.argv[1] == "verify":
        print(verify(Path(sys.argv[2]).absolute()))
    elif sys.argv[1] == "benchmark":
        signal.alarm(1800)
        bench(*(Path(x).absolute() for x in sys.argv[2:5]), *sys.argv[5:])
    else:
        raise SystemExit("Use rpc, verify or benchmark.")
