"""Integration boundaries for feature-gated Foresight preview (no external calls)."""
import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask

from forecast_preview import install, home_html, ROOT, HEAD, MAX_BODY, _fixture
from forecast_preview.vendor.foresight_forecast import digest

ISSUE='2027-01-01T20:00:00Z'
DEADLINE='2027-01-03T00:00:00Z'


def spec(evidence=None,groups=None):
    return {'cohort_id':'test','mode':'prospective','questions':[{'id':'one','question':'Will event occur?', 'yes_rule':'Explicit yes', 'no_rule':'Explicit no', 'deadline':DEADLINE,'resolution_source':'Official register','prior':.5,'evidence':evidence or [],'groups':groups or []}]}


def source(key='s1',known=ISSUE):
    return {'id':key,'kind':'source','origin':'canonical:'+key,'reference':'fixture:'+key,'text':'A complete evidence observation.','published_at':ISSUE,'known_at':known}


def group(id='g1',ids=None,lr=4):
    return {'id':id,'source_ids':ids or ['s1'],'basis':'Explicit declared group assumption','likelihood_ratio':lr}


class ForecastPreviewTest(unittest.TestCase):
    def make(self, flag):
        app=Flask(__name__)
        with patch.dict(os.environ,{'VERITAS_FORESIGHT_PREVIEW':flag}):
            install(app)
        return app.test_client()

    def setUp(self):
        self.client=self.make('1')

    def post(self,path,payload,clock=ISSUE,**kwargs):
        with patch('forecast_preview._clock',return_value=clock):
            return self.client.post('/foresight/api/'+path,json=payload,**kwargs)

    def frozen(self):
        r=self.post('freeze',{'spec':spec([source()],[group()])})
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json['view']['questions'][0]['forecast']['forecast_probability'],.8)
        return r.json

    def test_feature_disabled(self):
        c=self.make('0')
        self.assertEqual(c.get('/foresight').status_code,404)
        self.assertEqual(c.get('/foresight/api/version').status_code,404)

    def test_page_and_home_injection(self):
        p=self.client.get('/foresight')
        self.assertEqual(p.status_code,200)
        self.assertIn(b'Foresight',p.data)
        self.assertIn('no-store',p.headers['Cache-Control'])
        self.assertIn("script-src 'self'",p.headers['Content-Security-Policy'])
        index=Path('index.html').read_text()
        injected=home_html(index,'v30.8')
        self.assertIn('foresight-transfer',injected)
        self.assertEqual(injected.count('<!-- INPUT PANEL -->'),1)
        self.assertNotIn('foresight-transfer',index)
        with self.client.get('/foresight/assets/preview.js') as js:
            self.assertEqual(js.status_code,200)
        p.close()

    def test_demo_fixed_and_read_only(self):
        r=self.client.get('/foresight/api/demo').json
        self.assertEqual(r['view']['mode'],'synthetic')
        self.assertAlmostEqual(r['report']['paired_first_brier'],.2425)
        self.assertEqual(self.post('score',{**r['bundle'],'resolutions':[]}).status_code,400)

    def test_server_timestamp_and_explicit_estimates(self):
        r=self.frozen()
        self.assertEqual(r['view']['last_issued_at'],ISSUE)
        self.assertFalse(r['view']['external_timestamp_verified'])
        self.assertFalse(r['view']['production_authority'])
        self.assertEqual(r['bundle']['snapshot']['sha256'],digest(r['bundle']['snapshot']['payload']))
        p=spec();p['mode']='synthetic'
        self.assertEqual(self.post('freeze',{'spec':p}).status_code,400)
        p=spec([source(known='2027-01-02T00:00:00Z')],[group()])
        self.assertEqual(self.post('freeze',{'spec':p}).status_code,400)

    def test_revision_and_original_immutable(self):
        r=self.frozen()
        b=r['bundle']
        old=json.dumps(b,sort_keys=True)
        s=source('s2','2027-01-01T20:10:00Z')
        patch_={'question_id':'one','new_evidence':[s],'source_revisions':[], 'outcome_status':'UNRESOLVED','reason':'new material contrary evidence','groups':[group(),group('g2',['s2'],.1)]}
        rev=self.post('revise',{**b,'patch':patch_},'2027-01-01T20:11:00Z')
        self.assertEqual(rev.status_code,200,rev.json)
        n=rev.json
        self.assertEqual(json.dumps(b,sort_keys=True),old)
        self.assertEqual(n['bundle']['snapshot'],b['snapshot'])
        self.assertAlmostEqual(n['view']['questions'][0]['forecast']['forecast_probability'],2/7)
        self.assertEqual(len(n['view']['questions'][0]['versions']),2)
        self.assertEqual(self.post('inspect',{**n['bundle'],'expected_head':b['expected_head']}).status_code,400)
        self.assertEqual(self.post('revise',{**b,'patch':patch_},DEADLINE).status_code,400)
        score=self.post('score',{**n['bundle'],'resolutions':[{'id':'one','outcome':'NO','known_at':'2027-01-03T01:00:00Z','reference':'fixture:outcome','basis':'explicit no','first_conclusive_at':'2027-01-03T00:00:00Z'}]},'2027-01-03T02:00:00Z')
        self.assertEqual(score.status_code,200,score.json)
        self.assertAlmostEqual(score.json['report']['paired_first_brier'],.64)
        self.assertAlmostEqual(score.json['report']['paired_last_brier'],4/49)

    def test_anchor_tamper(self):
        b=self.frozen()['bundle']
        b['snapshot']['payload']['spec']['questions'][0]['question']='changed'
        self.assertEqual(self.post('inspect',b).status_code,400)

    def test_diagnostic_no_probability_conversion(self):
        response={'article_text':'Exact source','analysis_scope':{'truncated':False,'analyzed_words':2,'input_words':2},'entropy':.15,'context_completeness':{'score':0},'triggered_count':0}
        good=self.post('diagnostic',{'response':response,'text':'Exact source','version':'v30.8'})
        self.assertEqual(good.status_code,200,good.json)
        self.assertIsNone(good.json['probability_impact'])
        self.assertEqual(good.json['diagnostic']['response_sha256'],digest(response))
        self.assertEqual(self.post('diagnostic',{'response':response,'text':'Different source','version':'v30.8'}).status_code,400)

    def test_joint_proposal_exact_spans_no_truth_or_probability(self):
        article = "Минулого тижня зустріч відбулася. Якщо умови виконано, зустріч відбудеться 7 січня. The agency may not publish by 2027-01-08. The rate was 16.5%."
        response = {'article_text':article,'analysis_scope':{'truncated':False,'analyzed_words':24,'input_words':24},'entropy':.15,'context_completeness':{'score':0},'triggered_count':0}
        r=self.post('propose',{'response':response,'text':article,'version':'v30.9'})
        self.assertEqual(r.status_code,200,r.json)
        got=r.json
        self.assertTrue(got['candidate_only'])
        self.assertFalse(got['production_authority'])
        self.assertIsNone(got['probability_impact'])
        self.assertEqual(len(got['candidates']),2,got)
        self.assertEqual(got['candidates'][0]['date_mentions'],['7 січня'])
        self.assertEqual(got['candidates'][1]['date_mentions'],['2027-01-08'])
        for c in got['candidates']:
            self.assertEqual(article[c['start']:c['end']],c['quote'])
            self.assertEqual(c['status'],'UNREVIEWED')
            self.assertNotIn('probability',c)
        self.assertIn('Якщо',got['candidates'][0]['quote'])
        self.assertIn('may not',got['candidates'][1]['quote'])
        self.assertEqual(got['diagnostic']['response_sha256'],digest(response))
        self.assertEqual(self.post('propose',{'response':response,'text':'changed','version':'v30.9'}).status_code,400)
        response['analysis_scope']['truncated']=True
        self.assertEqual(self.post('propose',{'response':response,'text':article,'version':'v30.9'}).status_code,400)
        self.assertEqual(self.make('0').post('/foresight/api/propose',json={}).status_code,404)

    def test_joint_no_candidates_and_bounded(self):
        for phrase,count in [('Observed yesterday. The rate was 16.5%.',0),('Will it happen? '*30,8)]:
            response={'article_text':phrase,'analysis_scope':{'truncated':False,'analyzed_words':1,'input_words':1},'entropy':.9,'context_completeness':{'score':.7},'triggered_count':3}
            r=self.post('propose',{'response':response,'text':phrase,'version':'v30.9'})
            self.assertEqual(r.status_code,200,r.json)
            self.assertEqual(len(r.json['candidates']),count)
            self.assertEqual(r.json['diagnostic']['status'],'advisory')
            self.assertIsNone(r.json['probability_impact'])
            self.assertFalse(r.json['external_verification'])

    def test_joint_freeze_review_binds_exact_diagnostic(self):
        article='The event will occur.'
        response={'article_text':article,'analysis_scope':{'truncated':False,'analyzed_words':4,'input_words':4},'entropy':.15,'context_completeness':{'score':0},'triggered_count':0}
        raw=json.dumps(response)
        obs=self.post('propose',{'response_json':raw,'text':article,'version':'v30.9'}).json['diagnostic']
        s=source();s['text']=article;s['veritas']=obs
        payload={'spec':spec([s],[group()]),'joint_review':{'confirmed':False,'response_json':raw,'version':'v30.9'}}
        self.assertEqual(self.post('freeze',payload).status_code,400)
        payload['joint_review']['confirmed']=True
        self.assertEqual(self.post('freeze',payload).status_code,200)
        s['veritas']['entropy']=.2
        self.assertEqual(self.post('freeze',payload).status_code,400)

    def test_wire_preserves_numeric_types_and_exact_anchor(self):
        r=self.post('freeze',{'spec':spec([source()],[group(lr=4.0)])}).json
        wire=r['bundle_json']
        self.assertIn('"likelihood_ratio":4.0',wire)
        b={'bundle_json':wire,'expected_base':r['view']['base'],'expected_head':r['view']['head']}
        self.assertEqual(self.post('inspect',b).status_code,200)
        # JS JSON.stringify transforms 4.0 to 4: reject that mutation.
        self.assertEqual(self.post('inspect',{**b,'bundle_json':wire.replace('"likelihood_ratio":4.0','"likelihood_ratio":4')}).status_code,400)
        raw='{"analysis_scope":{"truncated":false,"input_words":2,"analyzed_words":2},"article_text":"Exact source","entropy":0.15,"context_completeness":{"score":0.0},"triggered_count":0}'
        got=self.post('diagnostic',{'response_json':raw,'text':'Exact source','version':'v30.8'}).json
        self.assertEqual(got['diagnostic']['response_sha256'],digest(json.loads(raw)))

    def test_report_and_synthetic_sensor(self):
        r=self.client.get('/foresight/api/sensor-report').json
        self.assertEqual(r['noaa']['sha256'],digest(r['noaa']['payload']))
        self.assertEqual(r['noaa']['payload']['test_issues'],1461)
        c=self.post('assess',{'use_demo':True})
        self.assertEqual(c.status_code,200,c.json)
        self.assertTrue(c.json['candidate']['candidate_only'])
        self.assertEqual(c.json['sha256'],digest(c.json['candidate']))
        dataset=_fixture('forecast_sensor_demo.json');dataset['cases']*=3
        self.assertEqual(self.post('assess',{'dataset':dataset,'case_id':'a'}).status_code,400)

    def test_limits_and_cross_origin(self):
        c=self.client
        self.assertEqual(c.post('/foresight/api/freeze',data=b'x'*(MAX_BODY+1),content_type='application/json').status_code,413)
        self.assertEqual(c.post('/foresight/api/freeze',data='{}',content_type='text/plain').status_code,415)
        self.assertEqual(c.post('/foresight/api/freeze',data='{"spec":1,"spec":2}',content_type='application/json').status_code,400)
        self.assertEqual(self.post('freeze',{'spec':spec()},headers={'Origin':'https://elsewhere.test'}).status_code,403)
        self.assertEqual(self.post('freeze',{'spec':spec()},headers={'Origin':'http://localhost'}).status_code,200)

    def test_upstream_pin_and_hash(self):
        manifest=json.loads((ROOT/'vendor'/'provenance.json').read_text())
        self.assertEqual(manifest['ref'],HEAD)
        for f,hashes in manifest['files'].items():
            self.assertEqual(hashlib.sha256((ROOT/'vendor'/f).read_bytes()).hexdigest(),hashes['vendored_sha256'])


if __name__=='__main__':
    unittest.main()
