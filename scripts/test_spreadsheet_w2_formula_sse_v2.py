"""Narrow zero-API binding/repackage acceptance; no fixture math reruns."""
import copy,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_spreadsheet_w2_formula_sse_v2 as prep
import run_spreadsheet_w2_formula_sse_v2 as run
from failure_evo import teacher_sse_transport_v2 as sse
from failure_evo import deadline_transport as nonstream
from spreadsheet_w2_fixtures import read,save

class Checks(unittest.TestCase):
    def test_assets_wire_cases_and_Gate_unchanged(self):
        identity=read(prep.OUT/'Repackage_Identity.json')
        for name,sha in identity['unchanged_copied_assets'].items():
            self.assertEqual(prep.digest(prep.OUT/name),sha);self.assertEqual(prep.digest(prep.OLD/name),sha)
        old=read(prep.OLD/'Protocol.json');new=read(prep.OUT/'Protocol.json')
        allowed={'run_id','predecessor_protocol_sha256','teacher_transport','teacher_transport_limits','stage','historical_unknown_reserves_usd','old_unknown_reserve','authorization'}
        self.assertEqual({k:v for k,v in old.items() if k not in allowed},{k:v for k,v in new.items() if k not in allowed})
    def test_actual_entry_dispatches_teacher_v2_actor_original(self):
        with patch.object(sse,'post_with_deadline',return_value='teacher') as t,patch.object(nonstream,'post_with_deadline',return_value='actor') as a:
            self.assertEqual(run.routed_post({'stream':True},'LOCAL',limits=sse.LIMITS),'teacher')
            self.assertEqual(t.call_args.kwargs['limits'],sse.LIMITS)
            self.assertEqual(run.routed_post({'stream':False},'LOCAL',limits=sse.LIMITS),'actor')
            self.assertEqual(a.call_args.kwargs['limits'],nonstream.LIMITS)
        self.assertIs(run.Runtime._send.__globals__['post_with_deadline'],run.routed_post)
        self.assertEqual(run.Runtime._send.__globals__['LIMITS'],sse.LIMITS)
    def test_legacy_limit_rejected_before_HTTP(self):
        with patch.object(sse,'_post',side_effect=AssertionError('NO_HTTP')):
            with self.assertRaisesRegex(ValueError,'AMBIGUOUS_LEGACY_LIMIT'):
                run.routed_post({'stream':True,'stream_options':{'include_usage':True}},'LOCAL',limits=nonstream.LIMITS)
    def test_config_limits_and_no_binding(self):
        p=read(prep.OUT/'Protocol.json');self.assertEqual((p['teacher_max'],p['usd_cap'],p['gate_episodes_max']),(2,12,100))
        self.assertEqual(p['teacher_transport_limits'],sse.LIMITS);self.assertEqual(sse.LIMITS['total_seconds'],600)
        wire=read(prep.OUT/'teacher_previews/formula_recalc_public_checks.json');prep.capacity(wire);prep.check_boundary(wire)
        self.assertEqual((wire['reasoning_effort'],wire['max_tokens']),('high',32768))
        class RT:teacher_records=[]
        with self.assertRaises(ValueError):run.teacher(RT(),'explicit_binding_layout_guard','invalid',wire)
    def test_old_unknown_reserve_and_hash_preserved(self):
        from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
        state,_=UsageUpperBudget._state([json.loads(x) for x in (prep.OLD/'live/budget.jsonl').read_text().splitlines()])
        request=state['teacher/formula_recalc_public_checks/learn_0']
        self.assertEqual(request['status'],'unknown');self.assertEqual(request['cost_upper_microusd'],514704)
        self.assertEqual(prep.digest(prep.OLD/'live/budget.jsonl'),read(prep.OUT/'Repackage_Identity.json')['old_ledger_sha256'])

if __name__=='__main__':
    text=io.StringIO();result=unittest.TextTestRunner(stream=text,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    folder=prep.OUT/'zero_api';folder.mkdir(exist_ok=True);(folder/'Tests.log').write_text(text.getvalue())
    save(folder/'Acceptance.json',{'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,
        'model_requests':0,'real_model_requests':0,'worker_calls':0,'full_transport_acceptance_reused':str(prep.TRANSPORT_ACCEPTANCE.relative_to(ROOT)),
        'raw_limit':33554432,'decoded_limit':4194304,'total_seconds':600,'legacy_max_response_bytes_rejected':True})
    print(text.getvalue());sys.exit(0 if result.wasSuccessful() else 1)
