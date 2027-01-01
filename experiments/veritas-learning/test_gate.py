import copy, json, tempfile, unittest
from pathlib import Path
from gate import decide, validate

HERE=Path(__file__).parent

class GateTests(unittest.TestCase):
    def setUp(self):
        self.cases,self.digest=validate(HERE/"ledger-v1.json")
        # Use stored actual historical replay; negative controls alter results
        # only to test gate decisions, never to claim real detector experiments.
        report=json.loads((HERE/"replay-v1.json").read_text())
        self.base=report["baseline_results"]
        self.good=report["candidate_results"]
    def test_historical_repair(self):
        status,improved,failures=decide(self.cases,self.base,self.good)
        self.assertEqual((status,improved,failures),("ELIGIBLE_FOR_REVIEW",["attributed-uk"],[]))
    def test_identity(self):
        self.assertEqual(decide(self.cases,self.good,self.good)[0],"NO_IMPROVEMENT")
    def test_global_silencing(self):
        bad=copy.deepcopy(self.good)
        for x in bad.values():
            if x["dimensions"]:
                x.update(dimensions=[],score=0,verdict="КОНТЕКСТ_ПРИСУТНІЙ")
        self.assertEqual(decide(self.cases,self.base,bad)[0],"HOLD")
    def test_missing_case(self):
        bad=copy.deepcopy(self.good);bad.pop("strong-uk")
        self.assertEqual(decide(self.cases,self.base,bad)[0],"UNKNOWN")
    def test_entropy_change(self):
        bad=copy.deepcopy(self.good);bad["strong-uk"]["entropy"]=0
        self.assertEqual(decide(self.cases,self.base,bad)[0],"HOLD")
    def test_dropped_case(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.json"
            p.write_text(json.dumps({"schema":1,"cases":self.cases[:-1]}))
            with self.assertRaises(ValueError):validate(p,HERE/"ledger-v1.json")
    def test_changed_label(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.json"; altered=copy.deepcopy(self.cases)
            altered[0]["expected_dimensions"]=[]
            p.write_text(json.dumps({"schema":1,"cases":altered}))
            with self.assertRaises(ValueError):validate(p,HERE/"ledger-v1.json")
    def test_wrong_input_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.json"; altered=copy.deepcopy(self.cases)
            altered[0]["text"]+="."
            p.write_text(json.dumps({"schema":1,"cases":altered}))
            with self.assertRaises(ValueError):validate(p)
    def test_append_case(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.json"; new=copy.deepcopy(self.cases[0]);new["id"]="new-review"
            p.write_text(json.dumps({"schema":1,"cases":self.cases+[new]}))
            self.assertEqual(len(validate(p,HERE/"ledger-v1.json")[0]),len(self.cases)+1)

if __name__=="__main__":unittest.main()
