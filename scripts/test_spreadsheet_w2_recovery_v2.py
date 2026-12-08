"""Zero API: actual archive regressions + ALL binding fixture/reference oracles.
Synthetic oracle witnesses are TEST_ONLY, not Teacher candidates or skill passes.
"""
import copy,json,shutil,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import test_spreadsheet_w2_recovery as legacy
import run_spreadsheet_w2_recovery_v2 as runner
from prepare_spreadsheet_w2_recovery_v2 import OUT,OLD,DIAG,PREVIOUS,revision_wire,capacity
from failure_evo.workflow_delivery_v3 import *
from failure_evo.workflow_delivery_v2 import project_archive
from spreadsheet_w2_fixtures import read,save,FORMULA,BINDING,cells
from spreadsheet_w2_validation_v3 import amended_oracle,binding_reference
from failure_evo.spreadsheet_domain import canonical,digest

# Re-run inherited unit/local-transport tests with new output and parser without
# touching old test files, outputs, or module globals.
testenv=dict(legacy.__dict__)
testenv.update(OUT=OUT,runner=runner,parse_delivery=parse_delivery,error_feedback=error_feedback)
attrs={name:types.FunctionType(fn.__code__,testenv,name,fn.__defaults__,fn.__closure__)
       for name,fn in legacy.RecoveryTests.__dict__.items() if callable(fn)}
PreviousChecks=type('PreviousChecks',(unittest.TestCase,),attrs)

