import subprocess,tempfile,unittest
from pathlib import Path
from gate import validate_changes,suite_preserved

class InheritanceGuardTests(unittest.TestCase):
    def test_rename_cannot_disguise_removal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def git(*args):
                return subprocess.check_output(["git","-C",d,*args],text=True).strip()
            git("init","-q");git("config","user.name","Test");git("config","user.email","test@example.invalid")
            git("config","diff.renames","true")
            (root/"test_inherited.py").write_text("# inherited\n")
            git("add",".");git("commit","-qm","baseline");base=git("rev-parse","HEAD")
            git("mv","test_inherited.py","test_renamed.py")
            git("commit","-qm","rename");candidate=git("rev-parse","HEAD")
            # With the prior diff mode this could incorrectly look like an addition.
            self.assertEqual(git("diff","--name-only",base,candidate),"test_renamed.py")
            with self.assertRaisesRegex(ValueError,"inherited tests"):
                validate_changes(root,base,candidate)
    def test_same_count_not_identity_and_status(self):
        def suite(mapping):
            return {"count":len(mapping),"passed":True,"tests":mapping}
        prior=suite({"a":"ok","b":"skipped:fixture unavailable"})
        self.assertFalse(suite_preserved(prior,suite({"c":"ok","b":"skipped:fixture unavailable"})))
        self.assertFalse(suite_preserved(prior,suite({"a":"skipped:fixture unavailable","b":"ok"})))
        self.assertTrue(suite_preserved(prior,suite({"a":"ok","b":"skipped:fixture unavailable","c":"ok"})))

if __name__=="__main__":unittest.main()
