"""Shared preparation identities for the v2 transfer study; no future-task solver."""
import copy
import itertools
import json
import time
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path
import prepare_historical_artifact_increment as prior
from failure_evo.artifact_import import freeze_baseline,validate_artifact
from failure_evo.contracts import canonical,fingerprint
from failure_evo.teacher_acquisition import AcquisitionScheduler
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_scalar_protocol import actor_messages,SCORER_VERSION,SYSTEM,GRAMMAR
from failure_evo.math_stream import DurableSolver
from failure_evo.persistent_budget import PersistentBudget
from memory.primitive_store import PrimitiveStore
from code_math.no_gold import PublicMathTask,NoGoldMathController,NoGoldPolicy

REPO=prior.REPO
RUN=REPO/'runs/artifact_transfer_v2_20261121'
OUT=REPO/'reports/artifact_transfer_v2_20261121'
read,save,digest,backend=prior.read,prior.save,prior.digest,prior.backend
POLICY=NoGoldPolicy(mode='actor_tools_v2',actor_requests=4,tool_calls=2,reflection_calls=0)
B_DIR=REPO/'runs/hard140_algorithm_20261028_01/jobs/hard140-math-train-counting_and_probability-351-FC'
B_SHA='5b643f7726199956d140e7cd184a935c304baf14e5c0329f4ec307c63b5684f2'
B_ID='first_hit_reduced_fraction_sum'
B_CONTRACT=dict(
    purpose='first_hit_reduced_fraction_sum: compute m+n for the reduced cumulative probability of first reaching a target during steps 1 through max_steps.',
    parameters={'parameters':'One dictionary positional argument: target_x, target_y, max_steps, step_set.'},
    preconditions='Start at (0,0); target must differ from the start. Each step independently chooses uniformly among 1 to 4 DISTINCT integer vectors, each component in [-1,1]. Coordinates in [-1000,1000], 0 <= max_steps <= 20. No obstacles, boundaries, position-dependent or unequal probabilities. This is hitting by N, not position at N, first hit exactly at N, or expected time.',
    output='String str(m+n), where m/n is the reduced probability of a first hit during steps 1..N. NOT the probability, numerator, or denominator. Unreachable probability 0/1 returns "1". m+n does not uniquely determine the probability; do not invert it.',
    side_effects='None; original isolated frozen Python module; no algorithm or return-value adaptation.',
    failure='Unsupported arguments rejected. Worker timeout 5 seconds, memory 256 MB, JSON return limit 8192 bytes. Runtime errors are public feedback and consume the same episode budget.',
    input_schema={'type':'object','properties':{'parameters':{'type':'object','properties':{
        'target_x':{'type':'integer','minimum':-1000,'maximum':1000},
        'target_y':{'type':'integer','minimum':-1000,'maximum':1000},
        'max_steps':{'type':'integer','minimum':0,'maximum':20},
        'step_set':{'type':'array','minItems':1,'maxItems':4,'uniqueItems':True,
            'items':{'type':'array','minItems':2,'maxItems':2,'items':{'type':'integer','minimum':-1,'maximum':1}}}},
        'forbidden_properties_combinations':[{'target_x':0,'target_y':0}],
        'additionalProperties':False}},'additionalProperties':False})

FIXTURES=[
    dict(target_x=1,target_y=0,max_steps=0,step_set=[[1,0],[-1,0]]),
    dict(target_x=1,target_y=0,max_steps=1,step_set=[[1,0],[-1,0]]),
    dict(target_x=-1,target_y=1,max_steps=3,step_set=[[1,0],[-1,0],[0,1]]),
    dict(target_x=0,target_y=1,max_steps=4,step_set=[[0,1],[0,-1],[0,0]]),
    dict(target_x=2,target_y=2,max_steps=6,step_set=[[1,0],[-1,0],[0,1],[0,-1]])]

def enumerate_hit(p):
    """Preparatory oracle only: enumerate full-length paths, count each once."""
    hits=0
    for path in itertools.product(p['step_set'],repeat=p['max_steps']):
        x=y=0
        for dx,dy in path:
            x+=dx;y+=dy
            if (x,y)==(p['target_x'],p['target_y']):hits+=1;break
    q=Fraction(hits,len(p['step_set'])**p['max_steps'])
    return str(q.numerator+q.denominator)

