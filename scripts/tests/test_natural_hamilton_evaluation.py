"""Small integration check: old/public fixtures, mock Actor, real existing Worker."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_natural_hamilton_evaluation as p
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_stream import DurableSolver
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.skill_runtime import check_development_permission


class EvaluationTests(unittest.TestCase):
    def test_libraries_and_permission_boundary(self):
        base,augmented=p.cards('B'),p.cards('B+F')
        self.assertEqual(augmented[:len(base)],base)
        self.assertEqual(len(augmented)-len(base),1)
        new=augmented[-1]
        self.assertEqual(new['source_sha256'],p.SOURCE_SHA)
        self.assertEqual(fingerprint(new['operation_contracts'][new['helper_name']]),p.CONTRACT_SHA)
        self.assertEqual(new['status'],'draft')
        self.assertEqual(p.sha(new['code_path']),p.SOURCE_SHA)
        self.assertNotIn(new['primitive_id'],p.permission('B')['allowed'])
        for run,tid in [('wrong-run',p.permission('B+F')['task_ids'][0]),(p.RUN.name,'omni-row-2536')]:
            with self.assertRaises(ValueError):
                check_development_permission(new,p.permission('B+F'),run_id=run,task_id=tid)

    def test_private_read_requires_both_locks(self):
        seen=[]
        with self.assertRaises(PermissionError):
            p.score_pair(PublicMathTask('fixture','fixture'),{'B':{}},reference_loader=lambda:seen.append(True))
        self.assertEqual(seen,[])

    def test_real_worker_and_four_shared_slots(self):
        root=p.RUN/'preparation/fixture'
        task=PublicMathTask('engineering-existing-fixture','Engineering interface fixture only: verify the supplied computation returns 2.')
        budget=p.prior.old.account(root/'budget.jsonl','engineering:'+p.RUN.name,
            fingerprint([p.SOURCE_SHA,p.CONTRACT_SHA,'four-shared-slots-v1']),calls=8,tools=2,cost=400000,seconds=3600)
        locks={}
        for arm in p.ARMS:
            folder=root/'episodes'/task.task_id/arm
            local=p.copy_library(p.cards(arm),folder)
            grant=p.prior.permission(local,[task.task_id],2,'development_diagnostic','engineering:'+p.RUN.name)
            runtime=FrozenOperationRuntime(local,permission=grant,run_id='engineering:'+p.RUN.name,
                task_id=task.task_id,backend=p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
            chosen=next(c for c in local if c['helper_name']==('count_hamiltonian_paths' if arm=='B+F' else '_count_distinct_values'))
            arguments={'n':2,'adj':[[False,True],[True,False]]} if arm=='B+F' else {'nums':[1,2,3],'ops':['+','*']}
            def sender(wire):
                body=p.validate_actor_messages(wire['messages'])
                self.assertEqual(body['catalog'],p.prior.catalog(local))
                self.assertEqual(body['problem'],task.problem)
                if body['remaining_requests']==4:
                    action=dict(action='call',operation_id=chosen['primitive_id'],arguments=arguments)
                else:
                    self.assertEqual(body['transcript'][0]['feedback']['value'],2)
                    action=dict(action='answer',answer='2',explanation='Interface fixture; not natural-task evidence.')
                return dict(model='deepseek-flash',choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
                    usage=dict(prompt_tokens=100,completion_tokens=10,total_tokens=110))
            client=DurableSolver(folder,budget,engineering=True,sender=sender,mode=p.VERSION)
            controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
            lock=controller.solve(task,episode_id='engineering/'+arm,sequence=0,resume=True)
            p.immutable(folder/'Locked.json',lock);locks[arm]=lock
            self.assertEqual(lock['model_calls'],4)
            self.assertEqual(lock['final_answer'],'2')
            self.assertTrue(lock['only_final_slot_locked'])
            self.assertEqual(len([r for r in p.records(folder/'requests.jsonl') if r['kind']=='RAW_RESPONSE']),4)
        reads=[]
        def reference():
            reads.append('after_both_locks')
            return {task.task_id:dict(problem_sha256=fingerprint(task.problem),gold_answer='2')}
        scores=p.score_pair(task,locks,root=root,reference_loader=reference)
        self.assertEqual(reads,['after_both_locks'])
        self.assertTrue(all(s['math_verdict']=='PASS' for s in scores.values()))
        self.assertEqual(budget.tool_calls,2)
        self.assertEqual(budget.calls,8)
        self.assertFalse(budget.blocking_requests())
        p.immutable(p.RUN/'Preparation_Receipt.json',dict(real_model_requests=0,mock_actor_requests=8,
            real_worker_calls=2,host_fixture_scalar_checks=2,future_tasks_solved=0,teacher_requests=0,
            ordinary_solver_four_slots=True,tool_value_delivered_to_followup=True,private_read_after_both_locks=True,
            worker_budget=budget.snapshot(),fixture='Known prior parameter cases only; no future-task solve or reference construction.'))


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(EvaluationTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        receipt=p.read(p.RUN/'Preparation_Receipt.json')
        p.immutable(p.RUN/'Acceptance.json',dict(receipt,passed=True,tests_run=result.testsRun,
            library_difference='exactly one unchanged Hamilton draft',permission_denies_wrong_run_and_training_task=True,
            no_real_model_sender_used=True))
    sys.exit(0 if result.wasSuccessful() else 1)
