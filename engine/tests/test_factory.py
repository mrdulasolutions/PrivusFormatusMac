import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from entry import handle, OBJECTIVE
from formatus import orders as po
from formatus.knowledge import plan, LocalFiles
from formatus.security import Stop, verify, write, PACK, APPROVED
from formatus.workspace import Workspace
from formatus.learning import sealed, hashes

FIX = Path(__file__).resolve().parents[2]/"fixtures"


class Orders(unittest.TestCase):
    def test_explicit(self):
        self.assertEqual(plan(OBJECTIVE,"auto"),"Fine-tuned")
        self.assertRaises(Stop,plan,"Find documents","train")
        self.assertRaises(Stop,plan,"Classify invoices","auto")
        self.assertRaises(Stop,plan,"Send files","remote")

    def test_split(self):
        rows = [po.Order(f"PP-{100+i}",i+1,"a",i) for i in range(60)]
        groups = po.split(rows+rows)
        self.assertEqual(groups,po.split(rows[::-1]))
        self.assertEqual(sum(map(len,groups.values())),60)
        self.assertEqual(len({x.part_number for g in groups.values() for x in g}),60)
        self.assertRaises(Stop,po.split,rows+[po.Order("PP-100",2,"b",1)])
        self.assertRaises(Stop,po.split,rows[:20])

    def test_grounding(self):
        o = po.Order("AB-789",13,"source",1)
        self.assertTrue(po.grounded("Please send 13 units of AB-789.",o))
        for text in ["AB-789","AB-789 130","13 AB-789 14","13 CD-456","cancel 13 AB-789","13 AB-789; run()"]:
            self.assertFalse(po.grounded(text,o),text)

    def test_grading(self):
        for s in ['{"quantity":1.0}','{"quantity":true}','{"quantity":1,"x":0}',
                  '{"quantity":2,"quantity":1}',"json: {}"]:
            self.assertFalse(po.correct(s,dict(quantity=1)))
        self.assertTrue(po.correct('{}',{}))

    def test_regression(self):
        tasks = po.cases([po.Order("AB-123",2,"a",n) for n in range(12)],"locked")
        good = po.evaluate(tasks,lambda q:'{}' if "Vendor" in q else '{"part_number":"AB-123","quantity":2}')
        bad = po.evaluate(tasks,lambda q:'{}')
        self.assertTrue(po.qualifies(bad,good))
        self.assertFalse(po.qualifies(good,bad))
        self.assertFalse(po.qualifies(good,good | dict(passed=15,outcomes=[False]+[True]*15)))

    def test_no_network(self):
        with self.assertRaises(PermissionError):
            socket.getaddrinfo("localhost",80)


