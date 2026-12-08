"""Two-model, one-completion natural computational probe using existing transport."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import argparse
import fcntl
import json
import re
import statistics
import sys
import time

import prepare_deepseek_hard_compute_comparison as data
import continue_siliconflow_qwen35_probe as recovery
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.deadline_transport import post_with_deadline, receipt_at, LIMITS
from failure_evo.network_transport import DEFAULT_POLICY, SendUnknown, DefinitelyNotSent
from failure_evo.model_api import configured_api_key
from failure_evo.math_acquisition import immutable

REPO=data.REPO
RUN=data.RUN
LIVE=RUN/'real_01'
read=data.read
sha=data.sha
SYSTEM=('Solve the mathematical problem using only your own reasoning and mental calculation. '
        'No external tools, code execution, calculator, internet or retrieved library are available. '
        'Do not merely provide code or an algorithm: compute the complete requested answer. '
        'Check all conditions and any final conversion. You may explain your work in ordinary text. '
        'End your response with exactly one final line: FINAL_ANSWER: followed by the decimal integer answer. '
        'Do not put a formula, Markdown, units or commentary on that final line. '
        'There is one response opportunity and no correction feedback.')
CONFIGS={
    'flash':dict(model='deepseek-flash',thinking={'type':'disabled'},reasoning_effort='none',temperature=0.0,stream=False,max_tokens=32768),
    'pro':dict(model='deepseek-v4-pro',thinking={'type':'enabled'},reasoning_effort='high',stream=False,max_tokens=32768),
}
MODEL_IDENTITIES={'flash':{'deepseek-flash','DeepSeek-V4.1-Flash-1017'},'pro':{'deepseek-v4-pro','DeepSeek-V4-Pro-0813'}}
PEAK_RATES={'flash':[300000,1200000],'pro':[1320000,3960000]}
PRICES={'flash':dict(hit=.006,miss=.3,output=1.2),'pro':dict(hit=.044,miss=1.32,output=3.96)}
NETWORK=dict(DEFAULT_POLICY,response_timeout_seconds=300)
INPUT_UPPER=16384
OUTPUT_UPPER=32768
WALL_SECONDS=14400
ABSOLUTE_DEADLINE='2026-12-02T15:59:59+00:00'


def wire(task,group):
    body=dict(CONFIGS[group],messages=[dict(role='system',content=SYSTEM),dict(role='user',content=task['problem'])])
    assert len(canonical(body).encode())+256<=INPUT_UPPER
    return body


def extract(content,finish):
    if not isinstance(content,str) or not content.strip(): return None,'NO_FINAL_CONTENT'
    if finish!='stop': return None,'GENERATION_NOT_STOPPED_NORMALLY'
    text=content.strip();lines=text.splitlines()
    matches=re.findall(r'^FINAL_ANSWER:\s*([+-]?\d+)\s*$',text,re.M)
    end=re.fullmatch(r'FINAL_ANSWER:\s*([+-]?\d+)',lines[-1].strip())
    if len(matches)!=1 or not end: return None,'FINAL_ANSWER_LINE_INVALID'
    if len(end[1])>256:return None,'ANSWER_TOO_LONG'
    return str(int(end[1])),None


def acceptance():
    tasks=read(RUN/'Tasks.json');schedule=read(RUN/'Schedule.json')
    assert len(tasks)==36 and len(schedule)==72 and len({x['request_id'] for x in schedule})==72
    assert extract('Work\nFINAL_ANSWER: 005','stop')==('5',None)
    assert extract('The answer is5','stop')[0] is None
    assert extract('FINAL_ANSWER: 5\nFINAL_ANSWER: 6','stop')[0] is None
    assert extract('FINAL_ANSWER: 5','length')[0] is None
    assert extract(None,'length')[0] is None
    for task in tasks:
        f,p=wire(task,'flash'),wire(task,'pro')
        assert f['messages']==p['messages'] and f['max_tokens']==p['max_tokens']==32768
        assert 'tools' not in f and 'tools' not in p
        assert f['thinking']=={'type':'disabled'} and p['thinking']=={'type':'enabled'} and p['reasoning_effort']=='high'
        assert 'temperature' not in p
    checks=['same_public_messages_and_generation_cap','actual_pro_thinking_high_in_wire',
            'flash_original_nonthinking_configuration','no_tools_or_reference_fields_in_projection',
            'single_explicit_final_answer_no_prose_or_reasoning_field_rescue','all72_unique_ids_and_fixed_balanced_order',
            'existing_durable_transport_and_bounded_unknown_continuation_reused']
    transport=REPO/'runs/siliconflow_qwen35_train_probe_continuation_01_20261201/Acceptance.json'
    old=read(transport);assert old['passed']
    for name,h in old['sources'].items():assert sha(REPO/name)==h
    result=dict(passed=True,checks=checks,new_model_requests=0,new_network_requests=0,worker_calls=0,
                reused_fault_injection_evidence=str(transport.relative_to(REPO)),reused_evidence_sha256=sha(transport),
                validation_scope='New wire/projection/parser unit checks; previously tested transport faults not reexecuted.')
    immutable(RUN/'Acceptance.json',result)
    return result


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    assert acceptance()['passed']
    tasks=read(RUN/'Tasks.json');schedule=read(RUN/'Schedule.json')
    immutable(RUN/'Request_Previews.json',[dict(**x,wire=wire(tasks[x['task_index']],x['group'])) for x in schedule])
    peak_upper=sum((INPUT_UPPER*PEAK_RATES[x['group']][0]+OUTPUT_UPPER*PEAK_RATES[x['group']][1]+999999)//1000000 for x in schedule)
    assert peak_upper<=8000000
    protocol=dict(version='hard-compute-two-model-single-completion-v1',run_id=RUN.name,task_count=36,
                  strata={'AIME':18,'ProjectEuler':18},role='DEVELOPMENT_CALIBRATION_NOT_FROZEN_FUTURE',
                  total_requests=72,per_model_requests=36,teacher_acquisition_requests=0,worker_calls=0,
                  configurations=CONFIGS,system_prompt=SYSTEM,input_upper=INPUT_UPPER,output_upper=OUTPUT_UPPER,
                  input_accounting='Conservative16384 tokens per message body; UTF8 wire+256 also checked; actual provider usage bounded.',
                  one_completion_per_task=True,parallel_limit=2,order='Adjacent task pairs, balanced model listing; each pair dispatched concurrently. Separate state, no cross-model response access.',
                  comparison='Flash non-thinking versus Pro high thinking configurations, not architecture-only causal contrast.',
                  output_rule='Only a unique terminal FINAL_ANSWER decimal integer in formal content with finish_reason stop; reasoning_content never used to rescue an answer.',
                  score_rule='Exact integer equality after answer lock; invalid final isUNVERIFIED, network missing separate. All36 remain denominator.',
                  prices_usd_per_million=PRICES,price_policy='Peak miss/input and output reserve; observed cache-hit tokens separately priced. Off-peak is half. Report peak/off-peak range unless actual billing is established.',
                  peak_worst_case_usd=peak_upper/1e6,cost_cap_usd=8,wall_seconds=WALL_SECONDS,absolute_deadline_utc=ABSOLUTE_DEADLINE,
                  network=NETWORK,transport_limits=LIMITS,presend_margin_seconds=640,
                  missing_policy='No resend; proven sent-unknown with cleaned executor and full reservation is sealed then original next units continue. Pause at two consecutive missing sends or three total unknown sends. Ledger/identity/cleanup conflict stops globally.',
                  no_task_replacement=True,no_performance_based_selection=True,prospective_flash_target=[.35,.60],
                  target_not_guaranteed=True,pretraining_exposure='Unknown; original public problems may have been memorized.',
                  historical_four_round_scores_not_directly_comparable=True,future_payload_reads=0)
    immutable(RUN/'Protocol.json',protocol)
    policy=f'''# DeepSeek 高计算量自然题双模型探针

固定36题：AIME18，Project Euler18；实际35个来源家族（Euler173/174共享方框计数家族）。均为公开原题，无人工参数变体。这是能力校准开发面板，原280题池与Future140不变。

选题先于模型结果。AIME按已固定年份/题号队列审阅60条，保留18条明确计数、概率、数论计算需求；另有代数参与的数论题单独注明。Euler在22项固定队列中执行19份可用公开参考，按预定顺序取18；3项缺参考实现不进入。原题/答案来源、哈希、参考执行及限制见清单。历史曝光检查使用既有文本索引与280题metadata；不读取封存题正文，无法保证模型预训练未见。

Flash使用deepseek-flash、thinking disabled、none、temperature0；Pro使用deepseek-v4-pro、thinking enabled、high，不发送无效temperature参数。两者同题、同提示、同32768生成token上限，每题一次，纯文本无工具。Pro上限包含推理与最终生成，分别归档reasoning_content/content/usage。正式答案只从唯一末行FINAL_ANSWER提取，不能从推理字段或解释中替选答案。与旧四轮JSON探针不合并成绩。

共72次评价请求（每模型36），最多并发2；每题两组相邻并发且列表先后交替。锁定后精确整数评分。目标Flash35%—60%只是待检验目标；不达区间也正常结案，不删换题、加轮次或挑有利子集。分别报告AIME与Euler、全表与有完整配对补充结果、数学FAIL、UNVERIFIED和缺失；记录任务和家族数。

本次独立硬预算$8；按峰值、全输入未命中、最大输入/输出计算上界${peak_upper/1e6:.6f}。账户余额仅作运行条件，实际用量费用与最大预留分开；不继承旧余额或旧未知预留。最多4小时，绝对截止北京时间2026-12-02 23:59:59，正式开账后时钟不重置。每次发送前需640秒余量。保留600秒整请求、300秒读取、10秒清理、最多3次发送前连接尝试。

沿用用户“中断之后自动继续跑”的规则：完整已落盘响应可重放；已发无完整响应不得重发。确证身份/清理/预留后封存该项并继续原计划；连续2次或累计3次未知暂停。余额/授权/身份/账本/清理冲突全局停止。结果不得将缺失请求算作效率收益。

本次用户已要求两个模型实际运行并使用原DeepSeek密钥；预算是执行方自设上限，不伪称用户逐字核准SHA。无需新增Teacher获取、技能修订、Worker或模型评分。参考程序本地核验为准备成本，不是Actor工具调用。

官方配置/价格依据：https://api-docs.deepseek.com/quick_start/pricing/ 与 https://api-docs.deepseek.com/guides/thinking_mode/；页面快照在preparation目录。
'''
    (RUN/'Protocol.md').write_text(policy)
    source_names=['scripts/prepare_deepseek_hard_compute_comparison.py','scripts/run_deepseek_hard_compute_comparison.py',
                  'scripts/continue_siliconflow_qwen35_probe.py','FlowEvo/src/failure_evo/deadline_transport.py',
                  'FlowEvo/src/failure_evo/network_transport.py','FlowEvo/src/failure_evo/persistent_budget.py',
                  'FlowEvo/src/failure_evo/model_api.py','FlowEvo/src/failure_evo/evidence.py','FlowEvo/src/failure_evo/contracts.py']
    files=['Selection_Rules.json','Tasks.json','Task_Manifest.json','private/Scoring.json','Schedule.json','Protocol.json','Protocol.md','Acceptance.json','Request_Previews.json','AIME_Public_Structure_Review.json']
    files += [str(p.relative_to(RUN)) for p in (RUN/'preparation').rglob('*') if p.is_file() and '__pycache__' not in str(p)]
    plan=dict(run_id=RUN.name,files={x:sha(RUN/x) for x in files},sources={x:sha(REPO/x) for x in source_names})
    immutable(RUN/'Freeze.json',plan)
    immutable(RUN/'Authorization.json',dict(user_requested_execution=True,user_requested_prior_deepseek_credential=True,
              authorization_type='DIRECT_USER_TASK_NOT_SEPARATE_SHA_APPROVAL',protocol_sha256=fingerprint(plan),
              self_imposed_cost_cap_usd=8,source='User requested30–40natural high-computation tasks and real Flash/Pro-high accuracy/time/cost comparison.'))
    return verify()


def verify():
    plan=read(RUN/'Freeze.json');auth=read(RUN/'Authorization.json')
    assert auth['user_requested_execution'] and auth['protocol_sha256']==fingerprint(plan)
    for n,h in plan['files'].items():assert sha(RUN/n)==h, n
    for n,h in plan['sources'].items():assert sha(REPO/n)==h, n
    return plan


def account(plan):
    schedule=read(RUN/'Schedule.json')
    folders={x['request_id']:LIVE/'episodes'/x['task_id']/x['group'] for x in schedule}
    return recovery.ContinuationBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
               max_calls=72,max_tokens=72*(INPUT_UPPER+OUTPUT_UPPER),max_tools=0,max_cost_microusd=8000000,
               token_rate_microusd_per_million=3960000,model_rates=PEAK_RATES,
               tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,
               wall_seconds=WALL_SECONDS,seal_dir=LIVE/'quarantined_requests',request_folders=folders)


def execute(item,task,budget):
    folder=LIVE/'episodes'/item['task_id']/item['group'];folder.mkdir(parents=True,exist_ok=True)
    body=wire(task,item['group']);rid=item['request_id'];wh=fingerprint(body)
    lock=folder/'Locked.json'
    if lock.exists():
        result=read(lock);assert result['wire_sha256']==wh;return result
    sealed=folder/'Sealed.json'
    if sealed.exists():
        result=read(sealed)
        if result['status']=='SEND_UNKNOWN':recovery.validate_seal(budget,rid,read(budget.seal_dir/(fingerprint(rid)+'.json')))
        return result
    events=EvidenceStore(folder/'requests.jsonl')
    def emit(kind,payload):
        events.append(kind,payload,time.time())
        if kind in ('REQUEST_PROGRESS','SEND_UNKNOWN','EXECUTOR_CLEANED'):
            print(canonical(dict(event=kind,**payload)),flush=True)
    http=folder/'http'/fingerprint(rid)
    full=receipt_at(http,rid,wh)
    if full is None:
        if budget.request_state(rid) is not None:raise RuntimeError('Existing request without durable response: no resend')
        absolute=datetime.fromisoformat(ABSOLUTE_DEADLINE).timestamp()
        if min(budget.remaining_seconds,absolute-time.time())<640:
            immutable(folder/'NOT_SENT_TIME_BUDGET.json',dict(request_id=rid,status='NOT_SENT_TIME_BUDGET',new_send=False))
            raise RuntimeError('NOT_SENT_TIME_BUDGET')
        emit('NO_GOLD_REQUEST',dict(request_id=rid,wire=body,wire_sha256=wh,gold_exposed=False))
        budget.reserve_network(INPUT_UPPER,OUTPUT_UPPER,job_id='comparison',capability=item['group'],
                               request_id=rid,request_hash=wh,wire_hash=wh,policy=NETWORK)
        try:
            full=post_with_deadline(body,configured_api_key(),budget=budget,request_id=rid,policy=NETWORK,
                                    folder=http,emit=emit,limits=LIMITS)
        except SendUnknown:
            proof=recovery.seal_unknown(budget,rid)
            result=dict(**item,status='SEND_UNKNOWN',verdict='INFRASTRUCTURE_INCOMPLETE',
                        proof_sha256=fingerprint(proof),no_resend=True,fees_reserved=True)
            immutable(sealed,result);return result
        except DefinitelyNotSent:
            result=dict(**item,status='NOT_SENT',verdict='INFRASTRUCTURE_INCOMPLETE',no_resend=True)
            immutable(sealed,result);return result
    receipt,raw_bytes=full
    cleanup=read(http/'Executor_Cleanup.json');assert cleanup['stopped'] and cleanup['cleanup_seconds']<=10
    raw=json.loads(raw_bytes)
    if receipt['http_status']!=200:
        budget.settle(rid)
        immutable(folder/'HTTP_Error.json',dict(**item,http_status=receipt['http_status'],receipt_sha256=fingerprint(receipt),no_resend=True))
        raise RuntimeError('HTTP_ERROR_'+str(receipt['http_status']))
    if raw.get('model') not in MODEL_IDENTITIES[item['group']]:
        budget.settle(rid);raise RuntimeError('PROVIDER_MODEL_IDENTITY_CONFLICT')
    usage=raw.get('usage',{})
    for k in ('prompt_tokens','completion_tokens','total_tokens'):assert type(usage.get(k)) is int and usage[k]>=0
    assert usage['prompt_tokens']<=INPUT_UPPER and usage['completion_tokens']<=OUTPUT_UPPER
    assert usage['total_tokens']==usage['prompt_tokens']+usage['completion_tokens']
    budget.settle(rid,usage['total_tokens'])
    choice=raw['choices'][0];content=choice['message'].get('content')
    answer,error=extract(content,choice.get('finish_reason'))
    result=dict(**item,status='LOCKED',wire_sha256=wh,raw_response_path=str((http/'response.complete.bin').relative_to(REPO)),
                raw_response_sha256=sha(http/'response.complete.bin'),request_receipt_sha256=fingerprint(receipt),
                content=content,content_sha256=fingerprint(content),answer=answer,delivery_error=error,
                finish_reason=choice.get('finish_reason'),usage=usage,model=raw['model'],
                system_fingerprint=raw.get('system_fingerprint'),response_id=raw.get('id'),
                reasoning_content_present=bool(choice['message'].get('reasoning_content')),
                reasoning_content_chars=len(choice['message'].get('reasoning_content') or ''),
                elapsed_seconds=cleanup['elapsed_seconds'],tools_available=False,host_computation_provided=False,
                locked_before_score=True,locked_at_utc=datetime.now(timezone.utc).isoformat())
    immutable(lock,result)
    immutable(http/'Response_Consumption.json',dict(request_id=rid,locked_sha256=fingerprint(result),no_new_send_on_replay=True))
    print(canonical(dict(event='ANSWER_LOCKED',task_id=item['task_id'],group=item['group'],finish_reason=result['finish_reason'],
                         elapsed_seconds=result['elapsed_seconds'],delivery_valid=error is None,output_tokens=usage['completion_tokens'])),flush=True)
    return result


def run():
    plan=verify();LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        if not configured_api_key():raise RuntimeError('CREDENTIAL_MISSING_BEFORE_START')
        budget=account(plan);schedule=read(RUN/'Schedule.json');tasks=read(RUN/'Tasks.json')
        consecutive=0;unknown=0;results=[];stop=None
        try:
            for offset in range(0,len(schedule),2):
                verify()
                if budget.blocking_requests():raise RuntimeError('UNRESOLVED_LEDGER_BLOCK')
                pair=schedule[offset:offset+2]
                print(canonical(dict(event='PAIR_START',task=offset//2+1,total_tasks=len(tasks),task_id=pair[0]['task_id'])),flush=True)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures=[pool.submit(execute,x,tasks[x['task_index']],budget) for x in pair]
                    errors=[]
                    for f in futures:
                        try:results.append(f.result())
                        except Exception as e:errors.append(e)
                    if errors:raise errors[0]
                for r in results[-2:]:
                    if r['status'] in ('SEND_UNKNOWN','NOT_SENT'):
                        consecutive+=1;unknown+=r['status']=='SEND_UNKNOWN'
                    else:consecutive=0
                    stop=recovery.pause_reason(unknown,consecutive)
                    if stop:break
                if stop:break
        except Exception as e:
            stop=type(e).__name__+': '+str(e)
            immutable(LIVE/'Interruption.json',dict(reason=stop,budget=budget.snapshot(),new_send_on_retry=False))
        completion=dict(status='ALL_SCHEDULE_PROCESSED' if len(results)==72 and stop is None else 'PAUSED',
                        stop_reason=stop,processed=len(results),locked=sum(x['status']=='LOCKED' for x in results),
                        missing=sum(x['status']!='LOCKED' for x in results),budget=budget.snapshot(),
                        ended_utc=datetime.now(timezone.utc).isoformat(),future_payload_reads=0)
        immutable(LIVE/'Completion.json',completion)
        return completion


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['freeze','verify','acceptance','run'])
    args=parser.parse_args();print(canonical(globals()[args.command]()))
