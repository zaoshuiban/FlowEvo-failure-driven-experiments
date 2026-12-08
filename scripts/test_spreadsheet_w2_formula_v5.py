"""Zero-model acceptance; real Worker receipts come from bounded diagnose once."""
import copy
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_spreadsheet_w2_formula_v5 as prep
import run_spreadsheet_w2_formula_v5 as run
from failure_evo import workflow_delivery_v5 as delivery
from failure_evo.workflow_skill_package import WorkflowSkillPackage,WorkflowActor,export_packages
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_validation_v5 import result_oracle,validate_candidate
from spreadsheet_w2_fixtures import read,save


class Checks(unittest.TestCase):
    def candidate(self):return read(prep.OUT/'archive/Diagnostic_L2_Adapter.json')
    def edit(self,c,fn):
        i,o=delivery.extract_interface(c);fn(o);c['l2_workflow'][i]=delivery.PREFIX+canonical(o);return c
    def test_v4_archive_preserved_and_v5_requires_example(self):
        c=read(prep.CANDIDATE)
        with self.assertRaises(delivery.DeliveryError) as caught:delivery.parse_delivery(canonical(c),delivery.FORMULA)
        self.assertTrue(caught.exception.details['errors'])
        a=self.candidate();self.assertEqual(c['code'].encode(),a['code'].encode())
        for k in c:
            if k!='l2_workflow':self.assertEqual(c[k],a[k])
        delivery.parse_delivery(canonical(a),delivery.FORMULA)
    def test_exact_kind_paths_and_complete_request(self):
        edits=[lambda o:o['example']['request'].pop('operation'),
            lambda o:o['example']['request'].update(output_path='/workspace/report.json'),
            lambda o:o['example'].update(diagnostic_output_path='/workspace/checked.xlsx'),
            lambda o:o.update(assertion_kinds=['equals']),
            lambda o:o['example']['request']['assertions'][0].update(kind='value'),
            lambda o:o['decline_handoff'].update(consecutive_decline_limit=3),
            lambda o:o['example']['request'].update(semantic_guard=False)]
        for fn in edits:
            with self.subTest(fn=fn),self.assertRaises(delivery.DeliveryError) as caught:
                delivery.parse_delivery(canonical(self.edit(self.candidate(),fn)),delivery.FORMULA)
            for error in caught.exception.details['errors']:
                self.assertTrue(error['expected_path'].startswith('/l2_workflow/'))
                self.assertIn('expected_rule',error)
    def test_duplicate_or_truncated_example_is_not_repaired(self):
        for bad in (None,{},'not a list'):
            c=self.candidate();c['l2_workflow']=bad
            with self.assertRaises(delivery.DeliveryError):delivery.parse_delivery(canonical(c),delivery.FORMULA)
        for bad in ['{"version":5,"version":5}', '{"version":']:
            c=self.candidate();i,_=delivery.extract_interface(c);c['l2_workflow'][i]=delivery.PREFIX+bad
            with self.assertRaises(delivery.DeliveryError):delivery.parse_delivery(canonical(c),delivery.FORMULA)
        c=self.candidate();i,_=delivery.extract_interface(c);c['l2_workflow'].append(c['l2_workflow'][i])
        with self.assertRaises(delivery.DeliveryError):delivery.parse_delivery(canonical(c),delivery.FORMULA)
    def test_v4_pointer_diagnostics_and_final_teacher_projection(self):
        c=self.candidate();del c['contract']['network'];_,audit=delivery.audit_delivery(canonical(c),delivery.FORMULA)
        self.assertTrue(any(e['expected_path']=='/contract/network' and e['actual_path_found']=='/contract/resources/network' for e in audit['errors']))
        wire=read(prep.OUT/'teacher_previews'/f'{delivery.FORMULA}.json');p=json.loads(wire['messages'][1]['content'])
        self.assertEqual(p['delivery_schema'],delivery.skeleton(delivery.FORMULA))
        self.assertIn('UNSUPPORTED_ARGUMENT',wire['messages'][0]['content'])
        self.assertIn('allowed_values',p['zz_final_delivery_rule'])
        self.assertEqual(p['v5_interface'],delivery.interface())
        prep.check_boundary(wire);prep.capacity(wire)
        revised=prep.revision_wire(wire,canonical(c),delivery.error_feedback(delivery.DeliveryError('STATIC_VALIDATION_FAILED',**audit)))
        q=json.loads(revised['messages'][1]['content'])
        self.assertEqual(q['zz_final_delivery_rule'],delivery.closed_schema_instruction(delivery.FORMULA))
        self.assertIn('/contract/network',q['revision']['public_validation_feedback']['errors'][0]['expected_path'])
        for src in p['source_materials']:self.assertNotIn(src['task']['id'],('409-45','53167'))
        self.assertEqual(len(p['prior_archive_public_diagnostic']['records']),18)
    def test_unknown_kind_oracle_requires_complete_actionable_issue(self):
        fixture=prep.OUT/'fixtures'/delivery.FORMULA/'unsupported_argument_actionability/base'
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);shutil.copyfile(fixture/'input.xlsx',out/'input.xlsx')
            result={'status':'DECLINE','committed':False,'task_complete_claim':False,'issues':[
                {'code':'UNSUPPORTED_ARGUMENT','path':'/assertions/0/kind','actual_value':'unsupported_kind_v5','allowed_values':delivery.KINDS}]}
            self.assertEqual(result_oracle('unsupported_argument_actionability',result,out,fixture,{}),[])
            for mutant in [dict(result,issues=[]),dict(result,status='OK'),dict(result,committed=True)]:
                self.assertTrue(result_oracle('unsupported_argument_actionability',mutant,out,fixture,{}))
            result['issues'][0]['allowed_values']=['equals']
            self.assertIn('UNSUPPORTED_KIND_ACTIONABLE_ENUM_MISSING',result_oracle('unsupported_argument_actionability',result,out,fixture,{}))
    def test_datetime_oracle_preserves_exact_value_and_json_boundary(self):
        import datetime
        # Test a positive oracle against a real typed workbook without running
        # a model or claiming this host fixture is a learned implementation.
        import openpyxl
        fixture=prep.OUT/'fixtures'/delivery.FORMULA/'datetime_cell_serialization/base'
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);shutil.copyfile(fixture/'input.xlsx',out/'input.xlsx')
            w=openpyxl.load_workbook(fixture/'input.xlsx');w['Data']['D2']=datetime.datetime(2024,2,29,13,14,15);w.save(out/'checked.xlsx');w.close()
            result={'status':'OK','task_complete_claim':False,'cache_values':[{'sheet':'Data','cell':c,'value':'2024-02-29T13:14:15'} for c in ('A2','D2')]}
            spec={'expected_datetime':'2024-02-29T13:14:15'}
            # Typed synthetic workbook has intentionally constant D2: semantic
            # return must pass while the independent formula-preservation gate rejects it.
            self.assertEqual(result_oracle('datetime_cell_serialization',result,out,fixture,spec),['FORMULA_CHANGED_D2'])
            result['cache_values'][0]['value']=None
            self.assertIn('DATETIME_RETURN:A2',result_oracle('datetime_cell_serialization',result,out,fixture,spec))
            result['cache_values'][0]['value']=datetime.datetime(2024,2,29)
            with self.assertRaises(TypeError):json.dumps(result)
    def test_actual_four_worker_negative_controls_and_legal_example(self):
        rows=read(prep.OUT/'zero_api/archive_interface/V5_Validation.json');self.assertEqual(len(rows),4)
        self.assertTrue(rows[0]['oracle']['passed'])
        self.assertEqual(rows[0]['request'],delivery.interface()['example']['request'])
        self.assertEqual(rows[0]['invocation_path'],'production /skills/invoke.py')
        self.assertEqual([r['guard'] for r in rows[1:3]],[True,False])
        for r in rows[1:3]:
            self.assertFalse(r['oracle']['passed']);self.assertIn('UNSUPPORTED_KIND_ACTIONABLE_ENUM_MISSING',r['oracle']['errors'])
        self.assertFalse(rows[3]['oracle']['passed']);self.assertEqual(rows[3]['invocation_path'],'production /skills/invoke.py')
        self.assertIn('datetime is not JSON serializable',read(rows[3]['receipt'])['stderr'])
        for r in rows:
            receipt=read(r['receipt']);self.assertEqual(receipt['seconds_limit'],120)
            self.assertEqual(receipt['network'],'none');self.assertEqual(receipt['image'],prep.IMAGE)
            self.assertEqual(r['source_sha256'],hashlib.sha256(read(prep.CANDIDATE)['code'].encode()).hexdigest())
    def test_old_matrix_sources_not_replaced(self):
        for section in ('fixtures','source_checks'):
            old=read(prep.OLD/section/'Matrix.json');self.assertEqual(old,read(prep.OUT/section/'Matrix.json'))
            for s in old['specifications']:
                for f in ('input.xlsx','Request.json'):
                    self.assertEqual(digest(prep.OLD/section/s['fixture']/f),digest(prep.OUT/section/s['fixture']/f))
    def test_real_actor_catalog_scope_and_l2_handoff_no_free_rounds(self):
        c=self.candidate();pkg=WorkflowSkillPackage(c,prep.OUT.name)
        task={'id':'PUBLIC_FIXTURE','instruction':'Verify workbook','instruction_type':'Cell-Level Manipulation',
              'answer_position':'D2','group_id':'fixture','input_sha256':'0'*64}
        b,_=WorkflowActor([]).build_request(task,[],{'files':[]})
        r,bound=WorkflowActor([pkg]).build_request(task,[],{'files':[]})
        self.assertNotIn(delivery.FORMULA,canonical(b));self.assertIn(delivery.FORMULA,canonical(r))
        self.assertEqual(b['model'],r['model']);self.assertEqual(b['max_tokens'],r['max_tokens'])
        self.assertEqual(b['tools'],r['tools']);self.assertLessEqual(bound['input_token_upper'],96000)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'package';export_packages([pkg],root)
            self.assertEqual(read(root/delivery.FORMULA/'L2.json'),c['l2_workflow'])
            _,manual=delivery.extract_interface(c)
            self.assertEqual(manual['decline_handoff']['consecutive_decline_limit'],2)
            self.assertEqual(manual['decline_handoff']['extra_requests'],0)
    def test_paid_entry_bindings_limits_and_fail_closed_auth(self):
        self.assertIs(run.validate.__globals__['validate_candidate'],validate_candidate)
        self.assertIs(run.validate.__globals__['parse_delivery'],delivery.parse_delivery)
        self.assertEqual(run.Runtime._send.__globals__['LIMITS'],run.teacher_sse_transport.LIMITS)
        with patch.object(run.teacher_sse_transport,'_post',side_effect=AssertionError('NO_HTTP')):
            with self.assertRaises(ValueError):run.teacher_sse_transport.validated_limits({'max_response_bytes':4194304})
        with self.assertRaises(ValueError):run.engine()['gate'](None,'package')
        with tempfile.TemporaryDirectory() as tmp:
            auth=Path(tmp)/'auth.json';save(auth,{'approved':False})
            def fixture_read(path):
                return {'sha256':'0'*64} if Path(path).name=='Freeze.json' else read(path)
            with patch.dict(run.Runtime.__init__.__globals__,{'verify':lambda:None,'read':fixture_read}),self.assertRaises(PermissionError):run.Runtime(str(auth))
        p=read(prep.OUT/'Protocol.json');self.assertEqual((p['teacher_max'],p['gate_episodes_max'],p['local_probe_total_max']),(2,48,42))
        self.assertLess(p['total_worst_upper_usd'],p['usd_cap'])
    def test_old_records_unchanged(self):self.assertTrue(prep.old_unchanged())
    def test_audit_reads_raw_stderr_not_receipt_metadata(self):
        rows=read(prep.OUT/'audit/Two_Task_Trajectories.json')
        r=next(x for x in rows if x['task_id']=='53167' and x['group']=='single_formula_recalc_public_checks')
        self.assertEqual(r['datetime_serialization_failures'],6)
        self.assertEqual(r['invoker_command_count'],8)
        refs=read(prep.OUT/'audit/Evidence_Hashes.json')
        for receipt in r['receipts']:
            if 'Object of type datetime is not JSON serializable' in receipt['stderr']:
                self.assertEqual(digest(ROOT/receipt['stderr_reference']),refs[receipt['stderr_reference']])


if __name__=='__main__':
    log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    (prep.OUT/'zero_api/Tests.log').write_text(log.getvalue())
    save(prep.OUT/'zero_api/Acceptance.json',{'status':'PASS' if r.wasSuccessful() else 'FAIL','tests':r.testsRun,
        'model_requests':0,'real_model_requests':0,'worker_calls':len(read(prep.OUT/'zero_api/Worker_Dispatches.json')),
        'worker_scope':'Archive interface diagnostics, not learned v5 qualification',
        'old_records_unchanged':prep.old_unchanged(),'new_candidate_qualified':False,
        'actual_actor_handoff_compliance':'NOT_EVALUATED_NO_ACTOR_REQUESTS'})
    print(log.getvalue());sys.exit(0 if r.wasSuccessful() else 1)
