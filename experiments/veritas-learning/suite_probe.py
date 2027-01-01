"""Trusted structured unittest runner for a pinned project checkout."""
import json, os, sys, unittest
from pathlib import Path

class Recorded(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.outcomes={}
        self.started=set()
        self.duplicate=False
    def startTest(self,test):
        if test.id() in self.started:
            self.duplicate=True
        self.started.add(test.id())
        super().startTest(test)
    def addSuccess(self,test):
        self.outcomes[test.id()]="ok"
        super().addSuccess(test)
    def addSkip(self,test,reason):
        self.outcomes[test.id()]="skipped:"+reason
        super().addSkip(test,reason)
    def addExpectedFailure(self,test,err):
        self.outcomes[test.id()]="expected-failure"
        super().addExpectedFailure(test,err)

if __name__=="__main__":
    root,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
    os.chdir(root)
    sys.path.insert(0,str(root))
    os.environ["REQUEST_LOG"]="0"
    tests=unittest.defaultTestLoader.discover(str(root),pattern="test_*.py",top_level_dir=str(root))
    result=unittest.TextTestRunner(resultclass=Recorded,verbosity=0).run(tests)
    passed=(result.wasSuccessful() and not result.duplicate and len(result.started)==result.testsRun
            and set(result.outcomes)==result.started and result.testsRun>0)
    out.write_text(json.dumps({"count":result.testsRun,"passed":passed,"tests":result.outcomes,
                               "skipped":sorted(k for k,v in result.outcomes.items() if v.startswith("skipped:"))},
                              ensure_ascii=False,sort_keys=True,indent=2)+"\n")
