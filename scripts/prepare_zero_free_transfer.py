"""Frozen zero-free pair package transfer, separate from absorption recovery."""
import argparse
import datetime as dt
import json
import math
import re
from pathlib import Path
from dataclasses import asdict
from types import SimpleNamespace

import prepare_reasoning_gap_acquisition as origin
import natural_failure_data as data
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library

REPO=origin.REPO
RUN=REPO/'runs/frozen_zero_free_transfer_20261125'
OUT=REPO/'reports'/RUN.name
LIVE=RUN/'real_01'
read,sha=origin.read,origin.sha
POLICY=origin.p.POLICY
DEADLINE='2026-11-30T15:59:59+00:00'
CODE_SHA='7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf'
HINT=r'(?is)(digit.{0,180}(?:zero|non.?zero)|(?:zero|non.?zero).{0,180}digit|zero.free|no\s+0)'

def base():return read(RUN/'Baseline/Cards.json')
def added():return read(RUN/'Increment/Cards.json')
def cards(group):return base()+added() if group=='R' else base()
def catalog(group):return origin.p.prior.catalog(cards(group))

def initialize():
    if (RUN/'Selection_Initialization.json').exists():return verify_initial()
    origin.verify()
    assert read(origin.RUN/'postrun/Closure.json')['qualified_count']==1
    result=read(origin.LIVE/'jobs/digits/Result.json');card=result['card']
    attempt=origin.LIVE/'jobs/digits/attempt_0'
    checked=read(attempt/'Checks.json');candidate=checked['candidate']
    assert sha(card['code_path'])==CODE_SHA==checked['identity']['source_sha256']
    assert candidate['code'].encode()==Path(card['code_path']).read_bytes()
    for name,cs in [('Baseline',origin.base()),('Increment',[card])]:
        immutable(RUN/name/'Cards.json',copy_library(cs,RUN/name))
    immutable(RUN/'Baseline_Manifest.json',dict(cards=base(),catalog=catalog('B'),
        role='SAME_CURRENT_FIVE_TOOL_BASELINE_AS_SOURCE_ACTOR_CHECK',includes_new_pairs=False))
    immutable(RUN/'Frozen_Delivery.json',candidate)
    # Identical substantive text in D/R; availability is determined only by catalog.
    knowledge=dict(presentation='Frozen skill knowledge only. This entry does not register a callable tool. Only operation IDs present in the actual catalog are callable.',
        operation_name=candidate['entry_point'],operation_id=card['primitive_id'],
        contract=candidate['operations'][candidate['entry_point']],usage_guide=candidate['usage_guide'],
        original_learning_reason=candidate['reason'],original_research_note=candidate['research_note'])
    immutable(RUN/'Frozen_Knowledge.json',knowledge)
    oldfiles=[origin.RUN/'Freeze.json',origin.RUN/'Baseline_Manifest.json',origin.RUN/'Qualified_Draft_Manifest.json',
        origin.RUN/'Training_Reference_Disclosure.json',origin.RUN/'postrun/Closure.json',
        origin.LIVE/'budget.jsonl',origin.OUT/'Reasoning_Gap_Final_Result.md']
    oldfiles += [x for x in attempt.rglob('*') if x.is_file()]
    immutable(RUN/'Preservation.json',{str(f.relative_to(REPO)):sha(f) for f in oldfiles if f.suffix!='.lock'})
    immutable(RUN/'Artifact_Manifest.json',dict(identity=checked['identity'],card=added()[0],
        original_response_ref=str(attempt/'Full_Provider_Response.json'),source_validation_ref=str(attempt/'Validation.json'),
        compiled_ref=str(attempt/'Compiled_Call.json'),original_permission='SOURCE_DEVELOPMENT_ONLY',
        new_permission='Exact new panel IDs, R only, no global activation',
        frozen_knowledge_sha256=fingerprint(knowledge),source_adapter_not_dispatched=True,
        scope='Ordered positive integer pairs summing to raw total2..1000000, no decimal zero digits. No extension to other digit constraints, bases, addend counts or general digit DP.'))
    sources=read(REPO/'runs/frozen_754_transfer_20261124/Selection_Rules.json')['sources']
    assert all(sha(s['path'])==s['sha256'] for s in sources)
    rules=dict(version='zero-free-bounded-natural-screen-v1',sources=sources,seed=RUN.name,
        maximum_source_rows=12000,maximum_full_related_reviews=32,public_regex=HINT,
        order='sha256(canonical([seed,revision,task_id])) ascending',
        search_end='One scan of the five existing pinned files, then at most32 related full reviews; no web problem search or source expansion.',
        exposure='Exclude known exposed/reserved IDs, exact normalized text, masked-number families and masked4gram Jaccard>=0.85. Old source and8 parameter cases remain exposed.',
        natural_inclusion='Complete exact scalar question with independently justified valid use of this exact zero-free ordered positive sum count, within original bounds. Related vocabulary alone is insufficient.',
        natural_family='One per known/normalized problem family. Preserve unresolved original-contest or translation lineage.',
        natural_target_cap=2,related_cap=8,control_cap=4,total_cap=12,
        controlled_fallback='Six predeclared relevant structural probes and four controls, plus at most2 qualifying natural records. Direct count alone is PARAMETER_VARIANT; five others are CONTROLLED_STRUCTURE. No result-based substitution.',
        fixed_constructed_designs=[
          dict(id='pair-direct-2025',kind='PARAMETER_VARIANT',structure='direct_count',total=2025),
          dict(id='pair-conditional-137',kind='CONTROLLED_STRUCTURE',structure='conditional_uniform_split',total=137),
          dict(id='pair-unordered-246',kind='CONTROLLED_STRUCTURE',structure='unordered_distinct',total=246),
          dict(id='pair-independent-345',kind='CONTROLLED_STRUCTURE',structure='independent_uniform_draws',total=345),
          dict(id='pair-two-stages',kind='CONTROLLED_STRUCTURE',structure='independent_joint_count',totals=[203,507]),
          dict(id='pair-alternative-totals',kind='CONTROLLED_STRUCTURE',structure='disjoint_total_union',totals=[309,411]),
          dict(id='control-three-addends',kind='CONTROLLED_BOUNDARY',structure='three_positive_addends',total=25),
          dict(id='control-octal',kind='CONTROLLED_BOUNDARY',structure='base8_instead_of_decimal',total=50),
          dict(id='control-forbid-seven',kind='CONTROLLED_BOUNDARY',structure='additional_forbidden_digit',total=73),
          dict(id='control-zeros-allowed',kind='CONTROLLED_BOUNDARY',structure='ordinary_positive_pairs',total=314)],
        family_note='All constructed tasks are known derivatives of the learned sum-pair predicate, not independent natural source families. Structural subfamilies and shared ancestor both recorded.',
        no_candidate_execution_for_references=True,no_actor_before_freeze=True)
    immutable(RUN/'Selection_Rules.json',rules)
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    immutable(RUN/'Selection_Initialization.json',dict(files=files,rules_sha256=fingerprint(rules),
        prepared_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),natural_pool_not_yet_screened=True))
    return verify_initial()

