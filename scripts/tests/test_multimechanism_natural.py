"""Targeted old-fixture acceptance, no experimental model or future task use."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_multimechanism_natural as p
import multimechanism_learning as learning
import multimechanism_panel as panel
import archived_math_contract_normalizer as normalizer
from run_multimechanism_natural import score_pair,episode_folder
from run_natural_failure_acquisition import copy_library
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,validate_public_source
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import capacity_check,embedded_bytes,validate_actor_messages
from failure_evo.math_stream import DurableSolver
from failure_evo.skill_runtime import check_development_permission
from code_math.no_gold import PublicMathTask,NoGoldMathController


class Acceptance(unittest.TestCase):
    def test_source_projection_and_learning_limits(self):
        jobs=p.read(p.RUN/'Selected_Learning_Jobs.json')
        self.assertEqual(len({j['mechanism_id'] for j in jobs}),3)
        for job in jobs:
            event=p.read(p.RUN/'learning_sources'/f'{job["job_id"]}.json')
            self.assertEqual(fingerprint(event),job['source_event_sha256'])
            public=copy.deepcopy(event['public_source']);validate_public_source(public)
            public['gold_answer']='PRIVATE_SENTINEL'
            with self.assertRaises(ValueError):validate_public_source(public)
            payload=learning.learning_payload(dict(domain='math',source=event['public_source'],instructions='',
                L0_catalog=p.prior.catalog(p.base())),job)
            self.assertNotIn('references',payload);self.assertNotIn('qualification',payload)
        cap=learning.capacity_preview()
        self.assertLessEqual(max(r['revision_input_proxy_upper'] for r in cap['rows']),65536)

    def test_lossless_normalization_and_guide_binding(self):
        candidate=p.read(p.audit.NORMAL/'archives/job_2_attempt_0/Normalized_Candidate.json')
        original=candidate['code'];entry=candidate['entry_point']
        c=copy.deepcopy(candidate);contract=c['operations'][entry]
        mapping='Training example: vertices are the source numbers, edges connect coprime pairs.'
        post='Use the returned count for the source ordering question.'
        contract['purpose']+=' '+mapping;contract['output']+=' '+post
        c['usage_guide']=dict(applicability=contract['preconditions'],parameter_meanings=contract['parameters'],
            training_example=dict(problem_id='omni-row-2536',mapping=mapping,arguments=c['source_arguments']),postprocessing=post)
        flat=copy.deepcopy(c);flat['operations']=contract
        normalized,receipt=normalizer.normalize(flat)
        self.assertEqual(normalized['code'],original);self.assertEqual(normalized,c)
        self.assertEqual(normalizer.normalize(normalized)[0],normalized)
        learning.validate_guide(normalized,'omni-row-2536')
        bad=copy.deepcopy(normalized);bad['usage_guide']['training_example']['arguments']={'n':2}
        with self.assertRaises(ValueError):learning.validate_guide(bad,'omni-row-2536')
        with self.assertRaises(ValueError):normalizer.strict_json('{"entry_point":"a","entry_point":"b"}')
        with self.assertRaises(ValueError):normalizer.strict_json('{"code":')

    def test_private_scoring_and_fresh_data_gates(self):
        reads=[]
        with self.assertRaises(PermissionError):
            score_pair(PublicMathTask('fixture','fixture'),0,{'B':{}},reference_loader=lambda:reads.append('private'))
        self.assertEqual(reads,[])
        with tempfile.TemporaryDirectory() as d,patch.object(p,'RUN',Path(d)):
            with self.assertRaises(FileNotFoundError):panel.verify_package({})
        with self.assertRaises(PermissionError):p.check_authorization({},None)
        self.assertFalse((p.RUN/'selection/Public_Candidates.json').exists())

    def test_capacity_with_three_full_new_entries(self):
        catalog=p.prior.catalog(p.base()+p.read(p.RUN/'Hamilton/Cards.json'))
        for i in range(3):
            item=copy.deepcopy(catalog[-1]);item['operation_id']='fixture_new_'+str(i)+'_'+'f'*64
            while True:
                candidate=copy.deepcopy(item);candidate['contract']['purpose']+=' x'
                candidate['contract_sha256']=fingerprint(candidate['contract'])
                if embedded_bytes(candidate)>2048:break
                item=candidate
            catalog.append(item)
        maxima=[]
        for task in p.read(p.RUN/'Train_Public_Tasks.json'):
            maxima.append(capacity_check(PublicMathTask.parse(task),catalog)['full_schedule_input_proxy_upper'])
        self.assertLessEqual(max(maxima),32768)
        immutable(p.RUN/'Preparation_Capacity.json',dict(exposed_training_tasks_checked=200,
            newly_solved_tasks=0,largest_full_schedule_input_proxy=max(maxima),
            maximum_catalog_entries=len(catalog),real_future_problems_read=0))

    def test_delivery_requires_response_evidence(self):
        from report_multimechanism_natural import call_chain
        folder=Path('/fixture');catalog=p.prior.catalog(p.base())
        req=dict(request_id='never_sent',wire=dict(messages=[{},dict(content=canonical(dict(catalog=catalog,transcript=[])))]))
        rows={'requests.jsonl':[dict(kind='NO_GOLD_REQUEST',payload=req)],'response_cache.jsonl':[],'tools.jsonl':[]}
        with patch('report_multimechanism_natural.records',side_effect=lambda path:rows[path.name]):
            self.assertEqual(call_chain(folder),([],[]))

    def test_shared_four_slots_and_real_compiled_worker(self):
        root=p.RUN/'preparation/four_slot_fixture'
        task=PublicMathTask('engineering-old-fixture','Old engineering fixture: the requested computation returns 2.')
        eidrun='engineering:'+p.RUN.name
        budget=p.prior.old.account(root/'budget.jsonl',eidrun,fingerprint(['shared-four-slots-v1',p.RUN.name]),
            calls=8,tools=2,cost=400000,seconds=7200)
        locks={}
        for group in ('B','R'):
            folder=episode_folder(root,task.task_id,0,group)
            cards=p.base()+(p.read(p.RUN/'Hamilton/Cards.json') if group=='R' else [])
            local=copy_library(cards,folder);grant=p.prior.permission(local,[task.task_id],2,'development_diagnostic',eidrun)
            for card in local:
                with self.assertRaises(ValueError):check_development_permission(card,grant,run_id='other-run',task_id=task.task_id)
            runtime=FrozenOperationRuntime(local,permission=grant,run_id=eidrun,task_id=task.task_id,
                backend=p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
            chosen=next(c for c in local if c['helper_name']==('_count_distinct_values' if group=='B' else 'count_hamiltonian_paths'))
            arguments=dict(nums=[1,2,3],ops=['+','*']) if group=='B' else dict(n=2,adj=[[False,True],[True,False]])
            def sender(wire):
                body=validate_actor_messages(wire['messages'])
                self.assertEqual(body['catalog'],p.prior.catalog(local))
                if body['remaining_requests']==4:action=dict(action='call',operation_id=chosen['primitive_id'],arguments=arguments)
                else:
                    self.assertEqual(body['transcript'][0]['feedback']['value'],2)
                    action=dict(action='answer',answer='2',explanation='Old fixture; same final check in both groups.')
                return dict(model='deepseek-flash',choices=[dict(finish_reason='stop',message=dict(content=canonical(action)))],
                    usage=dict(prompt_tokens=100,completion_tokens=10,total_tokens=110))
            client=DurableSolver(folder,budget,engineering=True,sender=sender,mode=p.prior.VERSION)
            controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
            lock=controller.solve(task,episode_id='engineering/'+group,sequence=0,resume=True)
            immutable(folder/'Locked.json',lock);locks[group]=lock
            self.assertEqual(lock['model_calls'],4);self.assertEqual(lock['final_answer'],'2')
            self.assertTrue(lock['only_final_slot_locked'])
        scores=score_pair(task,0,locks,root=root,reference_loader=lambda:{task.task_id:dict(problem_sha256=fingerprint(task.problem),gold_answer='2')})
        self.assertTrue(all(s['math_verdict']=='PASS' for s in scores.values()))
        self.assertEqual(budget.tool_calls,2);self.assertFalse(budget.blocking_requests())
        receipt=dict(real_model_requests=0,mock_actor_requests=8,
            real_worker_calls=2,host_fixture_scalar_checks=2,teacher_calls=0,
            future_problems_loaded_or_solved=0,shared_slots=4,
            compiled_library_worker_used=True,tool_values_delivered=True,private_scoring_after_pair_locks=True,
            accounting=budget.snapshot())
        target=p.RUN/'Preparation_Receipt.json'
        if target.exists():
            self.assertEqual(p.read(target)['real_worker_calls'],budget.tool_calls)
        else:immutable(target,receipt)


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    if result.wasSuccessful():
        receipt=p.read(p.RUN/'Preparation_Receipt.json')
        immutable(p.RUN/'Acceptance.json',dict(receipt,passed=True,tests_run=result.testsRun,
            checked='Private projections, source/guide binding, strict idempotent normalization, scope gates, maximum catalog capacity, actual delivery evidence, compiled Worker and equal continuation.'))
    sys.exit(0 if result.wasSuccessful() else 1)
