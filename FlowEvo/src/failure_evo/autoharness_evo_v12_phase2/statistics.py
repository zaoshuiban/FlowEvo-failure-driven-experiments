"""Fixed-denominator paired statistics; integer engineering targets, not p-hacking."""
import math,random,collections
def mcnemar_exact(b,c):
    if type(b)!=int or type(c)!=int or min(b,c)<0:raise ValueError('DISCORDANT_COUNTS')
    n=b+c
    return min(1.0,2*sum(math.comb(n,k) for k in range(min(b,c)+1))/(2**n)) if n else 1.0
def system_outcome(result):
    label=result.get('official_outcome')
    if result.get('state')=='NOT_EXECUTED':return 'NOT_EXECUTED'
    if label=='PASS':return 'VERIFIED_PASS'
    if label in ('FAIL','NOT_SCORED'):return 'KNOWN_SYSTEM_FAIL'
    if result.get('state')=='INCOMPLETE' and result.get('recovery_dispatches')==1 and result.get('isolation_confirmed'):return 'KNOWN_SYSTEM_FAIL'
    return 'SCORE_UNKNOWN'
def _quantile(values,q):
    if not values:return None
    v=sorted(values);p=(len(v)-1)*q;i=int(p);return v[i]+(v[min(i+1,len(v)-1)]-v[i])*(p-i)
def _metrics(pairs):
    p0=sum(x['H0']['pass'] for x in pairs);p1=sum(x['H_auto']['pass'] for x in pairs)
    both=sum(x['H0']['pass'] and x['H_auto']['pass'] for x in pairs)
    c0=sum(x['H0']['cost'] for x in pairs);c1=sum(x['H_auto']['cost'] for x in pairs)
    return {'delta_rate':(p1-p0)/len(pairs),'retention':both/p0 if p0 else None,'cost_per_pass_ratio':(c1*p0)/(c0*p1) if p0 and p1 and c0 else None}
def cluster_bootstrap(pairs,draws=10000,seed=20261209):
    groups=collections.defaultdict(list)
    for x in pairs:groups[x['source_group_id']].append(x)
    keys=sorted(groups);rng=random.Random(seed);values={k:[] for k in ('delta_rate','retention','cost_per_pass_ratio')}
    for _ in range(draws):
        sample=[p for key in rng.choices(keys,k=len(keys)) for p in groups[key]]
        for k,v in _metrics(sample).items():
            if v is not None:values[k].append(v)
    return {'method':'paired source_group cluster resampling with replacement; percentile CI linear quantiles','draws':draws,'seed':seed,'groups':len(keys),'intervals':{k:{'low':_quantile(v,.025),'high':_quantile(v,.975),'defined_draws':len(v)} for k,v in values.items()},'undefined_ratio_draws_note':'Intervals for ratios condition on defined denominators; report defined_draws, never impute zero.'}
def summarize(queue,rows,*,integrity,draws=10000):
    from .binding import validate_queue
    validate_queue(queue);by={}
    for x in rows:
        key=(x['task_id'],x['arm'])
        if key in by:raise ValueError('DUPLICATE_RESULT')
        by[key]=x
    expected={(x['task_id'],x['arm']) for x in queue}
    if set(by)-expected:raise ValueError('OUTSIDE_QUEUE')
    complete=[];arms={a:{'outcomes':collections.Counter(),'system_outcomes':collections.Counter(),'pass':0,'cost_microusd':0} for a in ('H0','H_auto')}
    for q in queue:
        x=by.get((q['task_id'],q['arm']));result=x['result'] if x else {'state':'NOT_EXECUTED','official_outcome':'UNVERIFIED'}
        label=result.get('official_outcome');assert label in ('PASS','FAIL','NOT_SCORED','UNVERIFIED')
        system=system_outcome(result);a=arms[q['arm']];a['outcomes'][label]+=1;a['system_outcomes'][system]+=1;a['pass']+=label=='PASS';a['cost_microusd']+=x['cost'] if x else 0
        complete.append({**q,'official_outcome':label,'system_outcome':system,'conservative_pass':int(label=='PASS'),'administrative_terminal':x is not None,'cost_microusd':x['cost'] if x else 0})
    pairs=[]
    for i in range(0,80,2):
        a,b=complete[i:i+2];p={'source_group_id':a['source_group_id']}
        for x in (a,b):p[x['arm']]={'pass':x['conservative_pass'],'cost':x['cost_microusd'],'system':x['system_outcome']}
        pairs.append(p)
    cells=lambda ps:{'both_pass':sum(p['H0']['pass'] and p['H_auto']['pass'] for p in ps),'H0_only':sum(p['H0']['pass'] and not p['H_auto']['pass'] for p in ps),'H_auto_only':sum(not p['H0']['pass'] and p['H_auto']['pass'] for p in ps),'neither_pass':sum(not p['H0']['pass'] and not p['H_auto']['pass'] for p in ps)}
    table=cells(pairs);known=[p for p in pairs if all(p[a]['system'] in ('VERIFIED_PASS','KNOWN_SYSTEM_FAIL') for a in arms)]
    p0=arms['H0']['pass'];p1=arms['H_auto']['pass'];c0=arms['H0']['cost_microusd'];c1=arms['H_auto']['cost_microusd'];r=table['both_pass']
    safe=all(integrity.get(k) is True for k in ('no_leakage','no_unresolved_cost','all_isolated')) and len(rows)==80 and len(known)==40
    targets={'net_gain_at_least_5_tasks':p1-p0>=5,'retention_at_least_85_percent':20*r>=17*p0 if p0 else None,'cost_per_pass_at_most_65_percent':100*c1*p0<=65*c0*p1 if p0>0 and p1>0 and c0>0 else False,'no_leakage_unknown_or_unexecuted':safe}
    for a in arms:
        v=arms[a];v['outcomes']=dict(v['outcomes']);v['system_outcomes']=dict(v['system_outcomes']);v['denominator']=40;v['pass_rate']=v['pass']/40;v['usd_per_pass']=v['cost_microusd']/1e6/v['pass'] if v['pass'] else None
        verified=v['outcomes'].get('PASS',0)+v['outcomes'].get('FAIL',0);v['verified_only_descriptive']={'denominator':verified,'pass_rate':v['pass']/verified if verified else None}
    return {'planned_episodes':80,'executed_episodes':len(rows),'arms':arms,'fixed_denominator':40,'net_gain_tasks':p1-p0,'delta_percentage_points':(p1-p0)*2.5,'retained_successes':r,'retention_denominator':p0,'paired_table':table,'both_known_system_outcome_pairs':len(known),'both_known_paired_table':cells(known),'mcnemar_exact_two_sided_p':mcnemar_exact(table['H0_only'],table['H_auto_only']),'cluster_bootstrap_95':cluster_bootstrap(pairs,draws),'engineering_targets':targets,'joint_engineering_success':all(v is True for v in targets.values()),'statistical_significance_separate':True,'episode_outcomes':complete,'invoice_actual':None,'cost_basis':'supplier usage settled at frozen peak uncached rates; not a verified supplier invoice'}