def grant(cards,run_id,task_ids,max_calls):
    grants=[prior.grant(c,run_id,task_ids,max_calls) for c in cards]
    return dict(grants[0],allowed={k:v for g in grants for k,v in g['allowed'].items()})

def account(path,run_id,ph,*,calls,tools,cost,seconds=28800):
    return PersistentBudget(path,run_id=run_id,protocol_hash=ph,max_calls=calls,max_tokens=calls*36864,
        max_tools=tools,max_cost_microusd=cost,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=tools*15000,tool_milliseconds_upper=15000,wall_seconds=seconds)

def preserve_old():
    inherited=read(RUN/'Inherited_Implementation.json')
    for rel,h in inherited['protected_prior_files'].items():
        if digest(REPO/rel)!=h:raise ValueError('PRIOR_RUN_CHANGED:'+rel)
    for rel,h in inherited['actual_source_snapshot'].items():
        if digest(RUN/'prior_source_snapshot'/rel)!=h:raise ValueError('PRIOR_SOURCE_SNAPSHOT_CHANGED:'+rel)

def identities():
    if (RUN/'Artifact_Manifests.json').exists():return read(RUN/'Artifact_Manifests.json')
    preserve_old()
    baseline=freeze_baseline('固定共同求解器与基础库下，加入历史学习产物的增量评价',[],
        stage='Actual no_gold Actor entry constructs no ordinary CodeSkillLibrary or Python executor. Current callable baseline catalog is empty. No existing baseline operation is deleted.',
        increments=[prior.ARTIFACT,B_ID])
    save(RUN/'Baseline_Manifest.json',baseline)
    a=copy.deepcopy(read(prior.RUN/'Artifact_Manifest.json'))
    a.update(baseline_snapshot_id=baseline['snapshot_id'],imported_at='2026-11-21',information_condition='historical failure and correction synthesis; see original source evidence')
    response=read(B_DIR/'code_response.json')
    chain={key:dict(path=str(B_DIR/name),sha256=digest(B_DIR/name)) for key,name in [
        ('analysis_input','analysis_input.json'),('analysis_response','analysis_response.json'),('code_input','code_input.json'),('compiler','compiler.jsonl'),('provider','provider.jsonl')]}
    b=dict(artifact_id=B_ID,artifact_origin='historical_failure_learning',original_source_run='hard140_algorithm_20261028_01',
        information_condition='FC: public task plus true failure analysis, followed by model code generation; not Task-only',
        original_generation_receipt=dict(format='hard140-fc-json-v1',path=str(B_DIR/'code_response.json'),sha256=digest(B_DIR/'code_response.json'),model=response['model'],chain=chain),
        source_evidence_ids=[read(B_DIR/'analysis_input.json')['failure_evidence']['evidence_id']],source_sha256=B_SHA,
        dependency_sha256=fingerprint({}),entry_point='solve',contract_sha256=fingerprint(B_CONTRACT),
        baseline_snapshot_id=baseline['snapshot_id'],baseline_membership='increment',imported_at='2026-11-21',
        source_path=str(B_DIR/'solve.py'),dependencies={},operation_contract=B_CONTRACT,
        source_lineage_ids=['hard140-math-train-counting_and_probability-351'])
    for m in [a,b]:validate_artifact(m,baseline)
    save(RUN/'Artifact_Manifests.json',[a,b])
    save(RUN/'Entry_Fixtures.json',FIXTURES)
    return [a,b]

