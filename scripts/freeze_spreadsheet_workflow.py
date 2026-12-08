"""Freeze/verify W0 assets. This entry has no live model command."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain import CONFIG,build_request,canonical,digest
RUN=ROOT/'runs/spreadsheet_workflow_w0_20261201'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def freeze():
 if (RUN/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
 acceptance=json.loads((RUN/'zero_api/Acceptance.json').read_text());controller=json.loads((RUN/'controller_zero_api/Acceptance.json').read_text())
 assert acceptance['all_passed'] and controller['passed']
 tasks=json.loads((RUN/'Pilot24.json').read_text());assert len(tasks)==24
 splits=json.loads((RUN/'splits.json').read_text());assert all(r['split']!='Future' for r in splits['membership'] if r['id'] in {'13-1','17-35','22-47'})
 preview=RUN/'pilot_request_preview';preview.mkdir(exist_ok=True)
 bounds=[]
 for t in tasks:
  wire,bound=build_request(t);dump(preview/(t['id']+'.json'),wire);bounds.append({'id':t['id'],**bound})
 dump(RUN/'Request_Preview_Checks.json',{'count':len(bounds),'bounds':bounds,'max_initial_input_upper':max(x['input_token_upper'] for x in bounds),'raw_responses_archived':True,'history_projection':'last 6 messages; assistant tail 12000 Unicode characters, tool stdout/stderr tail 12000 bytes each; current complete wire must fit 47744 bytes; never summarize with model','worst_projection_policy':'bounded wire validation fails closed before send; no assumed automatic fit','native_tool_protocol':'JSON action bash/finish; schema and tool capability are inside the actual system message'})
 budget={'stage':'A','execution_run_id':'spreadsheet_workflow_pilot_20261201','authorized':False,'allow_real_requests':False,'pilot_unique_tasks':24,'proven_infrastructure_retry_pool':2,'episodes_max':26,'actor_requests_max':832,'input_tokens_max':5200000,'output_tokens_max':832000,'tool_calls_max':3328,'teacher_calls_max':0,'gate_episodes_max':0,'dev_episodes_max':0,'future_episodes_max':0,'proposed_usd_cap':3,'peak_price_theoretical_usd':2.5584,'price_usd_per_million':{'input_miss':.3,'input_hit':.006,'output':1.2},'price_source':'https://api-docs.deepseek.com/quick_start/pricing/','price_checked_date':'2026-12-01','cache_assumption':'all miss for reservation','model':'deepseek-flash','documented_backend':'DeepSeek-V4.1-Flash-1017','backend_observed_this_run':False,'thinking':'disabled','temperature':0,'deterministic_guarantee':False,'reasoning_output_counted_with_completion':True,'max_output_per_request':8192,'max_input_wire_bytes':47744,'input_estimator':'UTF8_BYTES_PLUS_256_UPPER','episode_wall_seconds':1200,'formal_stage_wall_seconds_proposed':43200,'absolute_deadline_proposed':'2026-12-05T23:59:59+08:00','formal_clock_starts':'first authorized stage RUN_OPENED, not preparation/approval wait','network_total_seconds':600,'cleanup_seconds':10,'before_send_remaining_required_seconds':640,'send_unknown':'retain reservation, stop, never resend','model_request_entry_in_W0':'DISABLED_WITHOUT_EXPLICIT_A_AUTHORIZATION','private_scoring_jobs_max':26,'all_runtime_docker_dispatch_max':3354,'dollar_accounting':'retains full per-request reserve even after token settlement; $3 may stop before 24 tasks; quoted token worst case is not reservation worst case','stage_B':'UNAUTHORIZED_DEFER_BUDGET_UNTIL_PILOT','prior_balances_used':False,'worker_concurrency':1,'worker_cpu':1,'worker_memory_bytes':402653184,'worker_tmpfs_bytes':402653184,'machine_hours_at_episode_ceiling':26*1200/3600,'quote_is_not_an_actual_usage_prediction':True}
 dump(RUN/'budget_plan_A.json',budget)
 config=dict(CONFIG,worker_image=acceptance['image'],actor_model='deepseek-flash',actor_thinking={'type':'disabled'},actor_temperature=0,stage_A_status='NOT_AUTHORIZED',stage_B_status='NOT_AUTHORIZED',actual_split_counts=splits['actual'],actual_total_episode_cap=848,nominal_total_episode_cap=856,scorer='official compare_workbooks, unchanged value semantics, single case output path adapter',scoring_scope='answer_position only',worker_locale='C.UTF-8',worker_timezone='UTC',worker_seconds=120,worker_memory_bytes=402653184,worker_tmpfs_bytes=402653184)
 dump(RUN/'Runtime_Config.json',config)
 tracked=[ROOT/'FlowEvo/src/failure_evo/spreadsheet_domain.py',ROOT/'scripts/prepare_spreadsheet_workflow.py',ROOT/'scripts/test_spreadsheet_workflow_w0.py',ROOT/'scripts/test_spreadsheet_controller_w0.py',ROOT/'scripts/freeze_spreadsheet_workflow.py',ROOT/'scripts/run_spreadsheet_pilot.py',ROOT/'experiments/spreadsheet_workflow_v1/Dockerfile']
 assets=tracked+[RUN/n for n in ['Requested_Plan.txt','Protocol.md','Pilot24.json','splits.json','exposure_manifest.json','Runtime_Config.json','budget_plan_A.json','Data_Preparation_Summary.json','.private/dataset_manifest.private.json','.private/pilot_private.json','upstream/evaluation.py','upstream/spreadsheetbench_verified_400.tar.gz','zero_api/Acceptance.json','controller_zero_api/Acceptance.json','final_zero_api/Acceptance.json','upstream/deepseek_pricing.html']]+list(preview.glob('*.json'))
 private=json.loads((RUN/'.private/dataset_manifest.private.json').read_text())
 for r in private['records']:assets.extend([Path(r['input_path']),Path(r['golden_path'])])
 for t in tasks:assets.append(RUN/'pilot_public'/t['id']/'input.xlsx')
 manifest={str(p.relative_to(ROOT)):digest(p) for p in assets}
 protocol_sha=hashlib.sha256(canonical(manifest).encode()).hexdigest()
 dump(RUN/'Freeze.json',{'version':'wf-sb-w0-freeze-v1','protocol_sha256':protocol_sha,'assets':manifest,'image':acceptance['image'],'model_requests':0,'allow_real_requests':False,'stage':'W0_READY_FOR_REVIEW','authorization_required':'A Pilot only, never inferred from W0 permission'})
 print(json.dumps({'protocol_sha256':protocol_sha,'assets':len(assets),'model_requests':0}))
def verify():
 f=json.loads((RUN/'Freeze.json').read_text());assert hashlib.sha256(canonical(f['assets']).encode()).hexdigest()==f['protocol_sha256']
 for name,sha in f['assets'].items():assert digest(ROOT/name)==sha,'FROZEN_ASSET_CHANGED: '+name
 image=subprocess.check_output(['docker','image','inspect',f['image'],'--format','{{.Id}}'],text=True).strip();assert image==f['image']
 print('FROZEN_IDENTITY_PASS; real requests disabled; '+f['protocol_sha256'])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('command',choices=['freeze','verify']);a=p.parse_args();globals()[a.command]()