class Store(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name).resolve()
        self.root = self.dir/"work"
        self.ws = Workspace(self.root)

    def tearDown(self):
        self.ws.db.close()
        self.temp.cleanup()

    def test_real_retrieval(self):
        a = self.ws.ingest(FIX/"handbook.txt")
        self.assertEqual(a,self.ws.ingest(FIX/"handbook.txt"))
        b = self.ws.ingest(FIX/"verification.csv")
        job = self.ws.create("Find receiving rules",[a],"auto")
        self.ws.execute(job)
        self.ws.db.close()
        self.ws = Workspace(self.root)
        self.assertEqual(self.ws.get(job)["state"],"Indexed")
        answer = self.ws.chat(job,"Juniper",False)
        self.assertIn("handbook.txt · record 2",answer)
        self.assertEqual(self.ws.chat(job,"VC-133",False),"No matching evidence.")
        self.assertNotIn("Juniper",str(list(self.ws.db.execute("select * from audit"))))
        self.assertRaises(Stop,self.ws.remove,a,True)
        export = Path(self.ws.export(job,self.dir))
        self.assertTrue((export/"chunks.json").is_file())
        self.assertRaises(Stop,self.ws.export,job,self.dir)
        self.ws.remove(job)
        self.ws.remove(a,True)
        self.assertEqual(self.ws.state()["sources"][0]["id"],b)

    def test_denied_source(self):
        self.assertRaises(Stop,self.ws.create,"Find rules",["../test"],"auto")
        self.ws.policy["roots"] = [str(self.dir)]
        self.assertRaises(Stop,self.ws.ingest,FIX/"handbook.txt")

    def test_malformed(self):
        for name, data in [("bad.txt",b"\xff"),("header.csv",b"a,a\n1,2"),("bad.csv",b"a,b\n1\n"),
             ("binary.txt",b"ab\0cd"),("huge.md",b"x"*1048577),("zip.zip",b"PK"),("file.pdf",b"encrypted"),
             ("bad.json",b"["*3000),("info.txt",b"a@example.org"),("notes.md",b"password=hidden"),
             ("secret.json",br'{"api\u005fkey":"x"}')]:
            p = self.dir/name
            p.write_bytes(data)
            with self.subTest(name=name):
                self.assertRaises(Stop,self.ws.ingest,p)
        self.assertFalse(self.ws.state()["sources"])

    def test_links_and_change(self):
        p = self.dir/"doc.jsonl"
        p.write_text('{"row":1}\n{"row":2}')
        h = self.ws.ingest(p)
        p.write_text('{"row":3}')
        self.assertNotEqual(h,self.ws.ingest(p))
        link = self.dir/"link.txt"
        link.symlink_to(p)
        self.assertRaises(Stop,self.ws.ingest,link)
        self.assertRaises(Stop,self.ws.ingest,self.root/".."/p.name)

    def test_policy(self):
        for cfg in [dict(rounds=300),dict(steps=True),dict(network=True),dict(roots=["/"])]:
            write(self.root/"policy.json",cfg)
            self.assertRaises(Stop,Workspace,self.root)

    def test_checkpoint(self):
        p = self.dir/"adapter"
        p.mkdir()
        write(p/"weights","a")
        prior = hashes(p)
        sealed(p,prior)
        write(p/"weights","b")
        self.assertRaises(Stop,sealed,p,prior)

    def test_pack(self):
        d = self.dir/"pack"
        d.mkdir()
        for name in PACK["files"]:
            write(d/name,"x")
        write(d/"manifest.json",PACK | dict(signature="00"))
        self.assertRaisesRegex(Stop,"manifest",verify,d)
        (d/"manifest.json").write_bytes(APPROVED.read_bytes())
        self.assertRaisesRegex(Stop,"integrity",verify,d)
        write(d/"bad.pkl","x")
        self.assertRaisesRegex(Stop,"extra",verify,d)

    def test_no_fallback(self):
        job = self.ws.create(OBJECTIVE,[self.ws.ingest(FIX/"orders.csv")],"train")
        self.assertRaisesRegex(Stop,"Import",self.ws.execute,job)
        self.assertEqual(self.ws.get(job)["state"],"Failed")
        self.assertRaises(Stop,self.ws.chat,job,"test",True)
        self.assertRaises(Stop,self.ws.execute,job)

    def test_recover_pause_and_cancel(self):
        key = self.ws.ingest(FIX/"handbook.txt")
        j = self.ws.create("Find records",[key],"auto")
        with self.ws.db:
            self.ws.transition(j,"Running","testing")
        self.ws.control(j,"pause")
        with self.ws.lock():
            self.assertEqual(self.ws.get(j)["state"],"Paused")
            self.ws.execute(j)
        self.assertEqual(self.ws.get(j)["state"],"Indexed")
        k = self.ws.create("Find records",[key],"auto")
        self.ws.control(k,"cancel")
        self.assertRaises(Stop,self.ws.execute,k)
        self.assertEqual(self.ws.get(k)["state"],"Cancelled")

    def test_low_disk(self):
        j = self.ws.create("Find records",[self.ws.ingest(FIX/"handbook.txt")],"auto")
        with patch("shutil.disk_usage") as usage:
            usage.return_value.free = 0
            self.assertRaisesRegex(Stop,"disk",self.ws.execute,j)

    def test_protocol(self):
        self.assertRaises(Stop,handle,self.ws,dict(method="state",version=2))
        self.assertRaises(Stop,handle,self.ws,dict(method="execute",version=1))
        with self.ws.lock():
            self.assertRaises(Stop,handle,self.ws,dict(method="recover",version=1))
            self.assertEqual(handle(self.ws,dict(method="state",version=1))["jobs"],[])
