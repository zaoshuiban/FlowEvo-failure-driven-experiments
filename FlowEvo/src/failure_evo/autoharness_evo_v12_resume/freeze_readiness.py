import json,hashlib,ast,sys
from pathlib import Path
from .state import atomic,digest

def main():
 out=Path(sys.argv[1]);mod=Path(__file__).parent;config=json.loads((out/'Live_Config.json').read_text())
 protocol={'version':'AutoHarness-Evo-v1.2-continuation-envelope-1','mode':'READY_CODE_NO_IGNITION','promotion':{'delta_ge_2':'5*r >= 4*p0','delta_eq_1':'10*r >= 9*p0','delta_eq_0':'10*r >= 9*p0 and 100*c1 <= 85*c0'},'phase_hours':12,'clock_start':'only SHA-bound explicitly ignited live branch; mock clock isolated','teacher_cap_microusd':2350000,'actor_cap_microusd':10000000,'max_rounds':3,'max_teacher_calls':5,'historical_teacher_acquisition_calls':1,'historical_round1_cost_microusd':142426,'new_run_authorization':'user selected Plan B; old clock and ledgers remain immutable; exact new SHA approval required','decoder':'optional single outer Markdown fence plus exact single-candidate wrapping; no field repair','receipt_import':'source SHA and settled usage verified; zero new initial request; historical parent checked without rewriting candidate fields; execution-provenance mapping explicit','batch_size':48,'max_pilot_episodes':144,'actor_episode_cap_microusd':98400,'batch_admission_microusd':4723200,'batch_admission_minimum_seconds':30720,'batch_window_note':'conservative admission floor, not a guarantee of all worst-case episode durations; each dispatch also checks actual shared remaining deadline','guard_memory_mib':384,'guard_seconds':30,'model_calls_in_readiness':0,'official_scoring_in_readiness':0,'live_requires':['new_freeze_sha_confirmation','explicit_ignition','absolute_deadline','well_formed_DEEPSEEK_API_KEY','trusted_scorer_private_configuration_probe_in_future_live_process'],'restart':'deadline and journals persist; uncertain evolution restarts stop rather than resend; complete receipts are replayable in the transport adapter','historical_phase0_immutable':True,'live_state_root':config['phase1_run_root'],'handoff_default':'handoff_0_v1 actual bounded public failure; no proactive script','effective_identity':'harness plus full interpreter/prompt/budget source closure and image binding','controlled_failure_outcome':'NOT_SCORED, separately counted as system failure in the fixed Pilot denominator'}
 atomic(out/'Protocol.json',protocol)
 files=list(mod.glob('*.py'))+list((mod/'safety_runtime').glob('*.py'))+[out/'Protocol.json',out/'Live_Config.json',out/'Trusted_Scorer_Config.json']
 # Register the trusted scoring entry by digest only; never execute or inspect it here.
 trusted=json.loads((out/'Trusted_Scorer_Config.json').read_text());official_entry=Path(trusted['official_scorer']);files.append(official_entry)
 for key in ('pilot_queue','learn_manifest','public_learn_tasks','teacher_packets','pilot_public_catalog','receipt_import_manifest'):files.append(Path(config[key]))
 items=[]
 for p in sorted(files):
  raw=p.read_bytes()
  if p.suffix=='.py' and p!=official_entry:ast.parse(raw)
  items.append({'path':str(p.resolve()),'sha256':hashlib.sha256(raw).hexdigest()})
 manifest={'version':'phase1-freeze-v1','config_sha':digest(config),'files':items};manifest['freeze_sha']=digest(manifest);atomic(out/'Phase1_Execution_Freeze.json',manifest);print(json.dumps({'freeze_sha':manifest['freeze_sha'],'files':len(items)}))
if __name__=='__main__':main()
