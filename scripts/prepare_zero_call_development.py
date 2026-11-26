"""One exposed four-task A/original-R vs B/named-tool diagnostic. No learning."""
import argparse
from collections import Counter
import copy
from dataclasses import asdict
import datetime as dt
import fcntl
import json
import math
from pathlib import Path
import time
from unittest.mock import patch

import audit_zero_call_development as a
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.deadline_transport import LIMITS, durable_json
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import (actor_messages, capacity_check,
    validate_actor_messages, parse_action)
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.skill_runtime import check_development_permission
from failure_evo.workflow_protocol_v2 import prepare, Limits
from run_natural_failure_acquisition import copy_library
from report_multimechanism_natural import call_chain

p,c=a.p,a.c
RUN,OUT=a.RUN,a.OUT
LIVE=RUN/'real_01'
DEADLINE='2026-11-25T15:59:59+00:00'
HINT=('本轮用于检查自然题到工具调用的衔接。请使用目录中的 `<函数名>` '
      '完成它能够承担的相关计算，自行根据题目确定参数，再按原协议完成答案。'
      '若题目条件不足或无法满足契约，不要猜补条件。')
SOURCE_FILES=['scripts/audit_zero_call_development.py','scripts/prepare_zero_call_development.py']


def selected_tasks():
    meta=p.read(p.RUN/'Evaluation_Metadata.json')
    factor=[m['task_id'] for m in meta if m['primary_stratum']=='bounded_prime_factorization'][:2]
    grid=[m['task_id'] for m in meta if m['primary_stratum']=='grid_2xn_perfect_matching_count']
    assert len(grid)==len(factor)==2
    rows={r['task_id']:r for r in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
    result=[]
    for m in meta:
        tid=m['task_id']
        if tid not in factor+grid:continue
        result.append(dict(rows[tid],function_name='factorize' if tid in factor else 'count_perfect_matchings_2xn',
            original_stratum=m['primary_stratum'],data_role=a.ROLE))
    assert [r['task_id'] for r in result]==['math-train-number_theory-49',
        'math-train-intermediate_algebra-920','math-train-number_theory-501','omni-row-754']
    return result


def public_task(row):return PublicMathTask(row['task_id'],row['problem'])


def project(messages,row,condition):
    """Only the frozen diagnostic sentence changes. No host references/args."""
    body=validate_actor_messages(messages)
    if body['problem']!=row['problem'] or condition not in {'A','B'}:
        raise ValueError('DIAGNOSTIC_TASK_OR_CONDITION_DRIFT')
    if body['catalog']!=p.prior.catalog(p.enhanced()):raise ValueError('ORIGINAL_R_CATALOG_REQUIRED')
    if condition=='A':return messages
    body=copy.deepcopy(body)
    body['problem']+='\n\n'+HINT.replace('<函数名>',row['function_name'])
    result=[messages[0],dict(role='user',content=canonical(body))]
    validate_actor_messages(result)
    return result


class DiagnosticSolver(DeadlineSolver):
    def __init__(self,*args,task_row,condition,**kwargs):
        super().__init__(*args,**kwargs);self.task_row=task_row;self.condition=condition

    def generate_no_gold(self,*,messages,policy,request_id):
        if asdict(policy)!=asdict(p.POLICY):raise ValueError('ACTOR_BUDGET_DRIFT')
        return super().generate_no_gold(messages=project(messages,self.task_row,self.condition),
                                      policy=policy,request_id=request_id)


def offline_check(tasks,permission):
    checks=[];caps=[];previews={}
    for row in tasks:
        tid=row['task_id'];task=public_task(row)
        for card in p.enhanced():check_development_permission(card,permission,run_id=RUN.name,task_id=tid)
        folder=c.episode_folder(c.LIVE,tid,0,'R')
        old=[r['payload']['wire'] for r in c.rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        for slot,wire in enumerate(old):
            body=json.loads(wire['messages'][1]['content'])
            rebuilt=actor_messages(task,p.prior.catalog(p.enhanced()),body['transcript'],remaining_requests=4-slot)
            for condition in ('A','B'):
                projected=project(rebuilt,row,condition)
                newbody=validate_actor_messages(projected)
                changed=[key for key in body if body[key]!=newbody[key]]
                assert changed==([] if condition=='A' else ['problem'])
                if condition=='A':assert prepare(projected,limits=Limits(output_tokens=4096)).body==wire
                else:assert newbody['problem']==row['problem']+'\n\n'+HINT.replace('<函数名>',row['function_name'])
                if slot==0:
                    previews[tid+'/'+condition]=prepare(projected,limits=Limits(output_tokens=4096)).body
                    caps.append(dict(task_id=tid,condition=condition,**capacity_check(
                        PublicMathTask(tid,newbody['problem']),newbody['catalog'])))
        checks.append(dict(task_id=tid,A_all_four_wires_exact_original_R_replay=True,
            B_only_fixed_name_instruction=True,same_catalog_stages_output_budget=True,
            private_reference_mapping_or_gold_added=False,permission_verified=True))
    # Exercise the actual wrapper-to-parent handoff without sending or loading
    # credentials. Dispatch/Worker evidence is reused from old source fixtures.
    row=tasks[0];messages=actor_messages(public_task(row),p.prior.catalog(p.enhanced()),[],remaining_requests=4)
    client=object.__new__(DiagnosticSolver);client.task_row=row;client.condition='B'
    with patch.object(DeadlineSolver,'generate_no_gold',return_value={'fixture':True}) as parent:
        assert client.generate_no_gold(messages=messages,policy=p.POLICY,request_id='offline-fixture')=={'fixture':True}
        assert parent.call_count==1
        assert parent.call_args.kwargs['messages']==project(messages,row,'B')
    try:check_authorization({},None)
    except PermissionError:auth_denied=True
    else:raise AssertionError('authorization gate failed')
    fixtures=p.read(p.RUN/'Acceptance.json')
    assert fixtures['passed'] and fixtures['real_worker_calls']==4
    # Real old invocation/return delivery, including factor range rejection.
    assert all(x['full_catalog_delivered'] and x['return_in_followup'] for x in fixtures['checks'])
    assert any(x['scope_guard_rejected'] for x in fixtures['checks'])
    fixture_refs=[]
    for r in fixtures['checks']:
        for key in ('request_ref','tool_ref'):
            fixture_refs.append(dict(path=r[key],sha256=p.sha(r[key])))
    return dict(passed=True,task_checks=checks,actual_wrapper_parent_projection=True,
        absent_authorization_denied=auth_denied,new_model_requests=0,new_worker_calls=0,
        source_algorithm_tests_added=0,dispatch_validation='REUSED_EXISTING_REAL_WORKER_FIXTURES',
        fixture_receipt=str(p.RUN/'Acceptance.json'),fixture_files=fixture_refs,
        capacity=caps),previews


def expected_authorization(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint=plan['endpoint'],model='deepseek-flash',tasks=4,episodes=8,actor_requests=32,
        worker_calls=16,host_scores=8,teacher_requests=0,learning_requests=0,
        max_cost_microusd=1500000,wall_seconds=3600,absolute_deadline_utc=DEADLINE,
        data_scope='Four exposed public problems, unchanged original R catalog, fixed function-name diagnostic sentence in B, current-episode Actor records and public tool feedback only. No private applicability arguments, gold or reference solution.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_DIAGNOSTIC_AUTHORIZATION_REQUIRED_USER_SECTION_4_3')
    if p.read(path)!=expected_authorization(plan):raise PermissionError('RUN_HASH_OR_BUDGET_AUTHORIZATION_MISMATCH')
    record=p.read(RUN/'Authorization_Record.json')
    if (record.get('user_authorized') is not True or record.get('protocol_sha256')!=fingerprint(plan)
        or record.get('authorization_sha256')!=p.sha(path)):
        raise PermissionError('MATCHING_EXPLICIT_USER_AUTHORIZATION_RECORD_REQUIRED')
    if time.time()>=dt.datetime.fromisoformat(DEADLINE).timestamp():raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    a.audit();tasks=selected_tasks();ids=[r['task_id'] for r in tasks]
    # The analysis confirms all four mappings; no exclusion by performance.
    labels=p.read(p.RUN/'private/Evaluation_Labels.json')
    for row in tasks:
        matching=[x for x in p.enhanced() if x['helper_name']==row['function_name']]
        assert len(matching)==1
        label=labels[row['task_id']]['operation_applicability'][matching[0]['primitive_id']]
        assert label['status']=='APPLICABLE' and label['within_contract']
    immutable(RUN/'Diagnostic_Public_Tasks.json',tasks)
    immutable(RUN/'Cards.json',p.enhanced())
    permission=p.prior.permission(p.enhanced(),ids,2,'development_diagnostic',RUN.name)
    immutable(RUN/'Permission.json',permission)
    schedule=[]
    for i,row in enumerate(tasks):
        for cond in (['A','B'] if i%2==0 else ['B','A']):
            schedule.append(dict(sequence=len(schedule),task_id=row['task_id'],condition=cond,
                episode_id=f'{RUN.name}/{row["task_id"]}/{cond}'))
    immutable(RUN/'Schedule.json',schedule)
    accepted,previews=offline_check(tasks,permission)
    immutable(RUN/'Offline_Acceptance.json',accepted)
    immutable(RUN/'Request_Previews.json',previews)
    immutable(RUN/'Price_Precheck.json',dict(checked_utc_date='2026-11-24',
        official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',
        input_cache_miss_peak_per_million_usd=.30,input_cache_hit_peak_per_million_usd=.006,
        output_peak_per_million_usd=1.20,evidence='Official page read before freeze; no model call.',
        actual_supplier_bill_usd=None))
    budget=dict(actor_requests=32,worker_calls=16,host_scores=8,teacher_requests=0,learning_requests=0,
        max_cost_microusd=1500000,input_upper=32768,output_upper=4096,max_tokens=32*36864,
        ledger_reservation_upper_microusd=32*math.ceil(36864*1.2),
        supplier_classified_peak_upper_usd=32*(32768*.30+4096*1.2)/1e6,
        wall_seconds=3600,absolute_deadline_utc=DEADLINE,preparation_model_requests=0,preparation_workers=0,
        unused_budget_nontransferable=True,no_old_balance=True)
    immutable(RUN/'Budget_Preview.json',budget)
    names=['Diagnostic_Public_Tasks.json','Cards.json','Permission.json','Schedule.json','Offline_Acceptance.json',
        'Request_Previews.json','Price_Precheck.json','Budget_Preview.json','Audit_Summary.json','Wire_Audit.json',
        'Response_Audit.json','Key_Evidence.json','private/Task_Review.json','Preservation.json']
    original=p.read(p.RUN/'Freeze.json')
    plan=dict(version='exposed-zero-call-diagnostic-v1',run_id=RUN.name,role=a.ROLE,
        parent_run=p.RUN.name,parent_protocol_sha256=c.ORIGINAL_PH,
        continuation_protocol_sha256=fingerprint(c.verify()),
        task_ids=ids,episodes=8,repeats=1,policy=asdict(p.POLICY),
        conditions=dict(A='Exactly original R; all five tools',B='Same original R plus one uniform function-name instruction'),
        instruction_template=HINT,instruction_location='Append to public problem text in actual Actor request; original task and scorer identity unchanged.',
        selection='Both grid tasks and first two factor tasks in original order, verified contract mapping; no replacement with observed B failures.',
        endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',
        provider_seed=original['provider_seed'],concurrency=1,
        network_policy=original['network_policy'],transport_limits=LIMITS,worker=original['worker'],
        budget=budget,score_rule='Original scalar scoring, each pair locked first. No private feedback to retries. All eight planned units remain in denominator.',
        stop_rule='First infrastructure/unknown send or accounting/identity exception stops this small run. No unknown resend, automatic replacement, new versions or extra repeats.',
        interpretation='B reveals tool selection; not original-setting autonomous reuse. Four exposed tasks do not estimate stable accuracy gain. Tool execution success is not full-task success.',
        host_review='After lock only: inspect each actual parameter against public problem and frozen contract; verify actual returned values using archived references or small independent enumeration. Review subsequent raw reasoning separately from return delivery and final correctness. Unstated no-call reason remains UNKNOWN. No private reviews feed back to Actor.',
        files={name:p.sha(RUN/name) for name in names},sources={name:p.sha(p.REPO/name) for name in SOURCE_FILES})
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',expected_authorization(plan))
    text=['# 四题开发调用诊断冻结协议','',f'标记 `{a.ROLE}`；协议 SHA `{fingerprint(plan)}`。',
        '路径 C 的依据见零调用审查；不是仅因调用为零而启动。当前新增模型 0、Worker 0。',
        '', '固定顺序（每题两条件，单次重复）：','',
        *[f'- {x["sequence"]+1}. {x["task_id"]} / {x["condition"]}' for x in schedule],
        '', 'A 完全沿用原 R 五项技能、四轮协议、前两轮调用窗口；B 只在公开题面后加以下统一指示，替换函数名：','',
        '> '+HINT,'',
        '题号 49、501 指定 factorize；920、754 指定 count_perfect_matchings_2xn。无参数、参考中间值、适用性解释或答案进入新增指示。目录保持原文，包含原有训练例子，不能把原有例子误记为本轮新泄漏。',
        '前两轮可调用，每局最多两次；第三轮提交当前答案，第四轮共同核对；模型自行完成参数和后续计算。仅最终轮锁定，配对两局锁定后按原标量规则评分。无强制宿主调用或答案提取。',
        f'上限：32 Actor、16 Worker、8 宿主评分、Teacher/学习/修订/编译模型 0；输入 32768、输出 4096，每局独立；金额 USD 1.50，在线 1 小时，截止北京时间 2026-11-25 23:59:59。',
        '供应商峰值分类上界 USD 0.4718592；现有账本全 token 保守预留上界 USD 1.415584。均不是实际成本预测或账单；旧 USD 27 余额不用。',
        '价格依据：[DeepSeek 官方价目页](https://api-docs.deepseek.com/quick_start/pricing/)，2026-11-24 核对；具体模型与响应 fingerprint 运行时保存。',
        '沿用已验证 120 秒读取、600 秒请求总限、10 秒清理，不修改传输。首次未知发送全局停止，保留预留，不重发；只重放可证明对应原请求的完整响应。失败、无调用及拒绝均为结果，不追加试验。',
        '验收：A 四题各四轮归档 wire 重建一致；B 仅增加同一函数名模板；验证真实 client 包装层交接、草稿权限和最大回放容量。正式调度、范围拒绝、返回后续解沿用旧来源夹具四次真实 Worker 证据；本轮不再运行数学测试或模型 smoke。',
        '后续调用审查分别记录选择、题意参数、契约、执行、独立参考、返回送达、使用和最终答案；缺少理由记 UNKNOWN。只有指定函数后成功，不能声称原设置自主使用。全部一次性完成后结案，不改提示直到出现调用。',
        '',f'运行入口：`python scripts/prepare_zero_call_development.py run --authorization {RUN / "Authorization.json"}`。',
        '需要与此 Run/哈希/费用匹配的新显式授权；Authorization_Template.json 本身不构成授权。']
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'Development_Call_Protocol.md').write_text('\n'.join(text)+'\n')
    return verify()


def verify():
    c.verify();plan=p.read(RUN/'Freeze.json')
    if fingerprint(plan)!=p.read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('PROTOCOL_DRIFT')
    for name,digest in plan['files'].items():
        if p.sha(RUN/name)!=digest:raise ValueError('INPUT_DRIFT:'+name)
    for name,digest in plan['sources'].items():
        if p.sha(p.REPO/name)!=digest:raise ValueError('SOURCE_DRIFT:'+name)
    for name,digest in p.read(RUN/'Preservation.json').items():
        if p.sha(p.REPO/name)!=digest:raise ValueError('OLD_RECORD_DRIFT:'+name)
    for f in p.read(RUN/'Offline_Acceptance.json')['fixture_files']:
        if p.sha(f['path'])!=f['sha256']:raise ValueError('OLD_FIXTURE_DRIFT')
    if p.read(RUN/'Cards.json')!=p.enhanced():raise ValueError('SKILL_PACKAGE_DRIFT')
    return plan


def account(plan):
    b=plan['budget']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['max_tokens'],max_tools=b['worker_calls'],
        max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=16*15000,tool_milliseconds_upper=15000,
        wall_seconds=b['wall_seconds'])


