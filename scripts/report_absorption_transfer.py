"""Complete frozen absorption report and read-only two-panel synthesis."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import datetime as dt
import json

import audit_absorption_transfer as audit
import absorption_transfer_run as driver
import prepare_absorption_transfer as p
import continue_absorption_not_sent as continuation
from reasoning_gap_references import coin_reference
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json

def build():
    a=audit.build();plan=driver.verify();supplement=continuation.verify()
    assert len(a['records'])==30 and len(a['wire_proofs'])==120
    assert all(e['status'] in {'PASS','FAIL'} and len(e['usage'])==4 for e in a['records'])
    assert not a['budget']['unknown_or_pending_requests'] and a['budget']['calls']==120
    expected={x['episode_id']+f'/s{i}' for x in p.read(p.RUN/'Schedule.json') for i in range(4)}
    expected.remove(continuation.OLD_ID);expected.add(continuation.NEW_ID)
    assert set(a['network_sends'])==expected and len(a['network_sends'])==len(expected)
    assert a['resource_costs']['prepared_payloads']==121
    assert set(a['resource_costs']['proven_not_sent'])=={continuation.OLD_ID}
    notes=p.read(p.RUN/'postrun/Host_Call_Notes.json');semantic=[]
    manifest=p.read(p.RUN/'Artifact_Manifest.json')
    for e in a['records']:
        e['new_skill_knowledge_delivered']=e['group'] in {'D','R'}
        e['new_skill_registered']=e['group']=='R'
        e['new_skill_selected']=bool(e['calls'])
        e['new_skill_executed']=any(c['executed'] for c in e['calls'])
        e['selection_reason']='NOT_EXPLICITLY_STATED' if not e['calls'] else 'OBSERVED_CALL'
        for call in e['calls']:
            assert e['group']=='R' and call['source_sha256']==p.CODE_SHA and call['worker_status']=='OK'
            args=call['arguments'];prob=Fraction(args['prob_a_num'],args['prob_a_den'])
            ref=coin_reference([args['step_a'],args['step_b']],[str(prob),str(1-prob)],args['small_coin_period'],args['large_coin_period'])
            assert Fraction(call['returned']['value'])==Fraction(ref['answer'])
            assert call['followup_request_ids']
            review=notes['calls'][e['task_id']]
            c=dict(call,task_id=e['task_id'],group=e['group'],**review)
            c.update(semantic_review='COMPLETE',parameter_schema_and_declared_range_valid=True,
                parameter_meaning_valid=review.get('parameter_meaning_valid',True),
                return_correctness_under_function_contract='PASS',independent_reference=ref,
                independent_reference_source=str(p.REPO/'scripts/reasoning_gap_references.py'),
                independent_reference_source_sha256=p.sha(p.REPO/'scripts/reasoning_gap_references.py'),
                dependency_sha256=manifest['identity']['dependency_sha256'],
                registered_entry=manifest['identity']['entry_point'],source_module_ref=manifest['card']['code_path'],
                complete_task_verdict=e['status'],complete_final_answer=e['answer'],
                raw_response_archive=str(Path(e['folder'])/'requests.jsonl'),
                pure_code_causal_effect='NOT_IDENTIFIED_BY_SINGLE_TRAJECTORY_OR_ENTRY_AVAILABILITY_COMPARISON')
            semantic.append(c)
            call.update(semantic_review='COMPLETE',semantic_review_ref=str(p.RUN/'postrun/Semantic_Call_Review.json'),
                        parameter_meaning_valid=c['parameter_meaning_valid'],correct_full_target_use=c['correct_full_target_use'],
                        return_correctness_under_function_contract='PASS')
        if e['group']=='R' and not e['calls']:
            e['observed_uncalled_behavior']=notes['uncalled'][e['task_id']]
        e['semantic_review_ref']=str(p.RUN/'postrun/Semantic_Call_Review.json')
    assert len(semantic)==5 and sum(c['correct_full_target_use'] for c in semantic)==3
    assert sum(c['parameter_meaning_valid'] for c in semantic)==4
    controls=dict(frozen_control_tasks=4,new_skill_calls=1,task_precondition_misuses=['abs-control-occupied-start'],
        R_vs_B_losses=['abs-control-occupied-start','abs-control-deadline'],D_vs_B_losses=[],
        uncalled_native_error='abs-control-deadline',
        no_automatic_misuse_label_from_call_alone=True,
        explanation='One actual call violates the task initial-condition mapping; the other control loss is an uncalled path-enumeration omission. Both remain in the frozen main panel.')
    a.update(semantic_calls=semantic,control_review=controls,semantic_review_required=False,
        classification='CONTROLLED_STRUCTURE_COMPOSITION_AND_BOUNDARY_TRANSFER',all_planned_units_processed=True,
        all_episodes_complete=True,missing=0,not_started=0,unverified=0,
        continuation_sha256=fingerprint(supplement),new_learning_requests=0,
        conclusion='B10,D10,R7; no accuracy gains,3 paired losses.5 correct contract-level executions,3 correct target uses. Weighted usage estimate slightly lower with R, but lower accuracy; no natural-transfer estimate.')
    write_json(p.RUN/'postrun/Semantic_Call_Review.json',dict(calls=semantic,controls=controls,uncalled_R=notes['uncalled'],new_models=0,new_workers=0,new_scores=0))
    write_json(p.RUN/'postrun/Final_Result.json',a);write_json(p.OUT/'Absorption_Transfer_Result.json',a)
    immutable(p.RUN/'postrun/Closure.json',dict(run_id=p.RUN.name,status='COMPLETE_WITH_AUTHORIZED_PROVEN_NOT_SENT_CONTINUATION',
        protocol_sha256=a['protocol_sha256'],continuation_sha256=fingerprint(supplement),episodes=30,
        all_planned_units_processed=True,all_episodes_complete=True,missing=0,unverified=0,
        actor_sends=120,prepared_payloads=121,proven_not_sent=1,unknown_sends=0,formal_workers=5,preparation_workers=4,
        worker_calls=9,formal_host_scores=30,preparation_fixture_scores=3,teacher_requests=0,
        usage_cost_estimate_usd=a['resource_costs']['peak_uncached_usage_usd'],ledger_reserved_or_charged_usd=3.081061,
        cost_cap_usd=6,new_separate_continuation_budget=0,original_wall_deadline_utc=supplement['original_wall_deadline_utc'],clock_reset=False,
        original_not_sent_preserved=True,old_unknown_reserve_usd=.345811,old_unknown_unchanged=True,
        source_sha256=p.CODE_SHA,source_and_frozen_assets_unchanged=True,closed_pair_not_rerun=True,
        result_ref=str(p.RUN/'postrun/Final_Result.json')))
    pair=p.read(p.pair.RUN/'postrun/Final_Result.json');panels={'pair':pair,'absorption':a}
    combined=dict(role='DESCRIPTIVE_SYNTHESIS_OF_TWO_SEPARATELY_FROZEN_CONTROLLED_PANELS',
        panels={k:dict(run_id=v['run_id'],protocol_sha256=v['protocol_sha256'],groups=v['groups'],strata=v['strata'],comparisons=v['comparisons'],
            source_families=1,natural_tasks=0,tasks=10,episodes=30,result_ref=str((p.pair.RUN if k=='pair' else p.RUN)/'postrun/Final_Result.json')) for k,v in panels.items()},
        tasks=20,episodes=60,known_source_families=2,independent_natural_tasks=0,natural_transfer='NOT_ESTIMABLE',
        groups={g:dict(Counter(e['status'] for v in panels.values() for e in v['records'] if e['group']==g)) for g in ('B','D','R')},
        comparisons={name:dict(Counter(x['outcome'] for v in panels.values() for x in v['pairs'] if x['comparison']==name)) for name in ('R-B','D-B','R-D')},
        new_model_sends_this_stage=120,closed_pair_model_sends_reused_as_evidence=120,combined_model_sends=240,
        combined_usage_cost_estimate_usd=pair['resource_costs']['peak_uncached_usage_usd']+a['resource_costs']['peak_uncached_usage_usd'],
        no_pooled_budget=True,no_population_effect_estimate=True,no_failure_selection_advantage_claim=True)
    write_json(p.RUN/'postrun/Two_Panel_Final_Result.json',combined)
    return a,combined

if __name__=='__main__':
    a,c=build();print(json.dumps(dict(absorption={g:v['outcomes'] for g,v in a['groups'].items()},combined=c['groups'],comparisons=c['comparisons']),ensure_ascii=False))
