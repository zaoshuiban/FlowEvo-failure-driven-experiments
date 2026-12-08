"""Offline complete-denominator summaries; no model or scorer calls."""
import collections
import math
import random
import statistics
from pathlib import Path
import prepare_compiled_v2 as prep
from prepare_compiled_v2 import ROOT,OUT,REPORT,read,save,digest


def distribution(values):
    if not values:return None
    v=sorted(values)
    return {'mean':statistics.mean(v),'median':statistics.median(v),
            'p90_nearest_rank':v[math.ceil(.9*len(v))-1],'maximum':v[-1]}


def totals(rows):
    counts=collections.Counter(x['state'] for x in rows)
    keys=['requests','input_tokens','output_tokens','cache_hit_tokens','cache_miss_tokens',
          'all_miss_usd','cache_peak_usd','bash_executions','bash_wall_seconds','actor_wall_seconds']
    r={k:sum(x[k] for x in rows) for k in keys}
    r.update(tasks=len(rows),states=dict(counts),total_tokens=r['input_tokens']+r['output_tokens'],
             USD_per_PASS=r['all_miss_usd']/counts['PASS'] if counts['PASS'] else None,
             per_task_distributions={k:distribution([x[k] for x in rows if x['state']!='NOT_STARTED'])
                                     for k in ['requests','all_miss_usd','actor_wall_seconds','bash_wall_seconds']})
    return r


def pair_stats(rows):
    direct={x['task_id']:x for x in rows if x['arm']=='B_DIRECT'}
    compiled={x['task_id']:x for x in rows if x['arm']=='B_COMPILED_V2'}
    assert direct.keys()==compiled.keys()
    pairs=[]
    resolved={'PASS','FAIL','FAIL_NO_SUBMIT','FAIL_NO_FINISH'}
    for tid in direct:
        a,b=direct[tid],compiled[tid]
        complete=a['state'] in resolved and b['state'] in resolved
        category=('BOTH_PASS' if a['state']==b['state']=='PASS' else 'COMPILED_ONLY' if b['state']=='PASS'
                  else 'DIRECT_ONLY' if a['state']=='PASS' else 'BOTH_FAIL') if complete else 'UNRESOLVED'
        pairs.append({'task_id':tid,'group_id':a['group_id'],'direct':a['state'],'compiled':b['state'],
                      'category':category,'complete':complete})
    c=collections.Counter(x['category'] for x in pairs);n=len(pairs)
    net=c['COMPILED_ONLY']-c['DIRECT_ONLY']
    r={'tasks':n,'source_groups':len({x['group_id'] for x in pairs}),'counts':dict(c),'pairs':pairs,
       'net_success_complete_pairs':net,'complete_pair_count':n-c['UNRESOLVED'],
       'net_success_missing_bounds':[net-c['UNRESOLVED'],net+c['UNRESOLVED']],
       'Direct_success_retention':c['BOTH_PASS']/(c['BOTH_PASS']+c['DIRECT_ONLY']) if c['BOTH_PASS']+c['DIRECT_ONLY'] else None,
       'FAIL_NO_FINISH_rescued':sum(x['direct']=='FAIL_NO_FINISH' and x['compiled']=='PASS' for x in pairs),
       'FAIL_NO_FINISH_count':sum(x['direct']=='FAIL_NO_FINISH' for x in pairs)}
    r['FAIL_NO_FINISH_rescue_rate']=r['FAIL_NO_FINISH_rescued']/r['FAIL_NO_FINISH_count'] if r['FAIL_NO_FINISH_count'] else None
    r['bootstrap95_pp']=None
    if n and not c['UNRESOLVED']:
        groups=collections.defaultdict(list)
        for x in pairs:groups[x['group_id']].append(int(x['compiled']=='PASS')-int(x['direct']=='PASS'))
        groups=list(groups.values());rng=random.Random(20261207);draws=[]
        for _ in range(10000):
            values=[v for g in rng.choices(groups,k=len(groups)) for v in g]
            draws.append(100*sum(values)/len(values))
        draws.sort();r['bootstrap95_pp']=[draws[249],draws[9749]]
    ds=totals(list(direct.values()));cs=totals(list(compiled.values()))
    r['arms']={'B_DIRECT':ds,'B_COMPILED_V2':cs}
    r['resource_reductions']={k:(1-cs[k]/ds[k] if ds[k] else None) for k in
                             ['total_tokens','all_miss_usd','cache_peak_usd','actor_wall_seconds','requests']}
    return r


