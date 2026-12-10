import json,sys
from pathlib import Path
from .statistics import summarize,cluster_bootstrap,mcnemar_exact
from .state import atomic
from .mock_actor import seal_network
def main():
    out=Path(sys.argv[1]);seal_network();q=json.loads((out/'Dev40_Queue_Identity_Freeze.json').read_text())['queue'];ids=[q[i]['task_id'] for i in range(0,80,2)];checks=[]
    integrity={'no_leakage':True,'no_unresolved_cost':True,'all_isolated':True}
    def result(p0,p1,both,c1):
        old=set(range(p0));new=set(range(both))|set(range(p0,p0+p1-both));rows=[]
        for x in q:
            i=ids.index(x['task_id']);passed=i in (old if x['arm']=='H0' else new);cost=100 if x['arm']=='H0' else c1//40+int(i<c1%40)
            rows.append({**x,'cost':cost,'result':{'state':'COMPLETED','official_outcome':'PASS' if passed else 'FAIL'}})
        return summarize(q,rows,integrity=integrity,draws=100)
    r=result(20,25,17,3250);assert r['joint_engineering_success'];checks.append('exact_85pct_and_65pct_boundaries_inclusive')
    assert not result(20,25,16,3250)['engineering_targets']['retention_at_least_85_percent'];checks.append('below_85pct_rejected')
    assert not result(20,25,17,3251)['engineering_targets']['cost_per_pass_at_most_65_percent'];checks.append('above_65pct_rejected')
    assert not result(20,24,17,3000)['engineering_targets']['net_gain_at_least_5_tasks'];checks.append('four_tasks_not_five_percentage_points')
    r=result(0,5,0,1000);assert r['engineering_targets']['retention_at_least_85_percent'] is None and not r['joint_engineering_success'];checks.append('zero_denominators_explicit_not_silent_success')
    pairs=[{'source_group_id':'A' if i<20 else 'B','H0':{'pass':i<20,'cost':100},'H_auto':{'pass':i>=20,'cost':100}} for i in range(40)]
    b=cluster_bootstrap(pairs,2000,123);assert b['groups']==2 and b['intervals']['delta_rate']['low']==-1 and b['intervals']['delta_rate']['high']==1;checks.append('cluster_sampling_preserves_whole_correlated_groups')
    assert mcnemar_exact(5,0)==.0625 and mcnemar_exact(0,5)==.0625 and mcnemar_exact(6,0)==.03125 and mcnemar_exact(20,20)==1;checks.append('exact_two_sided_binomial_known_values')
    atomic(out/'Statistics_Boundary_Tests.json',{'status':'PASS','tests':[{'test':x,'status':'PASS'} for x in checks],'new_model_api':0,'official_scoring':0});print(json.dumps({'status':'PASS','tests':len(checks),'evidence':str(out/'Statistics_Boundary_Tests.json')}))
if __name__=='__main__':main()
