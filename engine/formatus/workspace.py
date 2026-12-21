from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
import uuid

from . import knowledge, learning, orders
from .security import GIB, Stop, PACK, digest, install, local, require, verify, write

SCHEMA = """
begin immediate;
create table if not exists sources(id text primary key,name text,created integer,records integer,preview text);
create virtual table if not exists chunks using fts5(src UNINDEXED,pos UNINDEXED,body);
create table if not exists jobs(id text primary key,objective text,route text,sources text,state text,
created integer,phase text,summary text,reportHash text);
create table if not exists audit(seq integer primary key, at integer, kind text, ref text, detail text);
pragma user_version=1;
commit;
"""
ACTIVE = {"Running", "Pausing", "Cancelling"}
USABLE = {"Qualified", "Experimental", "Indexed"}
DEFAULTS = dict(maxSeconds=1800, rounds=2, steps=90, allowExport=True, compact=False, roots=[], destinations=[])


class Workspace:
    def __init__(self, root):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root = local(root)
        require(root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077, "Use a private workspace.")
        policy = root / "policy.json"
        self.policy = DEFAULTS.copy()
        if policy.exists():
            cfg = json.loads(local(policy).read_bytes())
            require(type(cfg) is dict and cfg.keys() <= DEFAULTS.keys(), "Unknown policy.")
            self.policy.update(cfg)
        for k, v in self.policy.items():
            require(type(v) is type(DEFAULTS[k]), "Invalid policy type.")
            if type(v) is int:
                require(0 < v <= DEFAULTS[k], "Policy exceeds supported budget.")
            if type(v) is list:
                for p in v:
                    require(local(p).is_dir(), "Invalid approved folder.")
        require(not (root/"journal.sqlite").is_symlink(), "Invalid workspace.")
        self.db = sqlite3.connect(root/"journal.sqlite", timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma journal_mode=wal")
        self.db.execute("pragma secure_delete=on")
        v = self.db.execute("pragma user_version").fetchone()[0]
        require(v in (0, 1), "A newer app is required to open this workspace.")
        if not v:
            self.db.executescript(SCHEMA)
        self.db.execute("""create table if not exists checkpoints(
             job text, name text, sha text, primary key(job,name))""")

    @contextmanager
    def lock(self):
        with os.fdopen(os.open(self.root/"lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stop("Another task is active. Wait for it to finish.") from None
            with self.db:
                for row in self.db.execute("select id,state from jobs where state in ('Running','Pausing','Cancelling')").fetchall():
                    state = "Cancelled" if row["state"] == "Cancelling" else "Paused"
                    self.transition(row["id"], state, "Interrupted. Resume from the last completed stage.")
            yield

    def audit(self, kind, ref, detail=""):
        self.db.execute("insert into audit(at,kind,ref,detail) values(unixepoch(),?,?,?)", (kind, ref, detail))

    def permit(self, p, key):
        p = local(p)
        paths = self.policy[key]
        require(not paths or any(p.is_relative_to(d) for d in paths), "Folder outside approved policy.")
        require(not p.is_relative_to(self.root), "Choose a folder outside the workspace.")
        return p

    def ingest(self, path):
        p = self.permit(path, "roots")
        key, name, chunks = knowledge.LocalFiles.snapshot(p)
        with self.db:
            if self.db.execute("insert or ignore into sources values(?,?,unixepoch(),?,?)",
                               (key, name, len(chunks), chunks[0][1][:200])).rowcount:
                self.db.executemany("insert into chunks values(?,?,?)", ((key,n,b) for n,b in chunks))
            self.audit("approved snapshot", key)
        return key

    def get(self, job):
        row = self.db.execute("select * from jobs where id=?", (job,)).fetchone()
        require(row, "Unknown job.")
        return dict(row)

    def transition(self, job, state, phase, summary="", report_hash=""):
        current = self.get(job)["state"]
        allowed = {"Queued": {"Running","Cancelled"}, "Running": {"Pausing","Cancelling","Failed",*USABLE},
                   "Paused": {"Running","Cancelled"}, "Pausing": {"Paused","Failed","Cancelling"},
                   "Cancelling": {"Cancelled","Failed"}}
        require(state in allowed.get(current, set()) or (current=="Running" and state=="Paused"),
                "That job has changed. Refresh the library.")
        require(self.db.execute("update jobs set state=?,phase=?,summary=?,reportHash=? where id=? and state=?",
                (state, phase, summary, report_hash, job, current)).rowcount, "Job changed.")
        self.audit(state, job, phase)

    def control(self, job, action):
        with self.db:
            state = self.get(job)["state"]
            next_state = "Pausing" if action == "pause" else ("Cancelling" if state in ACTIVE else "Cancelled")
            self.transition(job, next_state, "Stopping at a safe boundary")

    def create(self, objective, ids, mode):
        route = knowledge.plan(objective, mode)
        require(type(ids) is list and 0 < len(ids) <= 16 and len(set(ids)) == len(ids), "Select 1–16 sources.")
        for key in ids:
            require(self.db.execute("select 1 from sources where id=?", (key,)).fetchone(), "Select approved sources.")
        job = uuid.uuid4().hex
        with self.db:
            self.db.execute("insert into jobs values(?,?,?,?,'Queued',unixepoch(),'Waiting','','')",
                            (job, objective, route, json.dumps(ids)))
            self.audit("Queued", job)
        return job

    def checkpoint(self, job, name, path, commit):
        if commit:
            with self.db:
                self.db.execute("insert into checkpoints values(?,?,?)",(job,name,digest(path)))
            return True
        row = self.db.execute("select sha from checkpoints where job=? and name=?",(job,name)).fetchone()
        if row is None:
            return False
        require(path.is_file() and digest(path) == row[0], "Saved progress is damaged. Start a new job.")
        return True

    def execute(self, job):
        row = self.get(job)
        ids = json.loads(row["sources"])
        folder = self.root / job
        with self.db:
            self.transition(job, "Running", "Understanding your data")

        def check():
            require(self.get(job)["state"] == "Running", "Paused or cancelled.")
            require(time.time()-row["created"] < self.policy["maxSeconds"], "Time budget reached. Start a new job.")
            require(shutil.disk_usage(self.root).free > GIB, "Low disk space. Free space before retrying.")
            if folder.exists():
                require(not any(p.is_symlink() for p in folder.rglob("*")), "Links are disabled in job folders.")
                require(sum(p.stat().st_size for p in folder.rglob("*")) <= GIB, "Artifact budget reached.")
        def event(message):
            check()
            with self.db:
                self.db.execute("update jobs set phase=? where id=? and state='Running'", (message,job))
                self.audit("phase", job, message)
        try:
            folder.mkdir(mode=0o700, exist_ok=True)
            local(folder)
            event("Planning what your AI should learn")
            spec = dict(schema=1, job=job, sources=ids, route=row["route"], tools=[], network=False,
                        revision=PACK["revision"], rounds=self.policy["rounds"], steps=self.policy["steps"],
                        engine=learning.hashes_code(), compact=self.policy["compact"])
            config = folder/"plan.json"
            if config.exists():
                require(json.loads(config.read_bytes()) == spec, "The plan changed. Create a new version.")
            write(config, spec)
            if row["route"] == "Fine-tuned":
                require((self.root/"base").is_dir(), "Import the approved Qwen pack in Settings and start again.")
                groups = orders.split(knowledge.orders(self.db, ids))
                def checkpoint(name, path, commit):
                    return self.checkpoint(job, name, path, commit)
                report = learning.run(self.root, folder, groups, job, event, check, checkpoint,
                                      spec["rounds"], spec["steps"], spec["compact"])
                status = "Qualified" if report["qualified"] else "Experimental"
                a,b = report["baseline"], report["candidate"]
                size = (folder / f"round{report['selected']}" / "adapter/adapters.safetensors").stat().st_size
                other = report["transfer"]["candidate"]
                note = (f"Source test · Base {a['passed']}/16 · Candidate {b['passed']}/16 · "
                        f"Missing fields {b['abstained']}/4 · 95% interval {b['wilson95']}\n"
                        f"Varied formats · Base {report['transfer']['base']['passed']}/16 · Candidate {other['passed']}/16 · "
                        f"Missing fields {other['abstained']}/4 · 95% interval {other['wilson95']}\n"
                        f"Adapter {size/1e6:.1f} MB · {('4-bit QLoRA' if spec['compact'] else 'LoRA')} · "
                        f"Round {report['selected']} of {len(report['history'])} · "
                        f"{report['peak']/1e9:.2f} GB peak MLX memory · {report['seconds']} s this session")
            else:
                status = "Indexed"
                report = dict(qualified=False, search="FTS5 top 3")
                note = "Local excerpt search. No weights trained or answer quality measured."
            event("Preparing your AI")
            write(folder/"report.json", report | dict(plan=spec))
            with self.db:
                self.db.execute("begin immediate")
                check()
                self.transition(job, status, "Review results in Models", note, digest(folder/"report.json"))
        except Exception as exc:
            with self.db:
                state = self.get(job)["state"]
                new = {"Pausing":"Paused", "Cancelling":"Cancelled"}.get(state,"Failed")
                message = str(exc) if isinstance(exc, Stop) else "Worker stopped ("+type(exc).__name__+"). Check the files and local resources."
                self.transition(job, new, message)
            if new == "Failed":
                raise Stop(message) from exc

    def report(self, row):
        path = self.root/row["id"]/"report.json"
        require(row["state"] in USABLE and digest(path) == row["reportHash"], "Result unavailable or damaged.")
        report = json.loads(path.read_bytes())
        if row["route"] == "Fine-tuned":
            i = report["selected"]
            adapter = path.parent/f"round{i}"/"adapter"
            learning.sealed(adapter, report["history"][i-1]["training"]["files"])
            return report, adapter
        return report, None

    def chat(self, job, text, preview):
        row = self.get(job)
        require(row["state"] != "Experimental" or preview is True, "Choose Preview to use an experimental version.")
        require(0 < len(knowledge.safe(text)) <= 512, "Enter a short question.")
        report, adapter = self.report(row)
        with self.db:
            self.audit("query", job)
        if adapter:
            learning.preflight(self.root)
            model = learning.Session(verify(self.root/"base"), adapter, report["plan"].get("compact",False))
            return model.reply(text)
        hits = knowledge.retrieve(self.db, report["plan"]["sources"], text)
        return "\n\n".join(f"{r['body']}\n— {r['name']} · record {r['pos']} · {r['src'][:8]}" for r in hits) or "No matching evidence."

    def export(self, job, destination):
        require(self.policy["allowExport"], "Export is disabled.")
        dest = self.permit(destination, "destinations")
        row = self.get(job)
        report, adapter = self.report(row)
        target = dest / ("Formatus-"+job)
        require(not target.exists() and not target.is_symlink(), "Choose a new destination.")
        with tempfile.TemporaryDirectory(dir=dest) as temp:
            out = Path(temp)/"export"
            out.mkdir()
            write(out/"report.json", report)
            if adapter:
                base = verify(self.root/"base")
                for name in ("adapters.safetensors","adapter_config.json"):
                    shutil.copyfile(adapter/name, out/name)
                    require(digest(out/name) == digest(adapter/name), "Copy verification failed.")
                shutil.copyfile(base/"LICENSE", out/"LICENSE")
                learning.preflight(self.root)
                probe = "Send 27 units of CK-620."
                compact = report["plan"].get("compact",False)
                before = learning.Session(base, adapter, compact).reply(probe)
                learning.unload()
                after = learning.Session(base, out, compact).reply(probe)
                require(before == after, "Export reload changed the smoke response.")
            else:
                chunks = [dict(r) for src in report["plan"]["sources"] for r in
                          self.db.execute("select * from chunks where src=?", (src,))]
                write(out/"chunks.json", chunks)
            write(out/"manifest.json", dict(schema=1, job=job, state=row["state"], route=row["route"],
                    files=learning.hashes(out), reloadMatched=bool(adapter)))
            out.rename(target)
        with self.db:
            self.audit("export", job)
        return str(target)

    def remove(self, key, source=False):
        with self.db:
            if source:
                require(not any(key in json.loads(r[0]) for r in self.db.execute("select sources from jobs")),
                        "Delete all derived jobs first. Exported copies must be managed separately.")
                self.db.execute("delete from chunks where src=?", (key,))
                self.db.execute("delete from sources where id=?", (key,))
            else:
                self.get(key)
                folder = self.root/key
                if folder.exists():
                    shutil.rmtree(local(folder))
                self.db.execute("delete from checkpoints where job=?", (key,))
                self.db.execute("delete from jobs where id=?", (key,))
            self.audit("remove source" if source else "delete version", key)

    def state(self):
        jobs = []
        for r in self.db.execute("select * from jobs order by rowid desc"):
            events = self.db.execute("select detail from audit where ref=? and detail!='' order by seq desc limit 45",(r["id"],))
            jobs.append(dict(r) | dict(sources=json.loads(r["sources"]), events=[e[0] for e in events]))
        return dict(sources=list(map(dict,self.db.execute("select * from sources order by created desc"))), jobs=jobs,
                    installed=(self.root/"base/manifest.json").is_file(), free=shutil.disk_usage(self.root).free)
