import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from formatus import learning, orders as po
from formatus.security import Stop, write
from formatus.workspace import Workspace


class FakeTeacher:
    """For validation tests only. Does not implement training."""
    def reply(self, text, teach):
        import re
        return re.search(r"\d+ units of [A-Z]+-\d+",text).group(0)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root/"workspace")
        self.groups = po.split([po.Order(f"AX-{i+200}",i+1,"fiction",i) for i in range(80)])

    def tearDown(self):
        self.ws.db.close()
        self.tmp.cleanup()

    def test_transfer_is_locked(self):
        a = po.transfer_suite(self.groups)
        self.assertEqual(a,po.transfer_suite(self.groups))
        self.assertEqual(len(a),16)
        self.assertEqual(sum(not label for _,_,label in a),4)
        self.assertEqual(len({q for _,q,_ in a}),16)
        for group in self.groups.values():
            self.assertFalse({x.part_number for x in group} & {x.part_number for x,_,_ in a})
            self.assertFalse({x.quantity for x in group} & {x.quantity for x,_,_ in a})

    def test_receipt_corruption(self):
        p = self.root/"score.json"
        write(p,dict(passed=1))
        self.assertFalse(self.ws.checkpoint("j","score",p,False))
        self.ws.checkpoint("j","score",p,True)
        write(p,dict(passed=16))
        self.assertRaises(Stop,self.ws.checkpoint,"j","score",p,False)

    def test_curation_and_renderer(self):
        stats = learning.generate(FakeTeacher(),self.groups,"fake",self.root,True,"fields",lambda _:None,lambda:None)
        self.assertEqual(stats["teacher"],56)
        canonical = json.loads((self.root/"examples.json").read_bytes())
        rows = (self.root/"train.jsonl").read_text().splitlines()
        held = {o.part_number for k,orders in self.groups.items() if k!="train" for o in orders}
        for sample, line in zip(canonical,rows,strict=True):
            self.assertNotIn(sample["scenario_family"],held)
            self.assertEqual(json.loads(line),dict(messages=sample["messages"]))
            self.assertEqual([m["role"] for m in sample["messages"]],["system","user","assistant"])
            self.assertTrue(po.correct(sample["messages"][-1]["content"],sample["expected_output"]))

    def test_teacher_failure_stops(self):
        with patch.object(FakeTeacher,"reply",return_value="Wrong data") as reply:
            self.assertRaises(Stop,learning.generate,FakeTeacher(),self.groups,"fake",self.root,
                              False,"initial",lambda _:None,lambda:None)
            self.assertEqual(reply.call_count,3*len(self.groups["train"]))
            self.assertFalse((self.root/"train.jsonl").exists())

    def test_expiry(self):
        file = self.root/"demo.txt"
        write(file,"Juniper")
        key = self.ws.ingest(file)
        job = self.ws.create("Find records",[key],"auto")
        with self.ws.db:
            self.ws.db.execute("update jobs set created=0 where id=?",(job,))
        self.assertRaisesRegex(Stop,"Time budget",self.ws.execute,job)
        self.assertEqual(self.ws.get(job)["state"],"Failed")

    def test_privacy_and_export_boundary(self):
        p = self.root/"demo.txt"
        write(p,"Juniper dock")
        job = self.ws.create("Find records",[self.ws.ingest(p)],"auto")
        self.ws.execute(job)
        self.ws.chat(job,"Juniper",False)
        self.ws.policy["allowExport"] = False
        self.assertRaises(Stop,self.ws.export,job,self.root)
        self.assertNotIn("Juniper",str([dict(r) for r in self.ws.db.execute("select * from audit")]))
        write(self.ws.root/job/"report.json",{})
        self.assertRaises(Stop,self.ws.chat,job,"Juniper",False)
