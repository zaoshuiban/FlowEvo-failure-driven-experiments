"""Independent fixed absorption package evaluation; closed pair panel is read-only."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from types import SimpleNamespace

import prepare_zero_free_transfer as pair
import zero_free_transfer_run as pair_driver
import prepare_absorption_supplement as acquisition
import natural_failure_data as data
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library

origin = pair.origin
REPO = pair.REPO
RUN = REPO / 'runs/frozen_absorption_transfer_20261125'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
read, sha, POLICY = pair.read, pair.sha, pair.POLICY
DEADLINE = '2026-11-30T15:59:59+00:00'
CODE_SHA = 'ef5ebc03312137a9409ebd5d3018085ba602db741f1b480a6dcfec53a784d330'
HINT = r'(?is)(?=.*(?:probab|chance|random|fair|biased))(?=.*(?:walk|jump|hop|move|step|land|reach|arriv|first|stop|until|multiple|divisible))'

def base(): return read(RUN / 'Baseline/Cards.json')
def added(): return read(RUN / 'Increment/Cards.json')
def cards(group): return base() + added() if group == 'R' else base()
def catalog(group): return origin.p.prior.catalog(cards(group))

def initialize():
    if (RUN / 'Selection_Initialization.json').exists(): return verify_initial()
    pair_plan = pair_driver.verify()
    acquisition.verify()  # hashes only; does not query or resend the old unknown request
    closed = read(pair.RUN / 'postrun/Closure.json')
    assert closed['status'] == 'COMPLETE' and closed['episodes'] == 30
    assert read(acquisition.RUN / 'postrun/Closure.json')['status'] == 'COMPLETE'
    learned = read(acquisition.RUN / 'Qualified_Draft_Manifest.json')['artifacts']
    assert len(learned) == 1 and learned[0]['qualified']
    card = learned[0]['card']
    folder = acquisition.LIVE / 'jobs/absorption/attempt_0'
    checked = read(folder / 'Checks.json'); candidate = checked['candidate']
    assert card['source_sha256'] == sha(card['code_path']) == CODE_SHA == checked['identity']['source_sha256']
    assert candidate['code'].encode() == Path(card['code_path']).read_bytes()
    assert origin.p.prior.catalog(pair.base()) == origin.p.prior.catalog(acquisition.base())
    for name, cs in [('Baseline', acquisition.base()), ('Increment', [card])]:
        immutable(RUN / name / 'Cards.json', copy_library(cs, RUN / name))
    immutable(RUN / 'Baseline_Manifest.json', dict(cards=base(), catalog=catalog('B'),
        same_five_tool_catalog_as_pair=True, excludes_new_pair_absorption_and_754=True))
    immutable(RUN / 'Frozen_Delivery.json', candidate)
    immutable(RUN / 'Frozen_Knowledge.json', dict(
        presentation=read(pair.RUN / 'Frozen_Knowledge.json')['presentation'],
        operation_name=candidate['entry_point'], operation_id=card['primitive_id'],
        contract=candidate['operations'][candidate['entry_point']], usage_guide=candidate['usage_guide'],
        original_learning_reason=candidate['reason'], original_research_note=candidate['research_note']))
    immutable(RUN / 'Artifact_Manifest.json', dict(identity=checked['identity'], card=added()[0],
        original_response_ref=str(folder / 'Full_Provider_Response.json'), validation_ref=str(folder / 'Validation.json'),
        compiled_ref=str(folder / 'Compiled_Call.json'), original_permission='TRAINING_DEVELOPMENT_DRAFT',
        new_permission='R only, exact frozen evaluation IDs; no global activation', source_adapter_not_dispatched=True,
        frozen_knowledge_sha256=fingerprint(read(RUN / 'Frozen_Knowledge.json')),
        scope='Two positive jumps1..1000, probability numerator0..1000/denominator1..1000, numerator<=denominator; periods2..12 with success a greater multiple of stop; initial0 empty. Exact first-hit success probability string.'))
    pair_result = read(pair.RUN / 'postrun/Final_Result.json')
    immutable(RUN / 'Two_Panel_Status.json', dict(
        pair=dict(run_id=pair.RUN.name, protocol_sha256=fingerprint(pair_plan), status='COMPLETE_NO_RERUN',
            source_sha256=pair.CODE_SHA, result_ref=str(pair.RUN / 'postrun/Final_Result.json'),
            report_ref=str(pair.OUT / 'Zero_Free_Transfer_Result.md'), tasks=10, episodes=30,
            source_families=1, independent_natural_tasks=0, groups=pair_result['groups'],
            comparisons=pair_result['comparisons'], strata=pair_result['strata'], new_requests_this_stage=0),
        absorption=dict(run_id=RUN.name, status='PREPARING_NEW_INDEPENDENT_PANEL', source_sha256=CODE_SHA,
            teacher_requests=0, inherited_budget=0),
        old_absorption_unknown=dict(run_id=origin.RUN.name, status='PRESERVED_WITHOUT_NEW_LOOKUP',
            request_id=acquisition.OLD_ID, reserve_usd=.345811), no_reopening_1216_or_754=True))
    protected = {str(f.relative_to(REPO)): sha(f) for root in (pair.RUN, pair.OUT, acquisition.RUN, acquisition.OUT)
                 for f in root.rglob('*') if f.is_file() and f.suffix != '.lock'}
    immutable(RUN / 'Preservation.json', protected)
    source_files = read(pair.RUN / 'Selection_Rules.json')['sources']
    assert all(sha(s['path']) == s['sha256'] for s in source_files)
    designs = [
        dict(id='abs-complement', kind='CONTROLLED_STRUCTURE', structure='complement_event', kernels=[[[2,5],['1/3','2/3'],4,8]]),
        dict(id='abs-reward', kind='CONTROLLED_STRUCTURE', structure='expected_terminal_reward', kernels=[[[1,3],['2/5','3/5'],4,12]], rewards=[9,2]),
        dict(id='abs-at-least-one', kind='CONTROLLED_STRUCTURE', structure='independent_repetitions', kernels=[[[2,3],['1/2','1/2'],4,8]], repetitions=2),
        dict(id='abs-posterior', kind='CONTROLLED_STRUCTURE', structure='posterior_hidden_mechanism', kernels=[[[2,5],['1/2','1/2'],3,6],[[1,2],['2/3','1/3'],3,6]], prior='1/2'),
        dict(id='abs-exactly-one', kind='CONTROLLED_STRUCTURE', structure='two_distinct_processes', kernels=[[[1,3],['1/4','3/4'],3,6],[[2,5],['3/4','1/4'],4,8]]),
        dict(id='abs-direct', kind='PARAMETER_VARIANT', structure='direct_probability', kernels=[[[2,5],['2/5','3/5'],3,6]]),
        dict(id='abs-control-jump-count', kind='CONTROLLED_BOUNDARY', structure='expected_number_of_jumps', raw=dict(steps=[2,5],probabilities=['1/2','1/2'],stop=3)),
        dict(id='abs-control-occupied-start', kind='CONTROLLED_BOUNDARY', structure='nonempty_initial_position', raw=dict(steps=[3,7],probabilities=['2/3','1/3'],stop=5,success=10,initial_absorbing=True)),
        dict(id='abs-control-left-right', kind='CONTROLLED_BOUNDARY', structure='signed_steps_finite_boundaries', raw=dict(start=1,boundaries=[0,3],steps=[-1,1],probabilities=['1/2','1/2'])),
        dict(id='abs-control-deadline', kind='CONTROLLED_BOUNDARY', structure='finite_jump_horizon', raw=dict(steps=[2,3],probabilities=['1/2','1/2'],stop=4,success=8,horizon=3)),
    ]
    rules = dict(version='absorption-fixed-bounded-natural-screen-v1', sources=source_files, seed=RUN.name,
        maximum_source_rows=12000, maximum_full_related_reviews=100, public_regex=HINT,
        order='sha256(canonical([seed,revision,task_id])) ascending',
        search_end='One pass over exactly five pinned accessible files, at most100 complete public candidates; no web problem search or pool expansion.',
        exposure='Exclude known exposed/reserved IDs, exact normalized text, masked-number families and masked4gram Jaccard>=0.85; source2363 and its known variants excluded from natural tasks.',
        inclusion='Complete public question, exact reliable scalar reference, independent mathematical applicability to the unchanged operation. Review actual start/event/jumps/periods. Known source or rewrite never independent natural. Preserve any original-contest lineage uncertainty.',
        natural_cap=8, related_cap=8, control_cap=4, total_cap=12,
        natural_preference='Admit qualifying natural records first in fixed order, one per known/normalized family. Never select by Actor/candidate output.',
        fallback='Add up to6 predeclared relevant controlled probes in listed order until related count8; keep4 fixed controls. With zero natural use exactly6related+4controls, not12. At least2 postprocessing structures whenever controlled transfer is used.',
        controlled_designs=designs, controlled_ancestor='derived:omni-row-2363',
        answer_equal_to_20_31_not_excluded=True, no_actor_or_candidate_execution_for_selection=True)
    immutable(RUN / 'Selection_Rules.json', rules)
    immutable(RUN / 'Price_Precheck.json', dict(checked_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        model='deepseek-flash', listed_version='DeepSeek-V4.1-Flash-1017',
        input_peak_uncached_usd_per_million=.30, output_peak_usd_per_million=1.20,
        usage_estimates_not_invoices=True, no_teacher=True))
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    immutable(RUN / 'Selection_Initialization.json', dict(files=files, rules_sha256=fingerprint(rules),
        prepared_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), natural_pool_not_yet_screened=True))
    return verify_initial()

def verify_initial():
    init=read(RUN / 'Selection_Initialization.json')
    for rel,h in init['files'].items(): assert sha(RUN/rel)==h,rel
    for rel,h in read(RUN/'Preservation.json').items(): assert sha(REPO/rel)==h,rel
    for c in base()+added(): assert sha(c['code_path'])==c['source_sha256']
    return init

def candidates():
    verify_initial()
    if (RUN/'selection/Public_Candidates.json').exists(): return read(RUN/'selection/Counts.json')
    import multimechanism_panel as m
    from unittest.mock import patch
    with patch.object(m,'p',SimpleNamespace(REPO=REPO,RUN=RUN,prior=SimpleNamespace(RUN=origin.ORIGINAL),read=read,sha=sha)):
        m.exposure_snapshot()
    texts=set(read(RUN/'private/Exposure_Texts.json'));ids=set(read(RUN/'private/Exposure_Ids.json'))
    masks={data.mask(x) for x in texts};near=data.NearIndex()
    for t in sorted(texts):near.add(t,'old:'+fingerprint(t))
    rules=read(RUN/'Selection_Rules.json');eligible=[];funnel=[];n=0
    import pyarrow.parquet as pq
    for source in rules['sources']:
        f=Path(source['path']);assert sha(f)==source['sha256']
        rows=pq.read_table(f).to_pylist() if f.suffix=='.parquet' else [json.loads(s) for s in f.read_text().splitlines()]
        for i,row in enumerate(rows):
            n+=1;assert n<=rules['maximum_source_rows']
            tid=f'math-train-{f.stem}-{i}' if f.suffix=='.parquet' else f'omni-row-{i}'
            text=row['problem'];reason=None
            if tid in ids or 'hard140-'+tid in ids or data.norm(text) in texts or 'hash:'+fingerprint(text) in ids:reason='EXPOSED_OR_RESERVED'
            elif data.mask(text) in masks:reason='EXPOSED_PARAMETER_FAMILY'
            elif near.match(text):reason='EXPOSED_NEAR_FAMILY'
            elif not re.search(HINT,text):reason='OUTSIDE_FIXED_PUBLIC_HINT'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|shown below|pictured|figure|prove|approximate|nearest|following choices)\b',text):reason='MATERIAL_OR_SCALAR_UNSUPPORTED'
            if reason:funnel.append(dict(task_id=tid,reason=reason));continue
            ref=data.reference(row['solution'] if f.suffix=='.parquet' else '\\boxed{'+row['answer']+'}')
            if not ref:funnel.append(dict(task_id=tid,reason='NO_RELIABLE_SCALAR'));continue
            eligible.append((dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),dataset=source['dataset'],revision=source['revision'],source_file=str(f),source_sha256=source['sha256'],row=i,original_source=row.get('source'),family_id='text-family:'+fingerprint(data.mask(text)),kind='NATURAL',lineage='ORIGINAL_CONTEST_LINEAGE_UNCONFIRMED',order_key=fingerprint([rules['seed'],source['revision'],tid])),dict(gold_answer=ref['canonical_answer'],original_solution=row['solution'])))
    out=[];refs={};seen=set();within=data.NearIndex()
    for meta,ref in sorted(eligible,key=lambda x:x[0]['order_key']):
        if meta['family_id'] in seen or within.match(meta['problem']):funnel.append(dict(task_id=meta['task_id'],reason='WITHIN_POOL_FAMILY_DUPLICATE'));continue
        if len(out)>=100:funnel.append(dict(task_id=meta['task_id'],reason='REVIEW_LIMIT_NOT_ASSESSED'));continue
        seen.add(meta['family_id']);within.add(meta['problem'],meta['task_id']);out.append(meta);refs[meta['task_id']]=ref
    from collections import Counter
    immutable(RUN/'selection/Public_Candidates.json',out)
    immutable(RUN/'selection/private/References.json',refs)
    immutable(RUN/'selection/Funnel.json',funnel)
    counts=dict(source_rows_scanned=n,eligible_before_dedup=len(eligible),full_review_candidates=len(out),exclusions=dict(Counter(x['reason'] for x in funnel)),candidate_executions=0,model_requests=0,search_closed=True)
    immutable(RUN/'selection/Counts.json',counts);return counts

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','candidates','verify_initial','panel','acceptance','freeze','verify','run']);parser.add_argument('--authorization',type=Path);a=parser.parse_args()
    if a.command=='panel':
        import absorption_transfer_panel as module
        value=module.prepare()
    elif a.command=='acceptance':
        import absorption_transfer_runtime as module
        value=module.acceptance()
    elif a.command in {'freeze','verify','run'}:
        import absorption_transfer_run as module
        value=getattr(module,a.command)(a.authorization) if a.command=='run' else getattr(module,a.command)()
    else:value=globals()[a.command]()
    print(canonical(value))
