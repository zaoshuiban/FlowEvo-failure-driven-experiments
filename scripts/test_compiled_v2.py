"""Zero-model tests: archived contract cases and real isolated output lifecycle."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo import compiled_v2 as v2
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest

OUT=ROOT/'runs/compiled_v2_reliability_20261207'
OLD=ROOT/'runs/wf_sb_2_1_preparation_20261207'
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
PUBLIC={'id':'local_fixture','instruction':'Write 7 to A1 of the output workbook.',
        'instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'local_fixture','input_sha256':'fixture'}
WRITE="from openpyxl import Workbook\nw=Workbook();w.active['A1']=7;w.save('/workspace/output.xlsx')\n"


def mock_response(script,kind='workflow',plan=None):
    return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,
        'tool_calls':[{'id':'fixture_call','type':'function','function':{'name':'deliver_workflow',
        'arguments':canonical({'kind':kind,'plan':plan or {'output_file':'/workspace/output.xlsx','verification':'A1=7'},'script':script})}}]}}],
        'usage':{'prompt_tokens':10,'completion_tokens':10}}


class Checks(unittest.TestCase):
    def test_01_archived_thirteen(self):
        rows=[]
        for p in sorted((OLD/'live/compiled').glob('*/*/episode/Controller_Events.json')):
            for e in json.loads(p.read_text()):
                if e['event']!='compile_parse_error':continue
                raw=json.loads((p.parent/f"response_{e['request']}.json").read_text())
                value=json.loads(raw['choices'][0]['message']['tool_calls'][0]['function']['arguments'])
                try:
                    out,changes=v2.normalize_delivery(value,e['request'])
                    self.assertEqual(out['script'],value['script']);self.assertTrue(changes)
                    status={'status':'ALIAS_ACCEPTED','changes':changes}
                except v2.DeliveryError as exc:
                    status={'status':'ACTIONABLE_REJECTION',**exc.detail}
                    self.assertIn(exc.detail['error_code'],('PROBE_ONLY_FIRST','OUTPUT_PATH_MISSING'))
                rows.append({'path':str(p.relative_to(ROOT)),'request':e['request'],'old_error':e['error'],**status})
        self.assertEqual(len(rows),13)
        self.assertEqual(sum(r['status']=='ALIAS_ACCEPTED' for r in rows),2)
        (OUT/'zero_api').mkdir(parents=True,exist_ok=True)
        (OUT/'zero_api/Archived_Contract_Replay.json').write_text(canonical(rows))

    def test_02_request_schema_and_bounds(self):
        first,b=v2.build_request(PUBLIC,[],0,0,0,200000,32000)
        later,_=v2.build_request(PUBLIC,[],1,1,0,190000,1234)
        self.assertEqual(first['tools'][0]['function']['parameters']['properties']['kind']['enum'],['probe','workflow'])
        p=later['tools'][0]['function']['parameters']
        self.assertEqual(p['properties']['kind']['enum'],['workflow'])
        self.assertEqual(p['properties']['plan']['required'],['output_file'])
        self.assertEqual(later['max_tokens'],1234)
        self.assertNotIn('skills_lib',canonical(first))
        self.assertEqual(first['model'],'deepseek-flash')
        self.assertEqual(first['thinking'],{'type':'disabled'})
        self.assertFalse(first['stream'])
        self.assertGreaterEqual(b['input_token_upper'],len(canonical(first).encode()))

    def test_03_ambiguous_or_unsafe_paths(self):
        for plan in ({'output_file':'/workspace/../output.xlsx'}, {'output_file':'/input/output.xlsx'},
                     {'output_file':'/workspace/history/old.xlsx'}, {'output_file':'/workspace/a.xlsx','output':'/workspace/b.xlsx'}, {}):
            with self.assertRaises(v2.DeliveryError):
                v2.normalize_delivery({'kind':'workflow','plan':plan,'script':WRITE},0)

    def scenario(self,name,scripts,kinds=None):
        folder=OUT/'zero_api'/name
        folder.mkdir(parents=True,exist_ok=False)
        source=folder/'public';source.mkdir()
        pool=DockerPool(IMAGE,OUT/'zero_api/slots',1)
        used=[]
        class Counted(v2.CompiledEpisode):
            def bash(self,command):
                dispatch=OUT/'zero_api/Dispatches.jsonl'
                prior=dispatch.read_text().splitlines() if dispatch.exists() else []
                if len(prior)>=20:raise RuntimeError('PREPARATION_LOCAL_LIMIT')
                with dispatch.open('a') as f:f.write(canonical({'scenario':name,'call':self.calls,'status':'DISPATCHED'})+'\n')
                return super().bash(command)
        def request(w,b,i):
            used.append(i)
            return mock_response(scripts[i],kinds[i] if kinds else 'workflow')
        with Counted(pool,source,folder/'container',skill_package=None,run_id=OUT.name,episode_id=name,arm='B_FIXTURE') as s:
            result=v2.run(PUBLIC,s,request,folder/'episode')
        self.assertLessEqual(len(used),4)
        return result,folder

    def test_04_stale_readonly_48527(self):
        result,folder=self.scenario('stale', [WRITE+'raise SystemExit(1)',"print('read only')","print('read only again')"])
        self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['artifact_failure']['reason'],'NO_FRESH_OUTPUT')
        receipts=[json.loads(p.read_text()) for p in sorted((folder/'container').glob('Fresh_Output_*.json'))]
        self.assertTrue(receipts[0]['fresh']);self.assertFalse(receipts[1]['fresh']);self.assertFalse(receipts[2]['fresh'])
        self.assertEqual(receipts[1]['previous_sha256'],receipts[0]['output_sha256'])

    def test_05_nonzero_516_46_never_submits(self):
        result,_=self.scenario('nonzero', [WRITE+'raise SystemExit(1)']*3)
        self.assertEqual(result['status'],'FAIL');self.assertEqual(result['reason'],'REPAIR_EXHAUSTED')
        self.assertTrue(Path(result['diagnostic_artifact_path']).is_file())
        self.assertTrue(result['diagnostic_artifact_not_officially_scored'])

    def test_06_preserved_copy_is_valid_repair_input(self):
        script="import os\nfrom openpyxl import load_workbook\nw=load_workbook(os.environ['WF_PREVIOUS_OUTPUT']);assert w.active['A1'].value==7;w.save(os.environ['WF_OUTPUT_PATH'])\n"
        result,_=self.scenario('repair_copy',[WRITE+'raise SystemExit(1)',script])
        self.assertEqual(result['status'],'LOCKED_UNSCORED');self.assertEqual(result['execution_decision'],'SUBMIT')
        self.assertTrue(result['fresh_output']);self.assertEqual(result['requests'],2)

    def test_07_probe_then_workflow(self):
        result,_=self.scenario('probe', ["print('read only fixture')",WRITE],['probe','workflow'])
        self.assertEqual(result['status'],'LOCKED_UNSCORED');self.assertEqual(result['probe_used'],1)
        self.assertEqual(result['requests'],2)


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    with patch('failure_evo.model_api.configured_api_key',side_effect=AssertionError('NO_API_IN_ACCEPTANCE')):
        result=unittest.TextTestRunner(verbosity=2).run(suite)
    rows=(OUT/'zero_api/Dispatches.jsonl').read_text().splitlines() if (OUT/'zero_api/Dispatches.jsonl').exists() else []
    (OUT/'zero_api/Acceptance.json').write_text(canonical({'passed':result.wasSuccessful(),'tests':result.testsRun,
        'failures':len(result.failures),'errors':len(result.errors),'model_requests':0,'local_dispatches':len(rows)}))
    raise SystemExit(not result.wasSuccessful())
