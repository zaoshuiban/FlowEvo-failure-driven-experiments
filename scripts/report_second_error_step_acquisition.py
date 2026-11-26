"""Read-only evidence summary: no requests, execution, or scoring."""
from collections import Counter
import hashlib
import json

import prepare_second_error_step_acquisition as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import require_lock
from failure_evo.math_delivery_refinement import ORIGINAL_PARSE, prompt_values
from failure_evo.pilot_runtime import write_json


def optional(path, default=None):
    return p.read(path) if path.exists() else default


def rows(path):
    return p.c.rows(path) if path.exists() else []


def usage(raw, rates):
    u = raw.get('usage') or {}
    if not all(type(u.get(k)) is int for k in ('prompt_tokens', 'completion_tokens')):
        return dict(responses_without_usage=1)
    return dict(input_tokens=u['prompt_tokens'], output_tokens=u['completion_tokens'],
        total_tokens=u['prompt_tokens'] + u['completion_tokens'],
        cache_hit_tokens=u.get('prompt_cache_hit_tokens', 0),
        peak_uncached_usage_estimate_usd=(u['prompt_tokens'] * rates[0] + u['completion_tokens'] * rates[1]) / 1e6)


def report():
    plan = p.verify()
    ledger = rows(p.LIVE / 'budget.jsonl')
    reserved = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'RESERVED'}
    settled = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'SETTLED'}
    assert len(reserved) == sum(x['kind'] == 'RESERVED' for x in ledger)
    sends = [x['payload']['request_id'] for x in ledger if x['kind'] == 'NETWORK_SEND_STARTED']
    assert len(sends) == len(set(sends)), 'DUPLICATE_NETWORK_SEND'
    costs = {key: Counter() for key in ('teacher', 'B', 'R')}
    attempts, teacher_requests = [], []
    for folder in sorted((p.LIVE / 'jobs/lcm_1216').glob('attempt_*')):
        raw = optional(folder / 'Full_Provider_Response.json')
        checked = optional(folder / 'Checks.json', {})
        validation = optional(folder / 'Validation.json', {})
        coverage = optional(folder / 'Error_Coverage_Validation.json', {})
        candidate = checked.get('candidate') or {}
        if raw:
            attempt = int(folder.name.rsplit('_', 1)[1])
            request_id = f'acquire/lcm_1216/teacher/{attempt + 1}'
            actual = p.LIVE / 'channel/requests' / request_id / 'request.json'
            wire = p.read(actual)
            assert wire == p.read(folder / 'Teacher_Wire_Preview.json')
            body = json.loads(wire['messages'][1]['content'])
            assert body['targeted_feedback'] == p.read(p.RUN / '1216_Targeted_Revision_Feedback.json')
            assert body['training_task_id'] == 'omni-row-1216'
            teacher_requests.append(dict(request_id=request_id, response_id=raw['id'], model=raw['model'],
                finish_reason=raw['choices'][0]['finish_reason'], full_targeted_feedback_delivered=True,
                wire_ref=str(actual), response_ref=str(folder / 'Full_Provider_Response.json'),
                actual_revision_feedback=body.get('revision', {}).get('actual_feedback')))
            costs['teacher'].update(usage(raw, (1.32, 3.96)))
            costs['teacher']['complete_responses'] += 1
        source = validation.get('source') or {}
        attempts.append(dict(attempt=folder.name, parse=checked.get('parse', 'NOT_EVALUATED'),
            checks=checked.get('checks', 'NOT_EVALUATED'), entry_point=candidate.get('entry_point'),
            source_sha256=hashlib.sha256(candidate['code'].encode()).hexdigest() if isinstance(candidate.get('code'), str) else None,
            source_executed=bool(source.get('execution')), source_verdict=source.get('math_verdict', 'NOT_EXECUTED'),
            source_answer=source.get('source_answer'), source_arguments=candidate.get('source_arguments'),
            parameter_checks=validation.get('parameter_checks', []),
            return_ablation=validation.get('return_ablation') or 'NOT_EXECUTED',
            compiled=validation.get('compiled') or 'NOT_EXECUTED',
            error_coverage=coverage.get('coverage', 'NOT_EVALUATED'), qualified=coverage.get('qualified', False),
            raw_response_ref=str(folder / 'Full_Provider_Response.json'),
            validation_ref=str(folder / 'Validation.json'), coverage_ref=str(folder / 'Error_Coverage_Validation.json')))

    handoff = optional(p.RUN / 'Actor_Handoff.json', {})
    if handoff:
        assert fingerprint(handoff) == p.read(p.RUN / 'Actor_Handoff_Freeze.json')['sha256']
    system, instructions = prompt_values(p.example())
    expected_problem = p.read(p.RUN / 'Actor_Public_Tasks.json')[0]['problem']
    new_ids = {x['primitive_id'] for x in handoff.get('qualified_cards', [])}
    manual = optional(p.RUN / 'postrun/Actor_Call_Review.json', {})
    episodes = []
    for item in handoff.get('schedule', []):
        folder = p.LIVE / 'actors' / item['task_id'] / f'repeat_{item["repeat"]}' / item['group']
        lock, score = optional(folder / 'Locked.json'), optional(folder / 'score.json')
        if lock:
            require_lock(lock, folder / 'controller.jsonl')
        requests = [x['payload'] for x in rows(folder / 'requests.jsonl') if x['kind'] == 'NO_GOLD_REQUEST']
        responses = {x['payload']['request_id']: x['payload']['response'] for x in rows(folder / 'requests.jsonl') if x['kind'] == 'RAW_RESPONSE'}
        cards = handoff['baseline_cards'] if item['group'] == 'B' else handoff['enhanced_cards']
        catalog = p.p.prior.catalog(cards)
        actions, bodies = [], []
        for slot, request in enumerate(requests):
            wire = request['wire']; body = json.loads(wire['messages'][1]['content']); bodies.append(body)
            assert wire['messages'][0]['content'] == system
            assert body['catalog'] == catalog and body['problem'] == expected_problem
            assert body['reply_instruction'] == instructions[4 - slot] and body['remaining_requests'] == 4 - slot
            assert body['calls_allowed'] == (slot < 2)
            assert wire['model'] == 'deepseek-flash' and wire['max_tokens'] == 4096 and wire['stream'] is False
            raw = responses.get(request['request_id'])
            if raw is None:
                actions.append(dict(slot=slot, request_id=request['request_id'], status='RESPONSE_MISSING')); continue
            costs[item['group']].update(usage(raw, (.3, 1.2)))
            costs[item['group']]['complete_responses'] += 1
            try:
                action = ORIGINAL_PARSE(raw['choices'][0]['message']['content'], remaining_requests=4 - slot)
                actions.append(dict(slot=slot, request_id=request['request_id'], status='PARSED', action=action))
            except (ValueError, TypeError, KeyError) as exc:
                actions.append(dict(slot=slot, request_id=request['request_id'], status='FORMAT_ERROR', reason=str(exc)))
        calls = []
        tools = rows(folder / 'tools.jsonl')
        finishes = {x['payload']['call_id']: x['payload'] for x in tools if x['kind'] == 'FROZEN_CALL_FINISHED'}
        used_slots = set()
        for event in (x['payload'] for x in tools if x['kind'] == 'FROZEN_CALL_STARTED'):
            finish = finishes.get(event['call_id'], {})
            slots = [x['slot'] for x in actions if x['slot'] not in used_slots
                and x.get('action', {}).get('action') == 'call'
                and x['action']['operation_id'] == event['operation_id']
                and x['action']['arguments'] == event['arguments']]
            slot = slots[0] if slots else None
            if slot is not None: used_slots.add(slot)
            delivered = bool(slot is not None and slot + 1 < len(bodies)
                and bodies[slot + 1]['transcript'][slot]['feedback'] == finish.get('public_result'))
            calls.append(dict(start=event, finish=finish, is_new_skill=event['operation_id'] in new_ids,
                result_delivered_to_actor=delivered,
                followup_request_id=requests[slot + 1]['request_id'] if delivered else None,
                correctness_and_use_review=manual.get(event['call_id'], 'NOT_REVIEWED_NOT_INFERRED_FROM_PASS')))
            costs[item['group']]['worker_calls_started'] += 1
            costs[item['group']]['worker_calls_finished'] += int(bool(finish))
            costs[item['group']]['worker_seconds'] += finish.get('worker_seconds', 0)
            costs[item['group']]['worker_wall_seconds'] += finish.get('seconds', 0)
        if lock:
            costs[item['group']]['episode_seconds'] += lock['seconds']
        episodes.append(dict(**item, status='COMPLETE' if score else ('LOCKED_UNSCORED' if lock else ('INCOMPLETE' if requests else 'NOT_STARTED')),
            final_answer=lock.get('final_answer') if lock else None,
            verdict=score.get('math_verdict') if score else None, actions=actions, calls=calls,
            catalog_delivered_request_count=len(requests), score_ref=str(folder / 'score.json'),
            lock_ref=str(folder / 'Locked.json'), public_transcript=lock.get('public_transcript') if lock else None,
            no_call_reason='NOT_EXPLICIT_UNTIL_RAW_REVIEW' if not calls else None))
    pairs = []
    for repeat in (0, 1):
        both = {x['group']: x for x in episodes if x['repeat'] == repeat}
        if len(both) != 2: continue
        b, r = both['B']['verdict'], both['R']['verdict']
        category = 'INCOMPLETE_OR_UNVERIFIED'
        if b in ('PASS', 'FAIL') and r in ('PASS', 'FAIL'):
            category = ('BOTH_PASS' if b == r == 'PASS' else 'BOTH_FAIL' if b == r == 'FAIL'
                        else 'R_ONLY_PASS' if r == 'PASS' else 'B_ONLY_PASS')
        pairs.append(dict(repeat=repeat, B=b, R=r, category=category))
    for request_id in sends:
        group = 'teacher' if request_id.startswith('acquire/') else request_id.rsplit('/s', 1)[0].rsplit('/', 1)[-1]
        assert group in costs
        costs[group]['attempted_requests'] += 1
        reservation = reserved[request_id]
        costs[group]['ledger_charged_or_reserved_microusd'] += settled.get(request_id, {}).get('cost_microusd', reservation['cost_upper_microusd'])
        costs[group]['pending_or_unknown_requests'] += int(request_id not in settled)
    worker_reserved = [x for x in reserved.values() if x.get('kind') == 'tool']
    worker_receipts = list((p.LIVE / 'execution/executions').rglob('result.json'))
    completion = optional(p.LIVE / 'Completion.json')
    closure = optional(p.RUN / 'postrun/Closure.json', {})
    status = ('CLOSED_TRAINING_DEVELOPMENT' if completion and closure.get('review_complete')
              else 'EXECUTION_COMPLETE_REVIEW_PENDING' if completion
              else 'IN_PROGRESS_OR_INTERRUPTED' if sends else 'PREPARED_AWAITING_NEW_AUTHORIZATION')
    result = dict(run_id=p.RUN.name, protocol_sha256=fingerprint(plan), status=status,
        role='EXPOSED_TRAINING_DEVELOPMENT_NOT_INDEPENDENT_TRANSFER',
        baseline='CURRENT_C5_WITHOUT_754', original_failure_setting='EARLIER_TWO_TOOL_B',
        qualified_count=sum(x.get('qualified', False) for x in optional(p.RUN / 'Qualified_Draft_Manifest.json', {}).get('artifacts', [])),
        teacher_requests=costs['teacher']['attempted_requests'], actor_requests=costs['B']['attempted_requests'] + costs['R']['attempted_requests'],
        compiler_model_requests=0, preparation_worker_calls=0, reserved_worker_attempts=len(worker_reserved),
        learning_worker_receipts=len(worker_receipts),
        learning_worker_wall_seconds=sum(p.read(f).get('seconds', 0) for f in worker_receipts),
        actual_new_skill_worker_calls=sum(c['is_new_skill'] and bool(c['finish'].get('worker_status')) for e in episodes for c in e['calls']),
        future_evaluation_tasks=0, skill754_new_calls=0,
        source_B_pass=sum(x['group'] == 'B' and x['verdict'] == 'PASS' for x in episodes),
        source_R_pass=sum(x['group'] == 'R' and x['verdict'] == 'PASS' for x in episodes),
        paired_added_successes=sum(x['category'] == 'R_ONLY_PASS' for x in pairs),
        paired_lost_successes=sum(x['category'] == 'B_ONLY_PASS' for x in pairs),
        attempts=attempts, teacher_calls=teacher_requests, episodes=episodes, pairs=pairs,
        costs={key: dict(value) for key, value in costs.items()},
        R_minus_B={key: costs['R'][key] - costs['B'][key] for key in costs['R'].keys() | costs['B'].keys()},
        unknown_request_ids=[x for x in sends if x not in settled], supplier_invoice_usd=None,
        cost_note='Known usage at frozen peak rates is not an invoice. Pending usage retains the original full reserve; current marginal cost excludes acquisition of the five baseline tools.',
        completion_ref=str(p.LIVE / 'Completion.json') if completion else None,
        actual_budget_snapshot=completion.get('budget') if completion else None,
        budget=plan['budget'], protected_old_files=len(p.read(p.RUN / 'Preservation.json')),
        offline_acceptance=p.read(p.RUN / 'Offline_Acceptance.json'),
        opportunity_clues_ref=str(p.RUN / 'Task_Opportunity_Clues.json'),
        additional_direct_natural_opportunities_confirmed=p.read(p.RUN / 'Task_Opportunity_Clues.json')['additional_direct_natural_opportunities_confirmed'],
        independent_transfer_claim=False, code_only_causal_effect_identified=False)
    write_json(p.OUT / 'Second_Error_Step_Acquisition_Result.json', result)
    lines = ['# 第二类错误职责获取：阶段记录', '', f'状态：`{status}`。Run：`{p.RUN.name}`；协议SHA：`{fingerprint(plan)}`。', '',
        '1. **模型是否把错误职责放进程序？** ' + ('见下方逐交付检查；不能只按来源答案判断。' if attempts else '尚未请求新候选，不能判断。'),
        '2. **来源与参数执行是否正确？** ' + ('见真实执行、未执行和验证记录。' if attempts else '本轮尚未执行；旧三份交付未执行的事实保留。'),
        '3. **Actor能否自主选择、调用并使用？** ' + ('见来源B/R调用链，返回送达与正确使用分开记录。' if episodes else '尚未进行。只有合格产物才能启动四局来源检查。'),
        '4. **错误是否仍藏在外部？** 旧helper将类别及上界留在适配器，已完整写入Teacher预览；新产物须根据代码、原始参数和真实返回单独审查。',
        '5. **后续不同任务在哪里？** 已曝光材料中记录了平方因子、可整除平方数、LCM存在性计数三条相邻需求；除1216外尚无直接适用确认。新未来题未读取、未筛选。',
        '6. **下一笔预算用于哪里？** ' + ('先按真实结果完成本轮结案；不自动转入未来评价。' if sends else '一次定向1216修订，必要时一次真实反馈修订；取得对症产物后才进行同协议来源B/R。'), '',
        f"新增Teacher {result['teacher_requests']}；Actor {result['actor_requests']}；Worker预留尝试 {len(worker_reserved)}（准备0）；合格新产物 {result['qualified_count']}。", '',
        '共同接口只调整提示及准确格式反馈，严格解析、原四轮、输出上限和调用窗口不变。归档坏消息仍拒绝；没有从正文提取执行。六项离线验收通过，全部是本地替身，不能当作真实Actor成功。', '',
        '1216原轨迹31→43→52→52来自更早两工具B。43是未独立评分的中间正确值；不能写成当前五工具基线重新失败。新B/R共同使用本次协议，不与旧成绩拼接。Teacher可见正确训练参考；不声称仅靠二元失败学习。', '',
        f"预算上限：Teacher2、Actor16、总模型18、Worker26、$2、在线4小时；截止北京时间2026-11-28 23:59:59。新授权缺失时不得调用，旧余额不继承。", '']
    if attempts:
        lines += ['| 交付 | 入口 | 来源执行 | 来源判定 | 参数通过/记录 | 合格 |', '| --- | --- | --- | --- | --- | --- |']
        for a in attempts:
            lines.append(f"| {a['attempt']} | {a['entry_point']} | {a['source_executed']} | {a['source_verdict']} | {sum(x.get('passed', False) for x in a['parameter_checks'])}/{len(a['parameter_checks'])} | {a['qualified']} |")
        lines += ['']
    if episodes:
        lines += ['| 条件 | 重复 | 状态 | 答案 | 评分 | 真实调度记录 |', '| --- | --- | --- | --- | --- | --- |']
        for e in episodes:
            lines.append(f"| {e['group']} | {e['repeat']} | {e['status']} | {e['final_answer']} | {e['verdict']} | {len(e['calls'])} |")
        lines += ['', f"配对新增成功{result['paired_added_successes']}，损失成功{result['paired_lost_successes']}。这是同一已曝光来源的两次重复，不是两道独立任务，也不是迁移效果。", '']
    lines += ['机器记录保存完整逐项引用、调用送达与尚待人工核对的参数/返回使用状态。当前费用只属于本轮增量，不代表从零获得全部基础技能的成本。', '',
        '相关文件：[共同交付协议](Shared_Delivery_Protocol_Update.md)、[定向获取协议](Second_Error_Step_Acquisition_Protocol.md)、[任务机会表](Task_Opportunity_Clues.md)。旧Run、旧候选、旧评分与结案均保持原样。']
    (p.OUT / 'Second_Error_Step_Acquisition_Result.md').write_text('\n'.join(lines) + '\n')
    return {key: result[key] for key in ('run_id', 'protocol_sha256', 'status', 'qualified_count', 'teacher_requests', 'actor_requests', 'reserved_worker_attempts')}


if __name__ == '__main__':
    print(json.dumps(report(), ensure_ascii=False, indent=2))
