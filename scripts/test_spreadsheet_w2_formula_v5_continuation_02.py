"""Bounded, zero-model/zero-Worker acceptance for saved-state continuation."""
import io,json,sys,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import continue_spreadsheet_w2_formula_v5_02 as c

class Checks(unittest.TestCase):
    def actor(self):
        q=c.read(c.OLD/'Qualified_Local_Drafts.json')[0]
        return c.WorkflowActor([c.WorkflowSkillPackage(c.read(q['candidate']),c.P.name)])
    def test_payload_and_all_consumed_budgets_reconstruct_exactly(self):
        s,_=c.restore_state();wire=c.read(c.PART/'episode/request_2.json')
        rebuilt,bound=self.actor().build_request(c.read(c.PART/'Public_Task.json'),s['blocks'],c.state_from_wire(wire),
            used_requests=s['requests'],remaining_input=200000-s['ins'],remaining_output=32000-s['outs'])
        self.assertEqual(rebuilt,wire);self.assertEqual(bound,c.read(c.PART/'episode/projection_2.json'))
        self.assertEqual((s['requests'],s['external'],s['ins'],s['outs']),(2,2,3225,296))
    def test_controller_starts_at_two_without_reexecuting_or_resending(self):
        s,_=c.restore_state();wire=c.read(c.PART/'episode/request_2.json');seen=[]
        class Session:
            calls=2
            def workspace_state(self):return c.state_from_wire(wire)
            def bash(self,command):raise AssertionError('OLD_COMMAND_MUST_NOT_RUN')
            def artifact(self,path):return self.archive/'fixture.xlsx'
        def request(w,b,index):
            seen.append(index);self.assertEqual(w,wire)
            return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':'','tool_calls':[
                {'id':'fixture_finish','type':'function','function':{'name':'finish','arguments':'{"output_path":"/workspace/output.xlsx"}'}}]}}],
                'usage':{'prompt_tokens':100,'completion_tokens':10}}
        with tempfile.TemporaryDirectory() as d:
            session=Session();session.archive=Path(d);(session.archive/'fixture.xlsx').write_bytes(b'fixture-not-a-math-check')
            result=c.restored_runner(self.actor(),s)(c.read(c.PART/'Public_Task.json'),session,request,Path(d)/'episode')
            self.assertEqual(seen,[2]);self.assertEqual(result['requests'],3);self.assertEqual(result['input_tokens'],3325)
            self.assertFalse((Path(d)/'episode/response_0.json').exists())
    def test_restoration_does_not_reset_32_round_cap(self):
        s,_=c.restore_state();s.update(requests=31,blocks=[]);seen=[]
        class Session:
            calls=2
            def workspace_state(self):return {'status':'COMPLETE','files':[]}
        def request(w,b,index):
            seen.append(index)
            return {'choices':[{'finish_reason':'stop','message':{'content':'invalid'}}],
                    'usage':{'prompt_tokens':1,'completion_tokens':1}}
        with tempfile.TemporaryDirectory() as d:
            session=Session();session.archive=Path(d)
            result=c.restored_runner(self.actor(),s)(c.read(c.PART/'Public_Task.json'),session,request,Path(d)/'episode')
            self.assertEqual(seen,[31]);self.assertEqual(result['requests'],32)
    def test_not_sent_remains_sealed_and_has_no_unknown_reserve(self):
        states,_=c.UsageUpperBudget._state(c.rows());s=states[c.OLD_RID]
        self.assertEqual(s['status'],'not_sent');self.assertFalse(s['not_sent']['model_http_started'])
        self.assertFalse(s['not_sent']['retry_allowed']);self.assertNotEqual(c.OLD_RID,c.NEW_RID)
        self.assertNotIn(c.NEW_RID,states)
    def test_original_plan_and_remaining_order(self):
        p=c.read(c.OUT/'Supplement.json');ids=c.read(c.P/'Gate_Metadata_Freeze.json')['gate24_order']
        self.assertEqual(p['remaining_R_order'],ids[11:]);self.assertEqual(len(p['remaining_R_order']),13)
        self.assertEqual(p['new_actor_max'],(32-2)+12*32);self.assertEqual(p['shared_parent_usd_cap'],7)
        self.assertEqual(p['Teacher'],0);self.assertEqual(p['B_episodes'],0)
        self.assertGreater(p['episode_seconds_used'],0)
    def test_tar_rejects_links_and_escapes(self):
        c.check_tar(c.PART/'container/workspace.final.tar')
        with tempfile.TemporaryDirectory() as d:
            for name,kind in [('../outside',tarfile.REGTYPE),('link',tarfile.SYMTYPE)]:
                p=Path(d)/'bad.tar'
                with tarfile.open(p,'w') as t:
                    m=tarfile.TarInfo(name);m.type=kind;t.addfile(m,io.BytesIO(b''))
                with self.assertRaises(AssertionError):c.check_tar(p)
    def test_no_source_catalog_or_actor_change(self):
        q=c.read(c.OLD/'Qualified_Local_Drafts.json')[0];actor=self.actor();p=actor.packages[0]
        self.assertEqual(p.sha256,q['package_sha256']);self.assertEqual(p.source_sha256,q['source_sha256'])
        old=c.OLD/'gate'/c.LABEL/'skills'/c.FORMULA
        self.assertEqual(c.digest(old/'skill.py'),p.source_sha256)
        self.assertEqual(c.read(old/'L2.json'),p.candidate['l2_workflow'])

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    if result.wasSuccessful():c.save(c.OUT/'Acceptance.json',{'status':'PASS','tests':result.testsRun,'model_requests':0,'worker_calls':0})
    sys.exit(0 if result.wasSuccessful() else 1)
