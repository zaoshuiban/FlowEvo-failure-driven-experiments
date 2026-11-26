"""Preparation and zero-API archive replay for a separate bounded follow-up."""
import argparse
import datetime as dt
import json
import math
from functools import lru_cache
from fractions import Fraction
from pathlib import Path
import prepare_multimechanism_natural as parent
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, MathSourceValidator
from failure_evo.pilot_runtime import IsolatedCodeSandbox, write_json
import acquisition_feedback_checks as checks

REPO = parent.REPO
RUN = REPO/'runs/natural_acquisition_loop_repair_20261123'
OUT = REPO/'reports'/RUN.name
LIVE = RUN/'real_01'
read, sha = parent.read, parent.sha
N = 64312311692944269609355712372657
SOURCES = {'job_1':'omni-row-709','job_2':'omni-row-457','job_3':'omni-row-2363'}


def initialize():
    if not (RUN/'Preservation.json').exists():
        parent.verify()
        paths = [p for root in (parent.RUN, parent.OUT) for p in root.rglob('*') if p.is_file()]
        immutable(RUN/'Preservation.json', dict(files={str(p.relative_to(REPO)):sha(p) for p in paths},
            parent_protocol_sha256=fingerprint(read(parent.RUN/'Freeze.json')),
            parent_closed=True, old_authorization_reusable=False))
        for job, tid in SOURCES.items():
            immutable(RUN/'sources'/f'{job}.json', read(parent.RUN/'learning_sources'/f'{job}.json'))
        immutable(RUN/'Run_Identity.json', dict(run_id=RUN.name, created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
            sources=SOURCES, parent_run=parent.RUN.name, evaluation_actor_requests=0,
            future_selection_started=False, training_reruns=0, hamilton_reruns=0,
            training_reference_permission='New user request sections 4 and 5 permits documented correct training references, counterexamples and recovery steps. Old binary-only records and policies remain unchanged.'))
    return preserve()


def preserve():
    files=read(RUN/'Preservation.json')['files']
    for path,digest in files.items():
        if sha(REPO/path)!=digest:raise ValueError('PARENT_ARCHIVE_DRIFT:'+path)
    parent.audit.preserve()
    return dict(unchanged=True,immediate_parent_files=len(files))


def replay():
    initialize(); rows=[]; unique={}
    for job in SOURCES:
        for attempt in range(2):
            old=parent.LIVE/'learning_jobs'/job/f'attempt_{attempt}'
            dst=RUN/'archive'/job/f'attempt_{attempt}'
            raw=read(old/'Full_Provider_Response.json')
            dst.mkdir(parents=True,exist_ok=True)
            original=old/'Full_Provider_Response.json'
            target=dst/'Full_Provider_Response.json'
            if target.exists():
                if target.read_bytes()!=original.read_bytes():raise ValueError('RAW_COPY_DRIFT')
            else:target.write_bytes(original.read_bytes())
            report=checks.parse_delivery(raw)
            immutable(dst/'Checks.json',report)
            identity=None
            if report.get('identity'):
                candidate=report['candidate']
                old_candidate=read(old/'Original_Candidate.json')
                assert candidate['code'].encode()==old_candidate['code'].encode()
                assert candidate['source_adapter_code'].encode()==old_candidate['source_adapter_code'].encode()
                identity=fingerprint(dict(identity=report['identity'],source_arguments=candidate.get('source_arguments'),
                    source_task=SOURCES[job],dependencies={}))
                unique.setdefault(identity,dict(job_id=job,checks_ref=str(dst/'Checks.json'),origin_refs=[]))['origin_refs'].append(str(old))
            rows.append(dict(job_id=job,attempt=attempt,original_ref=str(original),raw_file_sha256=sha(original),
                checks_ref=str(dst/'Checks.json'),parse=report['parse'],
                validation_identity=identity,diagnostic_allowed=report['diagnostic_execution_allowed'],
                source_allowed=report['source_execution_allowed'],
                python_bytes_unchanged=bool(identity)))
    result=dict(rows=rows,unique_candidates=list(unique.values()),complete_json=sum(x['parse']['status']=='PASS' for x in rows),
        invalid_json=sum(x['parse']['status']!='PASS' for x in rows),all_valid_python_bytes_preserved=True,new_model_requests=0)
    immutable(RUN/'Archive_Replay.json',result)
    return result


def factor_reference(n):
    original=n;factors=[];d=2
    while d*d<=n:
        e=0
        while n%d==0:n//=d;e+=1
        if e:factors.append([d,e])
        d+=1
    if n>1:factors.append([n,1])
    assert math.prod(p**e for p,e in factors)==original
    assert all(all(p%d for d in range(2,math.isqrt(p)+1)) for p,e in factors)
    return factors