def folder_for(item):return LIVE/'episodes'/item['task_id']/item['condition']


def score_pair(tid,schedule):
    pair=[x for x in schedule if x['task_id']==tid]
    if not all((folder_for(x)/'Locked.json').exists() for x in pair):return
    ref=p.read(p.RUN/'private/Evaluation_Scoring.json')[tid]
    task=next(r for r in p.read(RUN/'Diagnostic_Public_Tasks.json') if r['task_id']==tid)
    assert ref['problem_sha256']==fingerprint(task['problem'])
    locks={x['condition']:p.read(folder_for(x)/'Locked.json') for x in pair}
    for x in pair:
        folder=folder_for(x);lock=locks[x['condition']]
        require_lock(lock,folder/'controller.jsonl')
        if (folder/'score.json').exists():continue
        start=time.monotonic()
        verdict=grade_locked(lock,ref['gold_answer'])
        immutable(folder/'score.json',dict(task_id=tid,condition=x['condition'],math_verdict=verdict,
            scorer_version=SCORER_VERSION,reference_sha256=fingerprint(ref),locked_sha256=lock['locked_sha256'],
            pair_locks={k:v['locked_sha256'] for k,v in locks.items()},host_scalar_checks=1,
            host_seconds=time.monotonic()-start,private_feedback_to_actor=False))