def summarize(phase):
    panels=read(OUT/'Panels.private.json');root=OUT/'live'/phase;rows=[]
    for item in panels['schedules'][phase]:
        tid,arm=item['task_id'],item['arm'];p=root/arm/tid;f=p/'.private/Result.json'
        record=read(f) if f.exists() else None
        if not record:state='INCOMPLETE' if p.exists() else 'NOT_STARTED'
        elif record['status']=='LOCKED_UNSCORED':state=record['score']['verdict']
        elif record['status']=='INCOMPLETE':state='INCOMPLETE'
        else:state='FAIL_NO_FINISH' if arm=='B_DIRECT' else 'FAIL_NO_SUBMIT'
        u=collections.Counter();all_miss=cache=0
        for resp in sorted((p/'episode').glob('response_*.json')):
            raw=read(resp);v=raw['usage'];i,o=v['prompt_tokens'],v['completion_tokens'];hit=v.get('prompt_cache_hit_tokens',0)
            u.update(requests=1,input_tokens=i,output_tokens=o,cache_hit_tokens=hit,cache_miss_tokens=i-hit)
            all_miss+=i*.3/1e6+o*1.2/1e6;cache+=hit*.006/1e6+(i-hit)*.3/1e6+o*1.2/1e6
        bash=0;wall=0
        for receipt in (p/'container').glob('tool_*/Receipt.json'):
            v=read(receipt)
            if v.get('executed',True):bash+=1;wall+=v.get('elapsed_seconds',0)
        events=read(p/'episode/Controller_Events.json') if (p/'episode/Controller_Events.json').exists() else []
        rejection=sum(x['event']=='compile_parse_error' for x in events)
        violations=0
        if arm=='B_COMPILED_V2' and record and record['status']=='LOCKED_UNSCORED':
            violations=int(not(record.get('exit_code')==0 and record.get('fresh_output') is True and record.get('execution_decision')=='SUBMIT'))
            last=next((x for x in reversed(events) if x['event']=='compile_execute' and x['kind']=='workflow'),{})
            violations+=int(not(last.get('fresh') and last.get('readable') and last.get('exit_code')==0))
        row={**item,'group_id':panels['tasks'][tid]['group_id'],
             'historical_stratum':panels['tasks'][tid].get('historical_stratum','D20'),
             'state':state,'stop_reason':record.get('reason') if record else None,
             **{k:u[k] for k in ['requests','input_tokens','output_tokens','cache_hit_tokens','cache_miss_tokens']},
             'all_miss_usd':all_miss,'cache_peak_usd':cache,'bash_executions':bash,'bash_wall_seconds':wall,
             'actor_wall_seconds':record.get('actor_wall_seconds',0) if record else 0,
             'delivery_rejections':rejection,'submit_boundary_violations':violations,
             'no_fresh_output_detections':sum(x['event']=='compile_execute' and x.get('kind')=='workflow' and not x.get('fresh') for x in events),
             'evidence_path':str(f.relative_to(ROOT)) if f.exists() else None}
        rows.append(row)
    arms={a:totals([x for x in rows if x['arm']==a]) for a in sorted({x['arm'] for x in rows})}
    result={'phase':phase,'rows':rows,'arms':arms,'planned':len(rows),
        'processed':sum(x['state']!='NOT_STARTED' for x in rows),
        'unresolved':sum(x['state'] in ('NOT_STARTED','INCOMPLETE','UNVERIFIED') for x in rows),
        'Teacher':0,'Future_started':False,'scope':'EXPOSED_DEVELOPMENT_REPLICATION'}
    if phase=='stage3':
        result['comparisons']={'all40':pair_stats(rows),
            'historical37':pair_stats([x for x in rows if x['historical_stratum']=='historical_remaining_37']),
            'historical3':pair_stats([x for x in rows if x['historical_stratum']=='historically_exposed_3'])}
        primary=result['comparisons']['historical37'];red=primary['resource_reductions']
        passed=(result['unresolved']==0 and primary['net_success_complete_pairs']>=-1
            and (primary['Direct_success_retention'] or 0)>=.9
            and red['total_tokens'] is not None and red['total_tokens']>=.75
            and red['all_miss_usd'] is not None and red['all_miss_usd']>=.75
            and sum(x['submit_boundary_violations'] for x in rows)==0)
        result['decision']='DEVELOPMENT_CRITERIA_MET' if passed else 'INCOMPLETE' if result['unresolved'] else 'CRITERIA_NOT_MET'
        result['unexposed_generalization']='NOT_ESTIMABLE'
        result['formal_noninferiority']='NOT_ESTABLISHED_BY_POINT_THRESHOLDS'
    save(root/'Result.json',result)
    save(root/'Completion.json',{'processed_all':result['processed']==len(rows),'resolved_all':result['unresolved']==0,
                                 'unresolved':result['unresolved'],'Future_started':False})
    return result


