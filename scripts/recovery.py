"""Real macOS pipe, pause, crash and reload test. Uses a new private benchmark home."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

repo = Path.cwd()
resources = Path(sys.argv[1]).absolute()/"Contents/Resources" if len(sys.argv)>1 else None
python = resources/"runtime/bin/python3.12" if resources else repo/"engine/.venv/bin/python"
entry = resources/"engine/entry.py" if resources else repo/"engine/entry.py"
home = Path(tempfile.mkdtemp(dir=repo/".stage", prefix="recovery-"))
print(home,flush=True)
workspace = home/"Library/Application Support/Privus Formatus"
cmd = ["/usr/bin/sandbox-exec","-p","(version 1)(allow default)(deny network*)",python,"-I","-B",entry,"rpc"]


def invoke(method, wait=True, **kw):
    p = subprocess.Popen(cmd, env={"HOME":str(home),"PATH":"/usr/bin:/bin","LANG":"en_US.UTF-8"},
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p.stdin.write((json.dumps(dict(version=1, method=method, **kw))+"\n").encode())
    p.stdin.close()
    return finish(p) if wait else p


def finish(p):
    data = json.loads(p.stdout.readline())
    assert p.wait(timeout=15)==0 and "result" in data, data
    return data["result"]


def until(match, previous=None):
    deadline = time.monotonic()+240
    while time.monotonic() < deadline:
        jobs = invoke("state")["jobs"]
        if jobs and jobs[0]["id"] != previous:
            job = jobs[0]
            if match in job["phase"]:
                return job["id"]
            assert job["state"] not in ("Failed","Qualified","Experimental"),job
        time.sleep(.35)
    raise TimeoutError(match)


assert not invoke("state")["jobs"] and workspace.is_dir()
(workspace/"policy.json").write_text(json.dumps({"compact":True}))
assert invoke("install",path=str(repo/".stage/base"))["installed"]
keys = invoke("add",paths=[str(repo/"fixtures"/n) for n in ["handbook.txt","verification.csv"]])["added"]
spec = dict(text="Extract purchase-order part numbers and quantities into valid JSON.",mode="auto",sources=keys)
p = invoke("create",False,**spec)
job = until("Checked")
invoke("pause",id=job)
assert finish(p)["jobs"][0]["state"]=="Paused"
print("Paused during generation",flush=True)
p = invoke("resume",False,id=job)
assert until("Step ")==job
receipt = (workspace/job/"dataset0.json").stat().st_mtime_ns
p.kill()
p.wait(timeout=15)
assert invoke("recover")["jobs"][0]["state"]=="Paused"
print("Recovered after forced trainer exit",flush=True)
result = invoke("resume",id=job)["jobs"][0]
assert (workspace/job/"dataset0.json").stat().st_mtime_ns==receipt
assert result["state"] in ("Qualified","Experimental"),result
print(result["state"],result["summary"],flush=True)
print(invoke("chat",id=job,text="Send 27 units of CK-620.",preview=True),flush=True)
dest = Path(invoke("export",id=job,path=str(home))["answer"])
assert json.loads((dest/"manifest.json").read_text())["reloadMatched"]
p = invoke("create",False,**spec)
cancel = until("Testing the original", previous=job)
invoke("cancel",id=cancel)
assert finish(p)["jobs"][0]["state"]=="Cancelled"
assert invoke("state")["jobs"][1]["id"]==job
print("Export reload, cancellation and earlier version preservation passed",flush=True)