class FinalChecks(PreviousChecks):
    def test_old_authorization_cannot_start_new_run(self):
        a=read(OLD/'User_Authorization.json');p=read(OUT/'Protocol.json')
        def reader(path):
            if str(path)=='auth':return a
            if Path(path).name=='Protocol.json':return p
            if Path(path).name=='Freeze.json':return {'sha256':'TEST_ONLY'}
            raise AssertionError('unexpected access')
        with patch.dict(runner.env,{'verify':lambda:'TEST_ONLY','read':reader}):
            with self.assertRaisesRegex(PermissionError,'AUTHORIZATION_MISMATCH_run_id'):runner.Runtime('auth')
        self.assertFalse((OUT/'live').exists())

    def test_scoped_reuse_does_not_mutate_original_engine(self):
        scoped=runner.engine();self.assertEqual(scoped['OUT'],OUT)
        self.assertEqual(runner.base.OUT,OLD)
        self.assertIs(scoped['gate'].__code__,runner.base.gate.__code__)
        self.assertIsNot(scoped['compile_probe'],runner.base.compile_probe)
        self.assertIs(scoped['gate'].__globals__['gate'],scoped['gate'])

    def test_complete_field_and_operation_errors_in_actual_revision_wire(self):
        candidate=read(DIAG/'Projected_Candidate.json')
        candidate.update(skill_id=BINDING,l3_module='unexpected')
        candidate['contract']['operations']=['profile_workbook','verify_formulas']
        with self.assertRaises(DeliveryError) as cm:parse_delivery(canonical(candidate),BINDING)
        error=error_feedback(cm.exception)
        self.assertEqual(error['missing_operations'],['guarded_write'])
        self.assertEqual(error['unexpected_operations'],['verify_formulas'])
        self.assertEqual(error['unexpected_extra_keys'],['l3_module'])
        wire=revision_wire(read(OUT/'teacher_previews'/f'{BINDING}.json'),canonical(candidate),{'root_error':error})
        actual=json.loads(wire['messages'][1]['content'])['revision']['public_validation_feedback']['root_error']
        self.assertEqual(actual,error)
        save(OUT/'zero_api/Actual_Revision_Error_Projection.json',{'root_error':actual,'request_sha256':__import__('hashlib').sha256(canonical(wire).encode()).hexdigest(),'sent':False})

    def test_return_fault_gate_and_cell_data_distinction(self):
        for x in [{'array_metadata':[{'error':"Element has no attribute getparent"}]},
                  {'diagnostics':{'message':'AttributeError: bad'}},
                  {'metadata':{'message':'Traceback (most recent call last):'}},
                  {'metadata':{'value':'AttributeError: metadata is not cell data'}},
                  {'metadata':{'actual':'RuntimeError: not a workbook value'}},
                  {'metadata':{'exception':'bad'}}]:self.assertTrue(return_faults(x))
        for x in [{'cache_stats':{'blank':0,'error':2,'value':0},'cache_values':[{'value':'#VALUE!'}]},
                  {'cache_values':[{'value':'AttributeError: literal customer data'}]},
                  {'status':'DECLINE','issues':['Two normalized keys collide at rows 2,3']},
                  {'error':None,'array_metadata':[]}]:self.assertFalse(return_faults(x))

    def test_real_archive_formal_true_is_not_new_pass(self):
        records=read(DIAG/'live/Validation.json');derived=[]
        for tid,section in [('array_minimal_repair','fixtures'),('learn_59358','source_checks')]:
            row=next(x for x in records if x['test_id']==tid)
            self.assertTrue(row['oracle']['passed'])
            spec=next(s for s in read(OUT/section/'Matrix.json')['specifications'] if s['test_id']==tid)
            dest=(ROOT/row['receipt']).parent
            result=amended_oracle(spec,OUT/section/spec['fixture'],dest,row['guard'])
            self.assertFalse(result['passed'])
            if tid=='array_minimal_repair':self.assertTrue(result['return_exception_findings'])
            else:
                req=read(OUT/section/spec['fixture']/'Request.json')
                self.assertEqual(len(req['assertions']),3)
                self.assertTrue(all(a['public_basis'] for a in req['assertions']))
                self.assertIn('NO_CHECKED_ARTIFACT',result['errors'])
            derived.append({'test_id':tid,'old_oracle_passed':True,'new_protocol_evidence_status':result,
                'new_worker_execution':False,'source_receipt_sha256':digest(ROOT/row['receipt'])})
        save(OUT/'zero_api/Archive_Boundary_Regression.json',derived)

    def test_binding_all_eight_tests_and_four_sources_with_negative_oracles(self):
        import openpyxl
        records=[]
        for section in ['fixtures','source_checks']:
            for spec in read(OUT/section/'Matrix.json')['specifications']:
                if spec['skill_id']!=BINDING:continue
                fixture=OUT/section/spec['fixture'];req=read(fixture/'Request.json')
                self.assertEqual(digest(fixture/'input.xlsx'),spec['input_sha256'])
                self.assertEqual(digest(fixture/'Request.json'),spec['request_sha256'])
                if req['operation']=='guarded_write':
                    self.assertEqual(binding_reference(fixture,req),spec['binding_observations'])
                for guard in spec['guards']:
                    with tempfile.TemporaryDirectory() as tmp:
                        out=Path(tmp);shutil.copyfile(fixture/'input.xlsx',out/'input.xlsx')
                        shutil.copyfile(fixture/'input.xlsx',out/'checked.xlsx')
                        expected=spec['oracle'];status=expected.get('status_on' if guard else 'status_off',expected['status_on'])
                        if isinstance(status,list):status=status[0]
                        ret={'status':status,'committed':status=='OK','task_complete_claim':False,
                             'remaining_requirements':['TEST_ONLY oracle witness; not executable learned program'],
                             'output_path':'/workspace/checked.xlsx'}
                        if expected.get('no_commit') and guard:ret['committed']=False
                        if req['operation']=='guarded_write':ret['binding_diagnostics']=copy.deepcopy(spec['binding_observations'])
                        if expected.get('profile_sheets'):
                            ret['profile']={'sheets':[{'name':'Ambiguous','mixed_type_columns':['A','B'],
                                                      'duplicate_headers':['key']}],'omitted_sections':[]}
                        if spec.get('profile_reference'):
                            ret['profile']={'sheets':[{'name':name,**values} for name,values in spec['profile_reference'].items()]}
                        w=openpyxl.load_workbook(out/'checked.xlsx')
                        for sheet,cell,val in expected.get('value_cells',[])+(expected.get('off_value_cells',[]) if not guard else []):w[sheet][cell]=val
                        if spec.get('mutation'):
                            m=spec['mutation'];w[m['sheet']][m['cell']]=m['value']
                        w.save(out/'checked.xlsx');w.close()
                        record={'executed':True,'result':ret,'test_only_oracle_witness':True}
                        save(out/'Candidate_Result.json',record)
                        good=amended_oracle(spec,fixture,out,guard)
                        self.assertTrue(good['passed'],(spec['test_id'],spec['variant'],guard,good))
                        # Regardless of intentional corruption/mutation checks,
                        # a hidden Python exception must fail the candidate.
                        ret['metadata']={'error':'AttributeError: injected oracle test'}
                        save(out/'Candidate_Result.json',record)
                        bad=amended_oracle(spec,fixture,out,guard)
                        self.assertFalse(bad['passed'])
                        del ret['metadata']
                        if req['operation']=='guarded_write':
                            saved=ret.pop('binding_diagnostics');save(out/'Candidate_Result.json',record)
                            self.assertFalse(amended_oracle(spec,fixture,out,guard)['passed'])
                            ret['binding_diagnostics']=saved
                            if saved['collisions']:
                                wrong=copy.deepcopy(saved);wrong['collisions']=[]
                                ret['binding_diagnostics']=wrong;save(out/'Candidate_Result.json',record)
                                self.assertFalse(amended_oracle(spec,fixture,out,guard)['passed'])
                                ret['binding_diagnostics']=saved
                            save(out/'Candidate_Result.json',record)
                            if not guard:
                                (out/'checked.xlsx').unlink()
                                self.assertFalse(amended_oracle(spec,fixture,out,guard)['passed'])
                        elif spec.get('profile_reference'):
                            ret['profile']['sheets'][0]['header_map']={};save(out/'Candidate_Result.json',record)
                            self.assertFalse(amended_oracle(spec,fixture,out,guard)['passed'])
                        records.append({'section':section,'test_id':spec['test_id'],'variant':spec['variant'],
                            'guard':guard,'positive_oracle_witness':'PASS','exception_mutant':'REJECTED',
                            'learned_candidate_executed':False,'fixture_sha256':spec['input_sha256'],
                            'request_sha256':spec['request_sha256']})
        self.assertEqual(len({r['test_id'] for r in records if r['section']=='fixtures'}),8)
        self.assertEqual(len([r for r in records if r['section']=='fixtures']),13)
        self.assertEqual(len([r for r in records if r['section']=='source_checks']),4)
        save(OUT/'zero_api/Binding_Oracle_Acceptance.json',{'scope':'TEST_ONLY oracle positive and negative witnesses; NO learned binding candidate exists, NO Worker executed.', 'records':records})

    def test_actual_wires_clean_archive_capacity_and_scope(self):
        for skill in [FORMULA,BINDING]:
            wire=read(OUT/'teacher_previews'/f'{skill}.json');payload=json.loads(wire['messages'][1]['content'])
            self.assertEqual(payload['delivery_schema']['contract']['operations'],OPERATIONS[skill])
            self.assertEqual(len(payload['public_source_operation_checks']),4)
            measured=capacity(wire)
            self.assertLess(measured['official_chat_template_tokens']+32768+4096,1000000)
            self.assertLessEqual(measured['wire_bytes_plus_256'],524288)
            self.assertEqual(wire['max_tokens'],32768)
            if skill==FORMULA:
                clean=payload['prior_archived_candidate'];self.assertEqual(set(clean),FIELDS)
                self.assertEqual(clean['code'].encode(),read(DIAG/'Projected_Candidate.json')['code'].encode())
                self.assertEqual(len(payload['prior_archive_public_diagnostic']['records']),14)
            else:
                self.assertNotIn('prior_archived_candidate',payload)
                self.assertIn('binding_write_return',payload['invocation_interface'])
        huge=read(OUT/'teacher_previews'/f'{FORMULA}.json');huge['messages'][1]['content']+='x'*524288
        with self.assertRaisesRegex(ValueError,'TEACHER_INPUT_CAPACITY_NO_SEND'):capacity(huge)

    def test_exception_oracle_is_wired_into_real_validation_dispatch(self):
        import spreadsheet_w2_validation_v3 as v
        self.assertIs(runner.env['validate_candidate'],v.validate_candidate)
        self.assertIs(runner.env['parse_delivery'],parse_delivery)
        self.assertIs(runner.validate.__globals__,runner.env)
        self.assertEqual(read(OUT/'Protocol.json')['local_probe_total_max'],70)
        self.assertEqual(read(OUT/'Protocol.json')['teacher_max'],4)

    def test_compiled_return_exception_veto_and_local_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            save(folder/'compiled_binding/.workflow_skill_calls/test.json',
                 {'result':{'status':'OK','metadata':{'message':'AttributeError: test'}}})
            with patch.object(runner,'original_engine',return_value={'compile_probe':lambda *a:{'passed':True}}):
                result=runner.engine()['compile_probe'](None,None,folder)
            self.assertTrue(result['original_binding_passed']);self.assertFalse(result['passed'])
        rt=runner.Runtime.__new__(runner.Runtime)
        rt.local_cap=70;rt.local_used=0;rt.local_records=[{}]*70
        with self.assertRaisesRegex(runner.BudgetExhausted,'LOCAL_PROBE_LIMIT'):rt.local('must_not_dispatch')

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(FinalChecks))
    save(OUT/'zero_api/Acceptance.json',{'status':'PASS' if result.wasSuccessful() else 'FAIL',
        'tests_run':result.testsRun,'failures':[str(t) for t,_ in result.failures],
        'errors':[str(t) for t,_ in result.errors],'real_model_requests':0,'worker_calls':0,
        'binding_candidate_status':'NOT_DELIVERED_NOT_EXECUTED',
        'binding_oracle_scope':'8 tests /13 guard variants +4 scoped sources, host-only TEST_ONLY witnesses and mutants',
        'transport':'Local fake connections through unchanged process/deadline code; not live TLS/provider validation.'})
    sys.exit(0 if result.wasSuccessful() else 1)
