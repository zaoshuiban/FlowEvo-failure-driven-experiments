"""Zero API/Worker acceptance for a single proven-unsent request mapping."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import continue_absorption_not_sent as c
import absorption_transfer_runtime as runtime
import prepare_absorption_transfer as p

class Checks(unittest.TestCase):
    def plan_reader(self,sha):
        read=p.read
        return lambda path:dict(identical_payload_sha256=sha) if Path(path)==p.RUN/'Continuation_Supplement.json' else read(path)

    def fixture(self):
        rows=p.origin.c.rows(p.LIVE/'episodes/abs-direct/D/requests.jsonl')
        q=next(x['payload'] for x in rows if x['kind']=='NO_GOLD_REQUEST')
        ordinary=copy.deepcopy(q['wire']['messages']);body=json.loads(ordinary[1]['content'])
        body.pop('frozen_skill_knowledge');ordinary[1]['content']=json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False)
        return q,ordinary

    def test_only_exact_id_is_mapped_and_wire_unchanged(self):
        q,messages=self.fixture();obj=object.__new__(c.ContinuationSolver);obj.group='D';obj.emit=lambda *a:None
        with patch.object(p,'read',side_effect=self.plan_reader(q['wire_sha256'])),patch.object(runtime.Solver,'generate_no_gold',return_value='LOCAL_ONLY') as parent:
            self.assertEqual(obj.generate_no_gold(messages=messages,policy=p.POLICY,request_id=c.OLD_ID),'LOCAL_ONLY')
            self.assertEqual(parent.call_args.kwargs['request_id'],c.NEW_ID)
            self.assertEqual(parent.call_args.kwargs['messages'],messages)
            other=p.RUN.name+'/abs-direct/r0/D/s1'
            obj.generate_no_gold(messages=messages,policy=p.POLICY,request_id=other)
            self.assertEqual(parent.call_args.kwargs['request_id'],other)

    def test_changed_payload_or_group_is_rejected(self):
        q,messages=self.fixture();obj=object.__new__(c.ContinuationSolver);obj.group='D';obj.emit=lambda *a:None
        with patch.object(p,'read',side_effect=self.plan_reader('0'*64)),patch.object(runtime.Solver,'generate_no_gold',side_effect=AssertionError('NO_SEND')):
            with self.assertRaises(PermissionError):obj.generate_no_gold(messages=messages,policy=p.POLICY,request_id=c.OLD_ID)
        obj.group='R'
        with self.assertRaises(PermissionError):obj.generate_no_gold(messages=messages,policy=p.POLICY,request_id=c.OLD_ID)

    def test_allowlist_changes_one_physical_id_only(self):
        ids={c.OLD_ID,'some-other-frozen-id'}
        with patch.object(runtime.Solver,'__init__',return_value=None) as parent:
            c.ContinuationSolver(allowed_request_ids=ids)
            self.assertEqual(parent.call_args.kwargs['allowed_request_ids'],{c.NEW_ID,'some-other-frozen-id'})
            self.assertEqual(ids,{c.OLD_ID,'some-other-frozen-id'})
        with self.assertRaises(PermissionError):c.ContinuationSolver(allowed_request_ids=set())

if __name__=='__main__':unittest.main(verbosity=2)