def finalize():
    sha=prep.verify();s2=summarize('stage2');gate=read(OUT/'live/stage2/Gate.json') if (OUT/'live/stage2/Gate.json').exists() else None
    s3=summarize('stage3') if (OUT/'live/stage3/Started.json').exists() else None
    lines=['# Compiled-v2 可靠性与已曝光开发复验结果','',
           '**Dev40 已在旧实验完整曝光；本轮不支持未曝光泛化结论。Teacher 0，Future196 未启动。**','',
           'Stage2：'+str(s2['arms']['B_COMPILED_V2']['states'])+'；闸门：'+str(gate),'']
    if s3:
        lines+=['| 分层 | Direct PASS | Compiled-v2 PASS | 仅Compiled成功 | 仅Direct成功 | 净变化 | 保留率 |',
                '|---|---:|---:|---:|---:|---:|---:|']
        for name,c in s3['comparisons'].items():
            a=c['arms'];d=a['B_DIRECT']['states'].get('PASS',0);v=a['B_COMPILED_V2']['states'].get('PASS',0)
            lines.append(f"| {name} | {d}/{c['tasks']} | {v}/{c['tasks']} | {c['counts'].get('COMPILED_ONLY',0)} | {c['counts'].get('DIRECT_ONLY',0)} | {c['net_success_complete_pairs']} | {c['Direct_success_retention']} |")
        lines+=['',f"事前判据：{s3['decision']}。主分层探索性95%区间（百分点）：{s3['comparisons']['historical37']['bootstrap95_pp']}。",'',
                '| 组别 | 请求 | 输入/输出tokens | all-miss USD | 缓存峰价估计USD | bash次数/秒 | Actor墙钟秒 |',
                '|---|---:|---:|---:|---:|---:|---:|']
        for arm,x in s3['arms'].items():
            lines.append(f"| {arm} | {x['requests']} | {x['input_tokens']}/{x['output_tokens']} | {x['all_miss_usd']:.6f} | {x['cache_peak_usd']:.6f} | {x['bash_executions']}/{x['bash_wall_seconds']:.3f} | {x['actor_wall_seconds']:.3f} |")
        lines+=['','逐题状态：','','| 题目 | 历史层 | Direct | Compiled-v2 |','|---|---|---|---|']
        for pair in s3['comparisons']['all40']['pairs']:
            lines.append(f"| {pair['task_id']} | {'3' if pair['task_id'] in prep.OLD3 else '37'} | {pair['direct']} | {pair['compiled']} |")
    else:lines+=['Stage3 未启动；不是0/40成功。D20未放行时按协议停止，不修改提示、换题或追加重复。','']
    lines+=['','全部正式PASS只来自冻结官方评分。Compiled-v2仅exit0＋本轮新写出的可读工件进入SUBMIT；失败工件仍保全但不计正式成功。',
        '成本为实际usage按冻结峰值费率估算，不是最终发票。计时包含API等待；bash时间嵌套于episode墙钟，不能相加。未完成导致的少请求不解释为效率收益。',
        '同批交错减少时序混淆，不保证模型输出确定性。历史37/3均为本轮已曝光材料；达到点估计门槛也不构成正式非劣效或独立泛化证明。',
        f'冻结SHA：`{sha}`。旧冻结源码、评分、账本与历史预留身份核对通过；没有转入旧余额。',
        '资源分布、配对明细、未完成影响范围见机器Result.json；Future仅核验封存清单与分割元信息，没有读取其题面、工作簿或答案。']
    REPORT.mkdir(exist_ok=True);(REPORT/'Result.md').write_text('\n'.join(lines)+'\n')
    save(OUT/'Completion.json',{'stage2_gate':gate,'stage3_started':bool(s3),
        'stage3_resolved_all':bool(s3 and s3['unresolved']==0),'decision':s3['decision'] if s3 else 'STAGE2_STOP',
        'Teacher':0,'Future_started':False,'old_records_unchanged':True,'protocol_sha256':sha})
    print(str(REPORT/'Result.md'))


if __name__=='__main__':finalize()