def prepare():
    manifests=identities();baseline=read(RUN/'Baseline_Manifest.json')
    if (RUN/'prepared.json').exists():return read(RUN/'prepared.json')
    m=manifests[1];b=backend();checks=[]
    for i,params in enumerate(FIXTURES):
        path=RUN/f'preparation/entry_{i}.json'
        if path.exists():checks.append(read(path));continue
        started=path.with_suffix('.started.json')
        if started.exists():raise RuntimeError('UNKNOWN_PREPARATORY_WORKER_NO_REISSUE')
        save(started,dict(parameters=params,source_sha256=B_SHA,worker=b.manifest()))
        began=time.monotonic()
        with b(m['source_path']) as worker:
            raw=worker.call(dict(mode='function',function='solve',args=[params],timeout=5))
        check=dict(parameters=params,result=raw,expected_public=enumerate_hit(params),host_seconds=time.monotonic()-began)
        check['passed']=raw.get('status')=='OK' and raw.get('value')==check['expected_public']
        save(path,check);checks.append(check)
    receipt=dict(kind='frozen-entry-validation-v1',origin='LOCAL_DOCKER',worker_manifest=b.manifest(),checks=checks,
        passed=all(c['passed'] for c in checks),**{k:m[k] for k in ['source_sha256','dependency_sha256','entry_point','contract_sha256']})
    save(RUN/'B_Entry_Validation.json',receipt)
    receipt['receipt_ref']=dict(path=str(RUN/'B_Entry_Validation.json'),sha256=digest(RUN/'B_Entry_Validation.json'))
    save(RUN/'B_Entry_Validation_Ref.json',receipt)
    library=RUN/'development_library'
    acq=AcquisitionScheduler(root=library/'imports',registry=None,primitive_store=PrimitiveStore(str(library/'primitives.json'),str(library/'primitives')),
        sandbox=None,phase='development',max_items=2)
    imported=[acq.import_verified_artifact(x,r,baseline) for x,r in zip(manifests,[read(prior.RUN/'entry_validation_ref.json'),receipt])]
    save(RUN/'Import_Results.json',imported);cards=[x['compiled_operations'][0] for x in imported]
    per=grant(cards,'engineering:artifact-transfer-v2',['public-fixture'],2)
    folder=RUN/'preparation/continuation';ph=fingerprint(per)
    budget=account(folder/'budget.jsonl',per['run_id'],ph,calls=4,tools=2,cost=200000,seconds=3600)
    runtime=FrozenOperationRuntime(cards,permission=per,run_id=per['run_id'],task_id='public-fixture',backend=b,journal=folder/'tools.jsonl',budget=budget)
    outputs=[canonical(dict(action='call',operation_id=cards[1]['primitive_id'],arguments={'parameters':FIXTURES[1]})),canonical(dict(action='final',answer='3',explanation='The returned value is already the requested sum.'))]
    def sender(wire):
        step=len(json.loads(wire['messages'][1]['content'])['transcript']);text=outputs[step]
        return dict(id='MOCK_INTERFACE_ONLY',model='deepseek-flash',choices=[dict(message=dict(content=text),finish_reason='stop')],usage=dict(prompt_tokens=40,completion_tokens=10,total_tokens=50))
    client=DurableSolver(folder,budget,engineering=True,sender=sender,mode='actor_tools_v2')
    ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=POLICY,tools=runtime)
    task=PublicMathTask('public-fixture','From (0,0), choose (1,0) or (-1,0) uniformly for one step. Write the chance of reaching (1,0) as reduced m/n. Find m+n.')
    lock=ctl.solve(task,episode_id='fixture',sequence=0,resume=True)
    assert lock['final_answer']=='3' and lock['model_calls']==2 and lock['operator_events'][0]['value']=='3'
    assert ctl.solve(task,episode_id='fixture',sequence=0,resume=True)==lock
    states=budget.snapshot();assert states['tool_calls']==1 and not states['unknown_or_pending_requests']
    summary=dict(status='OFFLINE_PREPARED',new_model_requests=0,mock_actor_requests=2,teacher_requests=0,new_algorithm_generations=0,
        real_worker_jobs=len(checks)+1,entry_checks_passed=receipt['passed'],actor_continuation_passed=True,ledger=states,
        artifacts=[dict(artifact_id=m['artifact_id'],source_sha256=c['source_sha256'],status=c['status']) for m,c in zip(manifests,cards)],imports=acq.counters())
    save(RUN/'prepared.json',summary);preserve_old();return summary

