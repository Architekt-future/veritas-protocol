import hashlib
import json
import os
import unittest
from unittest.mock import patch
import write as w

class TestWriter(unittest.TestCase):
    def test_scoped_verified_connection(self):
        dsn=f'postgresql://{w.ROLE}.{w.PROJECT}:testing@{w.HOST}:5432/postgres?sslmode=verify-full&sslrootcert={w.CA}'
        with patch.dict(os.environ, {'PGHOSTADDR':'ignore','ANTHROPIC_API_KEY':'ignore',
                                     'EXPERIMENT_LOG_DSN':dsn}):
            env=w.connection(dsn)
            self.assertEqual(env['PGSSLMODE'],'verify-full')
            self.assertEqual(env['PGGSSENCMODE'],'disable')
            self.assertEqual(env['PGSSLROOTCERT'],str(w.SUPABASE_CA))
            self.assertNotIn('ANTHROPIC_API_KEY',env)
            self.assertNotIn('EXPERIMENT_LOG_DSN',env)
            self.assertNotIn('PGHOSTADDR',env)
        for bad in (dsn.replace(w.ROLE,'postgres'),dsn.replace(w.HOST,'example.com'),
                    dsn.replace('verify-full','require'),dsn.replace(w.CA,'/tmp/other')):
            with self.assertRaises(ValueError):
                w.connection(bad)

    def test_pinned_public_supabase_certificate(self):
        data=w.SUPABASE_CA.read_text(encoding="ascii").encode("ascii")
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "700723581420dd1ac98fd7e9ac529f0ef210eadcaf87fc868a3ad7d114c2f3b7")

    def test_run_metadata_and_cost(self):
        with patch.dict(os.environ,{'GITHUB_REPOSITORY':w.REPO,'GITHUB_SHA':'e'*40,'GITHUB_RUN_ID':'1234'}):
            value=json.loads(w.record('direct',None,'success',{'api_usd':.07,'gates_passed':False}))
            self.assertEqual(value['run_id'],1234)
            self.assertEqual(value['api_usd'],.07)
            self.assertFalse(value['summary']['gates_passed'])
            with self.assertRaises(ValueError):
                w.record('direct',None,'success',{'api_usd':-1})

if __name__=='__main__':
    unittest.main()