def verify_initial():
    origin.verify()
    init=read(RUN/'Selection_Initialization.json')
    for rel,h in init['files'].items():assert sha(RUN/rel)==h,rel
    for rel,h in read(RUN/'Preservation.json').items():assert sha(REPO/rel)==h,rel
    for c in base()+added():assert sha(c['code_path'])==c['source_sha256']
    return init

def candidates():
    verify_initial();dest=RUN/'selection/Public_Candidates.json'
    if dest.exists():return read(RUN/'selection/Counts.json')
    import multimechanism_panel as m
    m.p=SimpleNamespace(REPO=REPO,RUN=RUN,prior=SimpleNamespace(RUN=origin.ORIGINAL),read=read,sha=sha)
    m.exposure_snapshot()
    texts=set(read(RUN/'private/Exposure_Texts.json'));ids=set(read(RUN/'private/Exposure_Ids.json'))
    masks={data.mask(t) for t in texts};near=data.NearIndex()
    for t in sorted(texts):near.add(t,'old:'+fingerprint(t))
    rules=read(RUN/'Selection_Rules.json');funnel=[];eligible=[];n=0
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
            elif re.search(r'(?i)\[asy\]|<img|\b(diagram|shown below|pictured|figure|prove|approximate|nearest)\b',text):reason='MATERIAL_OR_SCALAR_UNSUPPORTED'
            if reason:funnel.append(dict(task_id=tid,reason=reason));continue
            ref=data.reference(row['solution'] if f.suffix=='.parquet' else '\\boxed{'+row['answer']+'}')
            if not ref:funnel.append(dict(task_id=tid,reason='NO_RELIABLE_SCALAR'));continue
            eligible.append((dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),dataset=source['dataset'],revision=source['revision'],source_file=str(f),source_sha256=source['sha256'],row=i,original_source=row.get('source'),family_id='text-family:'+fingerprint(data.mask(text)),kind='NATURAL',lineage='ORIGINAL_CONTEST_LINEAGE_UNCONFIRMED',order_key=fingerprint([rules['seed'],source['revision'],tid])),dict(gold_answer=ref['canonical_answer'],original_solution=row['solution'])))
    out=[];refs={};seen=set();within=data.NearIndex()
    for meta,ref in sorted(eligible,key=lambda x:x[0]['order_key']):
        if meta['family_id'] in seen or within.match(meta['problem']):funnel.append(dict(task_id=meta['task_id'],reason='WITHIN_POOL_FAMILY_DUPLICATE'));continue
        if len(out)>=32:funnel.append(dict(task_id=meta['task_id'],reason='REVIEW_LIMIT_NOT_ASSESSED'));continue
        seen.add(meta['family_id']);within.add(meta['problem'],meta['task_id']);out.append(meta);refs[meta['task_id']]=ref
    from collections import Counter
    immutable(dest,out);immutable(RUN/'selection/private/References.json',refs);immutable(RUN/'selection/Funnel.json',funnel)
    counts=dict(source_rows_scanned=n,eligible_before_dedup=len(eligible),full_review_candidates=len(out),exclusions=dict(Counter(x['reason'] for x in funnel)),candidate_executions=0,model_requests=0,search_closed=True)
    immutable(RUN/'selection/Counts.json',counts);return counts

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','candidates','verify_initial','freeze','verify','run','report']);parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command in {'freeze','verify','run','report'}:
        import zero_free_transfer_run as driver
        value=getattr(driver,args.command)(args.authorization) if args.command=='run' else getattr(driver,args.command)()
    else:value=globals()[args.command]()
    print(canonical(value))