def catalog():
    cards=[r['compiled_operations'][0] for r in read(RUN/'Import_Results.json')]
    return sorted([dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),contract=c['operation_contracts'][c['helper_name']]) for c in cards],key=lambda c:c['operation_id'])

def freeze_rules():
    acceptance=read(RUN/'acceptance.json');assert acceptance['passed']
    sources={str(p.relative_to(REPO)):digest(p) for p in sorted((REPO/'FlowEvo/src').rglob('*.py'))}
    raw=REPO/'runs/hard140_algorithm_20261028_01/private'
    sources_data=[dict(dataset='EleutherAI/hendrycks_math',revision=read(raw/'dataset_revision.json')['revision'],split='train',
        path=str(p),sha256=__import__('hashlib').sha256(p.read_bytes()).hexdigest()) for p in sorted(raw.glob('*.parquet'))]
    omni=REPO/'datasets/math_olympiad_three_domain200_20261102'
    provenance=read(omni/'protocol.json')['source']
    sources_data.append(dict(dataset='KbsdJames/Omni-MATH',revision=provenance['revision'],path=str(omni/'private/Omni-Math.jsonl'),sha256=provenance['sha256']))
    rules=dict(version='artifact-transfer-v2-rules',policy=asdict(POLICY),system=SYSTEM,scalar_grammar=GRAMMAR,
        scoring=dict(version=SCORER_VERSION,comparison='Exact Fraction; decimals base 10 exactly; no approximate tasks or generic tolerance; explanation ignored'),
        templates_and_core=sources,catalog=catalog(),artifacts_sha256=digest(RUN/'Artifact_Manifests.json'),
        no_learning=True,teacher_requests=0,new_algorithms=0,repeats=2,batch_size=40,order_seed=2026112101,
        bootstrap_seed=2026112102,bootstrap_samples=10000,unit='task average of paired repeats; resample original/template families',
        selection=dict(max_review_per_mechanism=300,natural_targets={'count':60,'first_hit':60,'control_count':24,'control_first_hit':24,'control_other':32},auxiliary={'count':40,'first_hit':40,'controls':40},
            natural_controls_limit='ordinary controls capped at 32; no filling missing mechanism quota with controls',
            seed=2026112103,order='SHA256(selection seed,dataset revision,record id)',
            public_filters={'count':r'(?i)parenthes|bracket|(?:expression|arithmetic).{0,150}(?:distinct|different|maximum|minimum|ways|values)|(?:distinct|different|maximum|minimum).{0,150}(?:expression|arithmetic)',
                'first_hit':r'(?i)random.walk|(?:particle|object|point|walker|robot|ant|frog).{0,200}(?:moves|steps|reaches|hops)|(?:steps|moves).{0,150}(?:equally likely|probability)|(?:coin|toss).{0,150}(?:walk|position|reach)',
                'other':'not matched by either mechanism filter; inspect at most 300 sorted candidates'},
            rules='Review at most first 300 public candidates for each mechanism. Match exact contract and scalar target; no Actor/candidate performance for selection. Exclude known exposure, number-masked duplicates, image/proof/approximate tasks and sealed materials. Unconfirmed original contest lineage is exploratory, never confirmed independent natural.'),
        resources=dict(actor_per_episode=4,tool_per_R_episode=2,input_tokens=32768,output_tokens=4096,wall_seconds=28800,worker_checks_max=40,worker_timeout_seconds=5,
            ledger_rate_microusd_per_million=1200000,ledger_max_per_request_microusd=44237,concurrency=1),
        stop='Unknown send, leakage, identity drift, corrupt state/account, permission violation, exhausted budget/time. Ordinary math failure, tool denial or known Worker error continues.',
        data_sources=sources_data,exposure_policy='Exclude all prior problem/prompt/question texts from runs, reports, experiments and published dataset panels; exclude all frozen sealed roles by identifiers/hashes without running or repurposing their materials; normalize words/numbers and review near matches >=0.85 token overlap.',
        old_run_immutable=True,acceptance_sha256=digest(RUN/'acceptance.json'))
    save(RUN/'Rules_Freeze.json',rules);return rules