def run(authorization):
    plan=verify();check_authorization(plan,authorization)
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return report()
        budget=account(plan);schedule=p.read(RUN/'Schedule.json')
        allowed={f'{item["episode_id"]}/s{s}' for item in schedule for s in range(4)}
        tasks={r['task_id']:r for r in p.read(RUN/'Diagnostic_Public_Tasks.json')}
        def health():
            if time.time()>=dt.datetime.fromisoformat(DEADLINE).timestamp() or budget.remaining_seconds<=0:
                raise RuntimeError('DIAGNOSTIC_TIME_LIMIT')
            if budget.blocking_requests():raise RuntimeError('PENDING_REQUEST_STOP_NO_RESEND')
        current=None
        try:
            for item in schedule:
                current=item;verify();folder=folder_for(item);row=tasks[item['task_id']]
                if (folder/'Locked.json').exists():score_pair(item['task_id'],schedule);continue
                health();local=copy_library(p.read(RUN/'Cards.json'),folder)
                runtime=FrozenOperationRuntime(local,permission=p.read(RUN/'Permission.json'),
                    run_id=RUN.name,task_id=row['task_id'],backend=p.prior.old.backend(),
                    journal=folder/'tools.jsonl',budget=budget)
                client=DiagnosticSolver(folder,budget,network_policy=plan['network_policy'],health=health,
                    allowed_request_ids=allowed,task_row=row,condition=item['condition'])
                ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
                print(canonical(dict(event='DIAGNOSTIC_EPISODE_START',**item,total_episodes=8)),flush=True)
                lock=ctl.solve(public_task(row),episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                immutable(folder/'Locked.json',lock);score_pair(item['task_id'],schedule)
                print(canonical(dict(event='DIAGNOSTIC_EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)
            immutable(LIVE/'Completion.json',dict(status='ALL_EIGHT_EPISODES_LOCKED',budget=budget.snapshot()))
        except BaseException as exc:
            immutable(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                status='GLOBAL_STOP',error_type=type(exc).__name__,reason=str(exc)[:1000],budget=budget.snapshot()))
            print(canonical(dict(event='DIAGNOSTIC_STOP',reason=str(exc))),flush=True)
        verify()
    return report()


def report():
    plan=verify();episodes=[];costs={k:Counter() for k in ('A','B')}
    for item in p.read(RUN/'Schedule.json'):
        folder=folder_for(item);lock=p.read(folder/'Locked.json') if (folder/'Locked.json').exists() else {}
        score=p.read(folder/'score.json') if (folder/'score.json').exists() else {}
        raw=[r['payload']['response'] for r in c.rows(folder/'requests.jsonl') if r['kind']=='RAW_RESPONSE']
        requests=[r for r in c.rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        usage=Counter(request_attempts=len(requests),received_responses=len(raw))
        for response in raw:
            u=response.get('usage')
            if not isinstance(u,dict) or not all(type(u.get(k)) is int for k in ('prompt_tokens','completion_tokens')):
                usage['unknown_usage_responses']+=1;continue
            usage['input_tokens']+=u['prompt_tokens'];usage['output_tokens']+=u['completion_tokens']
        usage['known_usage_peak_uncached_estimate_usd']=(usage['input_tokens']*.30+usage['output_tokens']*1.2)/1e6
        shown,calls=call_chain(folder);selections=[]
        for i,response in enumerate(raw):
            try:action=parse_action(response['choices'][0]['message']['content'],remaining_requests=4-i)
            except (KeyError,ValueError,TypeError):continue
            if action['action']=='call':selections.append(dict(step=i,**action,
                feedback=lock.get('public_transcript',[None]*4)[i] if lock else None))
        usage['worker_calls']=len(calls);usage['worker_seconds']=sum(x['worker_seconds'] for x in calls)
        costs[item['condition']].update(usage)
        episodes.append(dict(item,role=a.ROLE,status='LOCKED' if lock else 'INCOMPLETE' if requests else 'NOT_STARTED',
            final_answer=lock.get('final_answer'),full_task_verdict=score.get('math_verdict','NOT_SCORED'),
            catalog_ids=[x['operation_id'] for x in shown],selections=selections,calls=calls,cost=dict(usage),
            no_call_reason='REQUIRES_RAW_RESPONSE_REVIEW' if not selections else None,
            lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json')))
    result=dict(run_id=RUN.name,role=a.ROLE,protocol_sha256=fingerprint(plan),episodes=episodes,
        status='HOST_CALL_REVIEW_REQUIRED' if (LIVE/'Completion.json').exists() else 'NOT_COMPLETE',
        costs={k:dict(v) for k,v in costs.items()},cost_B_minus_A=dict(costs['B']),
        interpretation=plan['interpretation'],actual_supplier_bill_usd=None,
        budget=account(plan).snapshot() if (LIVE/'budget.jsonl').exists() else None)
    result['cost_B_minus_A']={k:costs['B'][k]-costs['A'][k] for k in costs['A'].keys()|costs['B'].keys()}
    # Derived report can be refreshed; frozen assets and locks are untouched.
    path=OUT/'Call_Diagnostic_Result.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return dict(status=result['status'],episodes=len(episodes),result=str(path),costs=result['costs'])


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='freeze':result=dict(status='FROZEN',protocol_sha256=fingerprint(freeze()))
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    elif args.command=='run':result=run(args.authorization)
    else:result=report()
    print(canonical(result))
