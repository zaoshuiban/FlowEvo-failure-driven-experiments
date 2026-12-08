"""Offline historical development comparison; full frozen denominator retained."""
import collections
from prepare_compiled_v31 import ROOT,OUT,REPORT,read,save,digest,canonical


def summarize():
    panel=read(OUT/'Panels.private.json');baseline=read(OUT/'Historical_Direct_Reference.json')
    old={r['task_id']:r for r in baseline['rows']};rows=[]
    for tid in panel['ids']:
        p=OUT/'live/episodes'/tid;f=p/'.private/Result.json';r=read(f) if f.exists() else None
        state='NOT_STARTED' if not p.exists() else 'INCOMPLETE'
        if r:
            state=r['score']['verdict'] if r['status']=='LOCKED_UNSCORED' or r['score']['verdict'] in ('INCOMPLETE','UNVERIFIED') else 'FAIL_NO_SUBMIT'
        usage=collections.Counter();cost=cache=0
        for response in sorted((p/'router').glob('*/response_*.json')):
            u=read(response)['usage'];i,o=u['prompt_tokens'],u['completion_tokens'];hit=u.get('prompt_cache_hit_tokens',0)
            usage.update(requests=1,input_tokens=i,output_tokens=o,cache_hit_tokens=hit,cache_miss_tokens=i-hit)
            cost+=i*.3/1e6+o*1.2/1e6;cache+=hit*.006/1e6+(i-hit)*.3/1e6+o*1.2/1e6
        local=read(p/'Local_Dispatches.json') if (p/'Local_Dispatches.json').exists() else []
        rows.append({'task_id':tid,'state':state,'historical_direct_state':old[tid]['state'],
            'route':r.get('route') if r else None,'fallback_started':r.get('fallback_started',False) if r else False,
            'reason':r.get('reason') if r else None,**dict(usage),'all_miss_usd':cost,'cache_peak_usd':cache,
            'local_dispatches':len(local),'local_capabilities':dict(collections.Counter(x['capability'] for x in local)),
            'local_seconds':sum(x.get('elapsed_seconds',0) for x in local),
            'actor_wall_seconds':r.get('actor_wall_seconds',0) if r else 0,
            'evidence':str(f.relative_to(ROOT)) if f.exists() else None})
    counts=collections.Counter(x['state'] for x in rows);unresolved=sum(counts[x] for x in ['INCOMPLETE','UNVERIFIED','NOT_STARTED'])
    resolved={'PASS','FAIL','FAIL_NO_SUBMIT'}
    gain=sum(x['state']=='PASS' and x['historical_direct_state']!='PASS' for x in rows)
    loss=sum(x['state'] in resolved and x['state']!='PASS' and x['historical_direct_state']=='PASS' for x in rows)
    retained=sum(x['state']=='PASS' and x['historical_direct_state']=='PASS' for x in rows)
    cost=sum(x['all_miss_usd'] for x in rows);reduction=1-cost/baseline['all_miss_usd']
    passed=not unresolved and retained>=18 and gain-loss>=0 and reduction>=.65
    result={'rows':rows,'planned_tasks':40,'states':dict(counts),'unresolved':unresolved,'success':counts['PASS'],
        'gains_vs_historical':gain,'losses_vs_historical':loss,'retained_historical_success':retained,
        'historical_success_retention':retained/19,'all_miss_usd':cost,'cache_peak_usd':sum(x['cache_peak_usd'] for x in rows),
        'cost_reduction_vs_historical':reduction,'Actor_requests':sum(x.get('requests',0) for x in rows),
        'Teacher':0,'Future_started':False,'scope':'EXPOSED_DEVELOPMENT_HISTORICAL_COMPARISON',
        'decision':'INCOMPLETE' if unresolved else 'DEVELOPMENT_SIGNAL_PENDING_IDENTITY_AUDIT' if passed else 'CRITERIA_NOT_MET',
        'independent_generalization':'NOT_ESTIMABLE','same_batch_causal_claim':False}
    save(OUT/'live/Result.json',result)
    lines=['# Compiled-v3.1 开发复验结果','',
        f"状态：{result['decision']}。{40-unresolved}/40题取得确定结果；PASS {counts['PASS']}/40。",'',
        f"对历史Direct新增成功{gain}，损失成功{loss}；保留{retained}/19，费用估算${cost:.6f}。Teacher0，Future未启动。",'',
        '历史对照不属于同批配对实验，不支持独立泛化或纯路由因果结论；未完成导致少花费不算效率收益。','',
        '| 题目 | 历史Direct | Router | 路径 | 请求 | all-miss USD |','|---|---|---|---|---:|---:|']
    for x in rows:lines.append(f"| {x['task_id']} | {x['historical_direct_state']} | {x['state']} | {x['route']} | {x.get('requests',0)} | {x['all_miss_usd']:.6f} |")
    REPORT.mkdir(exist_ok=True);(REPORT/'Result.md').write_text('\n'.join(lines)+'\n')
    return result


if __name__=='__main__':print(canonical({k:v for k,v in summarize().items() if k!='rows'}))
