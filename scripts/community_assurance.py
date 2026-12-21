# SPDX-License-Identifier: Apache-2.0
"""Offline development comparison for a completed Northwind benchmark only."""
import contextlib
import hashlib
import json
from pathlib import Path
import re
import signal
import sqlite3
import sys

root = Path(__file__).resolve().parents[1]
core = root.parent / "PrivusFormatusCore"
if not core.is_dir():  # private parent submodule layout
    core = root.parent / "core"
if not (core / "formatus_core" / "assurance.py").is_file():
    raise SystemExit("Provide the reviewed sibling Core checkout.")
sys.path[:0] = [str(root / "engine"), str(core)]
from formatus.security import offline, verify, digest, local, require, PACK
offline()
from formatus import learning, orders, knowledge
from formatus_core import API_VERSION
from formatus_core.assurance import Case, compare


def suite(prefix, start, count, missing):
    rows = []
    for i in range(count):
        part = f"{prefix}-{start+i}"
        qty = 101+i+start//100
        if i < count - missing:
            text = (f"Request {qty} pieces of {part}." if prefix == "DX"
                    else f"Order line | part {part} | units {qty}")
            label = {"part_number":part, "quantity":qty}
        else:
            text = "Material requested " + (part if i % 2 else f"{qty} pieces")
            label = {}
        rows.append(Case(part, text, label, not label))
    return rows


def run(workspace, job):
    require(API_VERSION == 1 and re.fullmatch("[a-f0-9]{32}",job), "Invalid API version or job.")
    ws = local(Path(workspace))
    journal = local(ws / "journal.sqlite")
    require(not (ws / "journal.sqlite-wal").exists(), "Close the fixture workspace first.")
    with contextlib.closing(sqlite3.connect(journal.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
        path = local(ws / job / "report.json")
        record = db.execute("select reportHash from jobs where id=? and state in ('Qualified','Experimental')",
                            (job,)).fetchone()
        require(record and digest(path)==record[0], "No verified completed job.")
    report = json.loads(path.read_bytes())
    handbook, _, lines = knowledge.LocalFiles.snapshot(root / "fixtures/handbook.txt")
    csv_id, _, _ = knowledge.LocalFiles.snapshot(root / "fixtures/verification.csv")
    mixed_id, _, _ = knowledge.LocalFiles.snapshot(root / "fixtures/mixed-orders.csv")
    plan = report["plan"]
    require(plan["job"] == job and plan["sources"] in ([handbook, csv_id], [handbook, mixed_id])
            and report["pack"]==PACK and report["system"]==orders.SYSTEM, "Use the Northwind verification job.")
    index = report["selected"]
    require(type(index) is int and 1 <= index <= 2, "Invalid round.")
    adapter = ws / job / f"round{index}" / "adapter"
    learning.sealed(adapter, report["history"][index-1]["training"]["files"])
    hardware = learning.preflight(ws)
    base = verify(ws / "base")

    class MLX:
        @contextlib.contextmanager
        def open_model(self, *, trained):
            session = learning.Session(base, adapter if trained else None, plan["compact"])
            try:
                yield session.reply
            finally:
                del session
                learning.unload()

    with contextlib.closing(sqlite3.connect(":memory:")) as db:
        db.execute("create virtual table rules using fts5(body)")
        db.executemany("insert into rules values(?)",[(body,) for _,body in lines])

        def retrieve(text):
            terms = [w for w in ("part", "quantity", "units", "pieces") if w in text.lower()]
            query = " OR ".join(["quantities", *terms])
            row = db.execute("select body from rules where rules match ? order by rank limit 1",(query,)).fetchone()
            return row[0] if row else ""

        result = compare(MLX(), suite("DX",8100,8,2), suite("QZ",9200,16,4),
                         retrieve=retrieve, grade=orders.correct, require_weights=True)
    return dict(result, suite="northwind-extra-v1", device=hardware["device"],
                revision=PACK["revision"], adapter=digest(adapter/"adapters.safetensors"),
                compact=plan["compact"], evidence=handbook, training_snapshot=plan["sources"][1], engine=learning.hashes_code())


if __name__ == "__main__":
    signal.alarm(180)
    with contextlib.redirect_stdout(sys.stderr):
        answer = run(*sys.argv[1:])
    print(json.dumps(answer,indent=2,sort_keys=True))
