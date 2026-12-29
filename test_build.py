from build import compile_feed, patch, ROOT
import base64, hashlib, json, struct
from pathlib import Path
import tempfile
import unittest


class BuildTest(unittest.TestCase):
    def compile(self, rows, version=1):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.csv"
            path.write_text("number,category,source\n" + rows, encoding="utf8")
            return compile_feed(path, version)

    def test_order(self):
        a, b = "95001234,service95,test\n", "075582345608,trusted,test\n"
        self.assertEqual(self.compile(a + b), self.compile(b + a))
        self.assertNotEqual(self.compile(a), self.compile(a, 2))
        self.assertNotIn("test", str(self.compile(a)))
        self.assertEqual(self.compile("")["entries"], [])

    def test_change_set(self):
        a=self.compile("95001,service95,x\n95002,service95,x")
        b=self.compile("95002,trusted,x\n95003,service95,x",2)
        delta=patch(a,b)
        self.assertEqual(delta["delete"], ["95001"])
        self.assertEqual(delta["put"], b["entries"])
        self.assertEqual(delta["base"], a["sha256"])
        self.assertEqual(delta["sha256"], b["sha256"])

    def test_releases(self):
        def load(name):
            return json.loads((ROOT / name).read_text("utf8"))
        if (ROOT / "delta.json").exists():
            d=load("delta.json")
            self.assertEqual(d["sha256"],load("latest.json")["sha256"])
            self.assertEqual(d["version"],load("latest.json")["version"])
        geo=load("regions.json")
        data=base64.b64decode(geo["index"],validate=True)
        self.assertEqual(geo["sha256"],hashlib.sha256(("\n".join(geo["cities"])+"\n").encode()+data).hexdigest())
        previous=0
        for prefix,city in struct.iter_unpack(">IH",data):
            self.assertGreater(prefix,previous)
            self.assertLess(city,len(geo["cities"]))
            previous=prefix
        sms=load("sms.json")
        self.assertEqual(sms["sms"],1)
        self.assertGreater(sms["version"],0)
        self.assertLessEqual(len(sms["rules"]),200)
        for row in sms["rules"]:
            self.assertTrue(2<=len(set(row))<=6 and len("+".join(row))<=128)
            for term in row:
                self.assertTrue(2<=len(term.strip())<=32 and "+" not in term)

    def test_reject(self):
        for rows in ("95001,mobile,test", "95001,service95,", "95001,trusted,x\n95001,service95,x",
                     "950012**,service95,x", "09512345678,landline,x\n9512345678,service95,x"):
            with self.assertRaises(ValueError):
                self.compile(rows)