def grid_matching(n):
    """Enumerate edge coverings, rather than the candidate's scalar recurrence."""
    size=2*n
    @lru_cache(None)
    def cover(mask):
        if mask==(1<<size)-1:return 1
        i=next(i for i in range(size) if not mask>>i&1)
        return sum(cover(mask|(1<<i)|(1<<j)) for j in range(size)
            if not mask>>j&1 and abs(i//n-j//n)+abs(i%n-j%n)==1)
    return cover(0)


def hotel_assignments(n):
    size=2*n
    @lru_cache(None)
    def assign(i,used):
        if i==size:return 1
        return sum(assign(i+1,used|(1<<j)) for j in range(size)
            if not used>>j&1 and abs(i//n-j//n)+abs(i%n-j%n)==1)
    return assign(0,0)


def references():
    path=RUN/'Training_References.json'
    if path.exists():return read(path)
    factors=factor_reference(N)
    assert factors==[[200131,1],[200153,1],[200159,1],[200171,1],[200177,1],[200183,1]]
    assert [v for v in range(200131,200184) if all(v%d for d in range(2,math.isqrt(v)+1))]==[p for p,e in factors]
    matching={str(n):grid_matching(n) for n in (0,1,2,8)}
    hotel=hotel_assignments(8);assert hotel==matching['8']**2==1156
    body=dict(reference_code_ref=str(Path(__file__).resolve()),reference_code_sha256=sha(Path(__file__)),
        provenance='Independent host reference; no candidate imported or executed here; only these three exposed training sources.',
        job_1=dict(source_integer=N,factors=factors,sum_primes=sum(p for p,e in factors),
            method='Integer trial division to reduced sqrt, primality by all divisors <=isqrt(p), exact product and consecutive-prime interval.',
            old_claimed_factor_product=math.prod([199999,200003,200009,200017,200023,200029]),
            small={str(n):factor_reference(n) for n in (1,12,72,97,14,143)}),
        job_2=dict(one_direction=matching,full_source=hotel,
            method='Memoized enumeration of disjoint grid edges for one matching; separately enumerate injective destinations for all 16 guests.',
            composition='Checkerboard colors force black->white and white->black bijections. Each direction is a perfect matching; choices are independent, so full count is the square of the one-direction count.',
            actual_supported_scope='2xn grid special case; not arbitrary allowed-pair matrices'),
        job_3=dict(source_answer=str(Fraction(2,3)*Fraction(15,31)+Fraction(1,3)*Fraction(30,31)),
            method='Let d=#(+3)-#(+7); position=5*steps-2*d. First noninitial multiple of5 is first d=0 or +/-5. At d=0 position is a multiple of10; at +/-5 it is an odd multiple of5. Gambler-ruin exact geometric sums give 15/31 after +3 and 30/31 after +7.',
            mixture='(2/3)*(15/31)+(1/3)*(30/31)=20/31',
            initial_state='0 has no coin. Absorption test applies only after at least one jump.'))
    immutable(path,body);return body


def archive_cases():
    return dict(job_1=[
        dict(label='complete',arguments=dict(n=12,bound=10),expected=[[2,2],[3,1]]),
        dict(label='repeated',arguments=dict(n=72,bound=10),expected=[[2,3],[3,2]]),
        dict(label='prime',arguments=dict(n=97,bound=100),expected=[[97,1]]),
        dict(label='factor_above_bound',arguments=dict(n=14,bound=5),expected_error='ValueError',unsupported=True),
        dict(label='residual_composite',arguments=dict(n=143,bound=5),expected_error='ValueError',unsupported=True),
        dict(label='unit',arguments=dict(n=1,bound=2),expected=[])],
        job_2=[dict(label='n_'+str(n),arguments=dict(n=n),expected=grid_matching(n)) for n in (0,1,2,8)])


def parameter_call(validator,candidate,identity,case,job,folder):
    path=folder/(case['label']+'.json')
    if path.exists():
        stored=read(path)
        if stored['case']!=case or stored['candidate_identity']!=identity:raise ValueError('PARAMETER_REPLAY_DRIFT')
        return stored
    contract=candidate['operations'][identity['entry_point']]
    try:checks.check_arguments(case['arguments'],contract,identity['parameter_names'])
    except (ValueError,TypeError,KeyError) as exc:
        result=dict(case=case,candidate_identity=identity,status='GUARD_REJECTED',passed=False,
            executed=False,reason=str(exc),provenance='contract/resource guard; no Worker execution')
        immutable(path,result);return result
    args=[case['arguments'][n] for n in identity['parameter_names']]
    code=('from flowevo_skills import learned_op\nimport json\n'
          'try:\n    value = learned_op(*'+repr(args)+')\n'
          '    print(json.dumps({"returned": value}))\n'
          'except Exception as exc:\n    print(json.dumps({"error_type": type(exc).__name__, "error": str(exc)[:512]}))\n')
    raw=validator.execute(code,validator.bundle(candidate,identity),job,case['label'])
    output=None
    if raw['passed']:
        try:output=checks.strict_parse(raw['stdout'])
        except (ValueError,TypeError):pass
    if 'expected_error' in case:
        ok=isinstance(output,dict) and output.get('error_type')==case['expected_error']
    else:
        ok=output=={'returned':case['expected']}
    status=('VERIFIED' if ok else 'RESULT_MISMATCH' if isinstance(output,dict) and 'returned' in output
            else 'EXECUTION_TIMEOUT' if raw.get('timeout') else 'EXECUTION_ERROR')
    result=dict(case=case,candidate_identity=identity,status=status,passed=ok,executed=True,output=output,
        execution=raw,provenance='Real isolated Worker; expected value/error from independent reviewed reference or documented unsupported contract.')
    if isinstance(output,dict) and isinstance(output.get('returned'),list) and 'n' in case['arguments'] and 'bound' in case['arguments']:
        fs=output['returned']
        try:result['factor_invariants']=dict(product_restores_input=math.prod(p**e for p,e in fs)==case['arguments']['n'],
             all_claimed_primes=all(type(p) is int and p>=2 and all(p%d for d in range(2,math.isqrt(p)+1)) for p,e in fs))
        except (TypeError,ValueError):result['factor_invariants']=dict(product_restores_input=False,all_claimed_primes=False)
    immutable(path,result);return result


def sandbox_for(root,budget,deadline):
    root.mkdir(parents=True,exist_ok=True)
    box=IsolatedCodeSandbox(image=read(parent.RUN/'Freeze.json')['worker']['image'],budget=budget,root=root,
                           timeout_seconds=5,absolute_deadline=deadline)
    refs=references()
    answers={'omni-row-709':str(refs['job_1']['sum_primes']),'omni-row-457':str(refs['job_2']['full_source']),
             'omni-row-2363':refs['job_3']['source_answer']}
    return MathSourceValidator(sandbox=box,private_reference=lambda tid:answers[tid],root=root)


def diagnose():
    replay();refs=references()
    if (RUN/'Archive_Diagnostics.json').exists():return read(RUN/'Archive_Diagnostics.json')
    plan=dict(phase='archive_diagnostic',max_workers=12,max_models=0,timeout_seconds=5,
        cases=archive_cases(),hotel_source_adapter=True,factor_source='GUARD_REJECTED; no range mutation',
        bigint_transport_fixture=True,deadline='2026-11-26T15:59:59+00:00',
        checker_sha256=sha(Path(checks.__file__)),driver_sha256=sha(Path(__file__)),
        archive_sha256=sha(RUN/'Archive_Replay.json'),reference_sha256=sha(RUN/'Training_References.json'))
    immutable(RUN/'Offline_Plan.json',plan)
    budget=parent.prior.old.account(RUN/'offline/budget.jsonl',RUN.name+':offline',fingerprint(plan),calls=0,tools=12,cost=0,seconds=7200)
    validator=sandbox_for(RUN/'offline/execution',budget,plan['deadline']);results={}
    for item in read(RUN/'Archive_Replay.json')['unique_candidates']:
        job=item['job_id'];checked=read(item['checks_ref']);candidate=checked['candidate'];identity=checked['identity']
        if not checked['diagnostic_execution_allowed']:continue
        rows=[parameter_call(validator,candidate,identity,c,job,RUN/'offline'/job) for c in plan['cases'][job]]
        if checked['source_execution_allowed']:
            source=validator.source(read(RUN/'sources'/f'{job}.json'),candidate,identity,job,RUN/'offline'/job)
        else:source=dict(status='NOT_EXECUTED',reason=checked['checks']['source_arguments'],provenance='Guard rejection; no source Worker')
        results[job]=dict(identity=identity,all_origin_refs=item['origin_refs'],parameters=rows,source=source)
    # Engineering transport fixture, explicitly not a learned program or source execution.
    code='import json\nvalue=json.loads('+repr(canonical(dict(n=N)))+')["n"]\nprint(json.dumps({"n":value,"text":str(value),"type":type(value).__name__}))\n'
    raw=validator.execute(code,dict(modules={},entries={},card_names={}), 'engineering','bigint_json_roundtrip')
    expected=dict(n=N,text=str(N),type='int')
    lossless=raw['passed'] and json.loads(raw['stdout'])==expected
    immutable(RUN/'offline/Bigint_Transport.json',dict(passed=lossless,expected=expected,execution=raw,
        meaning='Host JSON -> existing isolated Python Worker -> host JSON; does not change the old contract or promise factorization.'))
    if not lossless:raise ValueError('BIGINT_TRANSPORT_NOT_LOSSLESS')
    result=dict(jobs=results,worker_calls=budget.tool_calls,new_model_requests=0,
        distinct_candidates_executed=len(results),bigint_transport_verified=lossless,
        scoring='Source adapter answer locked before full-source reference comparison. No result is copied to the old run.')
    immutable(RUN/'Archive_Diagnostics.json',result);preserve();return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['initialize','replay','diagnose','verify'])
    args=parser.parse_args()
    result={'initialize':initialize,'replay':replay,'diagnose':diagnose,'verify':preserve}[args.command]()
    print(json.dumps({k:v for k,v in result.items() if k not in {'rows','unique_candidates','jobs'}},ensure_ascii=False,indent=2))
