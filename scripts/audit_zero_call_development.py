"""Read-only episode audit; all new evidence is exposed development material."""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import re
from pathlib import Path

import continue_frozen_package_transfer as c
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import (SYSTEM, actor_messages, parse_action,
                                             validate_actor_messages)
from failure_evo.workflow_protocol_v2 import prepare, Limits
from code_math.no_gold import PublicMathTask

p=c.p
RUN=p.REPO/'runs/natural_zero_call_development_20261124'
OUT=p.REPO/'reports'/RUN.name
ROLE='EXPOSED_DEVELOPMENT_DIAGNOSTIC'

# Host analysis, never a source of Actor messages or automatic parameters.
# Old strata/scores are loaded separately and are never overwritten.
ANNOTATIONS={
 'math-train-number_theory-49': dict(intermediate='10 的乘法分拆及指数模式；比较 2^9 与 2^4·3。',
  program_part='factorize 可分解 10，不能枚举全部指数模式或选择最小整数。',
  supplied='题面仅给约数数目 10；未显式给分解，但 10=2·5 很简单。',
  observed='四局均自行列 10=10 或 5·2，对比 512 和 48。', burden='TRIVIAL',
  gap='未见该局部分解错误；程序不能替代最小化推理。'),
 'math-train-intermediate_algebra-920': dict(intermediate='模 x²−x−1 的幂系数 F15、F16、F17。',
  program_part='由 D_n=F_(n+1)，2×n 匹配可给系数；多项式到递推的映射仍由 Actor 完成。',
  supplied='题面给多项式除式，未给 Fibonacci 系数或匹配模型。',
  observed='四局均由根的二次关系得到 Fibonacci，再解两个系数方程。',burden='AUXILIARY',
  gap='系数计算可委托；未观察到系数错。关键建模及消元不由函数包办。'),
 'math-train-number_theory-501': dict(intermediate='b≤15 的质因数指数，及 τ(b^n)=∏(ne+1)。',
  program_part='factorize 可给候选底数的质指数；不能搜索最优底数或代算约数公式。',
  supplied='题面给 b,n 的范围，不给分解；底数很小。',
  observed='四局选择 12=2²·3、n=15，答案 496。部分最终解释对其他底数的约数数目有错，主答案仍正确。',
  burden='TRIVIAL',gap='附带解释问题在约数公式/代入，不是 12 的分解；旧 PASS 不改。'),
 'math-train-number_theory-215': dict(intermediate='729=3^6，以及约数乘积对应的指数方程。',
  program_part='分解 729；仍需推导 a(a+1)/2=6。',supplied='只给 729，未给 3^6。',
  observed='四局均立即识别 729=3^6，推得 n=27。',burden='LOW',gap='未见局部分解失误。'),
 'math-train-number_theory-360': dict(intermediate='159137 的不同质因子，尤其最大两个。',
  program_part='完整分解 11·17·23·37；Actor 还需排序取差。',supplied='未提供任何分解结构。',
  observed='四局均试除得到 11,17,23,37，再得差 14；首次输出约 236–315 tokens。',
  burden='NONTRIVIAL_FACTORING',gap='有明确可计算量，已有轨迹可靠完成；尚无执行带来净收益的证据。'),
 'math-train-number_theory-86': dict(intermediate='15=3·5 与 n=15t² 的上界。',
  program_part='可分解 15，不能推导平方条件/整数根上界。',supplied='给乘数 15，未写 3·5；分解很简单。',
  observed='四局推导 t≤8，答案 8。',burden='TRIVIAL',gap='未见需要该工具修复的局部分解。'),
 'math-train-number_theory-744': dict(intermediate='靠近 87/2 的数是否为合数。',
  program_part='可检查 43、42、45 的素因子；候选数须由 Actor 自己选择。',
  supplied='给总和 87，未给候选或分解。',observed='排除 43/44，使用 42/45，差 3；个别轨迹多列了一批合数。',
  burden='TRIVIAL',gap='未见素性判断错；寻找最小差仍是后续逻辑。'),
 'omni-row-754': dict(intermediate='一行长度 10 的单格/水平二格铺法数；两行独立组合。',
  program_part='一行铺法与 2×10 完美匹配双射，局部数为 89；原题两行需相乘。',
  supplied='给 2×10 和两类砖，未给计数或独立组合公式。',
  observed='B/r1 首轮复杂状态建模耗尽 4096 tokens；后续错误地强制两行对齐，得到 89。其余三局 7921。',
  burden='MODELING_NOT_LOCAL_COUNT',gap='B 失败的单向递推 89 正确；直接拿函数的 89 仍会错，必须独立组合为 89²。'),
 'omni-row-1790': dict(intermediate='101101101101 的完整质因数与最大质因数。',
  program_part='可算 7·11·13·101²·9901；在允许 bound 足够时覆盖这段计算。',
  supplied='给整数和最大质因子是四位数的提示；未给分解结构。',
  observed='B/r0/s0 反复误算 101×9901=999901，4096 tokens 后 length；s1 恢复，最终 9901。其他三局正确。',
  burden='OBSERVED_COMPUTATION_ERROR_AND_RECOVERY',gap='可用分解程序承担实际出错的计算，但该局最终恢复；未证明调用能节省成本或导致 R 优势。'),
 'math-train-algebra-568': dict(intermediate='ab=2(a+b) 化为 (a−2)(b−2)=4 后枚举因子对。',
  program_part='可给 4=2²，不能推导方程、因子对与排除正方形。',supplied='题面连中间量 4 都未直接给出。',
  observed='四局自行枚举 (1,4),(2,2)，取 3×6，周长 18。',burden='TRIVIAL',gap='主要是代数建模；分解 4 无明显计算负担。'),
 'omni-row-2087': dict(intermediate='gcd(42,72)=6、达到差 6 的倍数及严格三角不等式。',
  program_part='分别分解 42、72 可辅助 gcd；不能构造整数倍数或推导第三边。',
  supplied='给 42、72，未给 gcd；可用欧几里得法而不分解。',
  observed='四局最终用差 6 与第三边 7；B/r0 在首响应中改进了较差候选。',
  burden='LOW_ALTERNATIVE_GCD',gap='搜索见证的过程不是因数分解错误；现有函数只提供可替代的辅助量。'),
 'math-train-number_theory-123': dict(intermediate='150280 的不同质因子。',
  program_part='完整分解 2³·5·13·17²，Actor 再按不同素数求和。',supplied='题面未给分解结构。',
  observed='四局自行试除得到 2,5,13,17，求和 37；首响应约 173–212 tokens。',
  burden='NONTRIVIAL_FACTORING',gap='存在真实计算量，已有轨迹均正确且较短；收益机会有限但不是不适用。'),
 'omni-row-1216': dict(intermediate='n=3^a s²，按 a=0,1,2,4,6 分别限制 s。',
  program_part='factorize 只给 9=3²；不计算依指数变化的上界和计数。',supplied='给 9，未写 3²，但平方结构很简单。',
  observed='B/r1 各轮表达的答案 31→43→52→52；R/r0 也从 31 恢复到 43；其他两局正确。',
  burden='BOUND_AND_AGGREGATION',gap='B/r1 错把 a=1 的上界当 a=0，21+21 而非 21+12；已知道 9=3²，分解函数不能消除该错误。'),
}

def rel(path): return str(Path(path).relative_to(p.REPO))
def put(path, value): immutable(path,value)
def digest_text(text): return hashlib.sha256(text.encode()).hexdigest()

def audit():
    c.verify()
    tasks={x['task_id']:x for x in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
    meta=[x for x in p.read(p.RUN/'Evaluation_Metadata.json') if x['primary_stratum']!='control']
    assert len(meta)==13 and set(ANNOTATIONS)=={x['task_id'] for x in meta}
    labels=p.read(p.RUN/'private/Evaluation_Labels.json')
    table=[]; wires=[]; responses=[]; protected={}; special=[]
    def protect(path):
        path=Path(path);protected[rel(path)]=p.sha(path)
    for path in [c.OUT/'Continuation_Final_Result.md', c.OUT/'Continuation_Final_Result.json',
                 c.RUN/'Continuation_Freeze.json',c.LIVE/'Completion.json',c.LIVE/'budget.jsonl',
                 p.LIVE/'Completion.json',p.LIVE/'budget.jsonl',p.RUN/'Freeze.json',
                 p.RUN/'Evaluation_Public_Tasks.json',p.RUN/'Evaluation_Metadata.json',
                 p.RUN/'private/Evaluation_Labels.json',p.RUN/'private/Evaluation_Scoring.json',
                 p.RUN/'Schedule.json',p.RUN/'Acceptance.json',p.RUN/'Enhanced/Cards.json']:
        protect(path)
    for card in p.enhanced():protect(card['code_path'])
    for m in meta:
        tid=m['task_id'];task=PublicMathTask.parse(tasks[tid]); eps=[]
        for repeat in range(2):
            for group in ('B','R'):
                folder=c.episode_folder(c.LIVE,tid,repeat,group)
                for path in folder.rglob('*'):
                    if path.is_file() and not path.name.endswith('.lock'):protect(path)
                logs=c.rows(folder/'requests.jsonl'); indexed=list(enumerate(logs,1))
                reqs=[(i,r) for i,r in indexed if r['kind']=='NO_GOLD_REQUEST']
                raws=[(i,r) for i,r in indexed if r['kind']=='RAW_RESPONSE']
                assert len(reqs)==len(raws)==4
                lock=p.read(folder/'Locked.json');score=p.read(folder/'score.json')
                start=c.rows(folder/'controller.jsonl')[0]['payload']
                assert start['policy']==asdict(p.POLICY)
                catalog=p.prior.catalog(p.base() if group=='B' else p.enhanced())
                ep=dict(task_id=tid,group=group,repeat=repeat,final_answer=lock['final_answer'],
                    verdict=score['math_verdict'],lock_ref=rel(folder/'Locked.json'),score_ref=rel(folder/'score.json'),
                    reason_not_calling='UNKNOWN_NOT_STATED',behavior='NO_EXPLICIT_TOOL_DISCUSSION',
                    interpretation='No stated selection rationale; mathematical self-computation does not prove deliberate rejection.',
                    input_tokens=lock['input_tokens'],output_tokens=lock['output_tokens'],responses=[])
                for step,((reqline,rr),(rawline,rawrow)) in enumerate(zip(reqs,raws)):
                    req=rr['payload'];response=rawrow['payload']['response'];rid=req['request_id']
                    assert rid==rawrow['payload']['request_id']
                    body=validate_actor_messages(req['wire']['messages'])
                    assert body['problem']==task.problem and body['catalog']==catalog
                    assert body['remaining_requests']==4-step and body['calls_allowed']==(step<2)
                    assert body['transcript']==lock['public_transcript'][:step]
                    reconstruction=prepare(actor_messages(task,catalog,body['transcript'],remaining_requests=4-step),
                        limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0.0)
                    assert reconstruction.body==req['wire'] and reconstruction.sha256==req['wire_sha256']
                    sent=[r for r in logs if r['kind']=='SEND_STARTED' and r['payload']['request_id']==rid]
                    assert len(sent)==1
                    http=folder/'http'/fingerprint(rid)
                    complete=p.read(http/'Response_Complete.json');identity=p.read(http/'Request_Identity.json')
                    assert complete['request_id']==identity['request_id']==rid
                    assert complete['wire_sha256']==identity['wire_sha256']==req['wire_sha256']
                    assert complete['body_complete'] and p.sha(http/'response.complete.bin')==complete['body_sha256']
                    assert p.read(http/'response.complete.bin')==response
                    if step<2:
                        wires.append(dict(task_id=tid,group=group,repeat=repeat,step=step,request_id=rid,
                            request_ref=rel(folder/'requests.jsonl'),line=reqline,record_hash=rr['record_hash'],
                            wire_sha256=req['wire_sha256'],response_receipt=rel(http/'Response_Complete.json'),
                            catalog_ids=[x['operation_id'] for x in catalog],catalog_complete=True,
                            callable_action_visible=True,calls_allowed=body['calls_allowed'],
                            exact_frozen_wire=True,conflicting_final_only_requirement=False))
                    msg=response['choices'][0]['message'];text=msg['content']
                    try:parsed=parse_action(text,remaining_requests=4-step);error=None
                    except (ValueError,TypeError,KeyError) as exc:parsed=None;error=dict(type=type(exc).__name__,message=str(exc))
                    # Scan all text for tool-channel/native calls and even JSON
                    # objects embedded in invalid prose. Never execute recovered objects.
                    embedded=[];decoder=json.JSONDecoder()
                    for match in re.finditer(r'\{',text):
                        try:obj,_=decoder.raw_decode(text[match.start():])
                        except ValueError:continue
                        if isinstance(obj,dict) and obj.get('action')=='call':embedded.append(dict(offset=match.start(),object=obj))
                    markers=[dict(offset=x.start(),text=text[max(0,x.start()-60):x.end()+80]) for x in re.finditer(
                        r'(?i)\b(?:tools?|catalog|operation_id|external|calling|invoke|invocation|arguments|factorize|count_perfect_matchings|hamilton)\b|工具|调用|["\x27]action["\x27]\s*:\s*["\x27]call',text)]
                    item=dict(task_id=tid,group=group,repeat=repeat,step=step,request_id=rid,
                        raw_response_ref=rel(folder/'requests.jsonl'),line=rawline,record_hash=rawrow['record_hash'],
                        body_ref=rel(http/'response.complete.bin'),content_sha256=digest_text(text),
                        finish_reason=response['choices'][0]['finish_reason'],usage=response['usage'],
                        parser_action=parsed['action'] if parsed else 'PARSE_REJECTED',parser_error=error,
                        native_call_fields={k:msg[k] for k in ('tool_calls','function_call') if k in msg},
                        embedded_calls=embedded,tool_marker_hits=markers,
                        observed_public_feedback=lock['public_transcript'][step]['feedback'] if step<3 else None)
                    assert not item['native_call_fields'] and not embedded and item['parser_action']!='call'
                    if markers:
                        # Actual raw hit review: closing DSML delimiters on work,
                        # not a named invocation, arguments, or call action.
                        assert all('DSML' in x['text'] for x in markers), 'NEW_TOOL_MENTION_REQUIRES_REVIEW'
                        item['marker_review']='CLOSING_DSML_TAGS_ONLY_ON_WORK_NOT_A_CALL'
                        special.append(item)
                    if item['finish_reason']=='length':special.append(item)
                    responses.append(item);ep['responses'].append(item)
                tools=c.rows(folder/'tools.jsonl')
                assert not any(r['kind']=='FROZEN_CALL_STARTED' for r in tools)
                eps.append(ep)
        row=dict(task_id=tid,original_stratum=m['primary_stratum'],original_label=labels[tid],
            public_problem=task.problem,problem_sha256=fingerprint(task.problem),
            review=ANNOTATIONS[tid],episodes=eps,
            B_verdicts=[e['verdict'] for e in eps if e['group']=='B'],
            R_verdicts=[e['verdict'] for e in eps if e['group']=='R'])
        table.append(row)
    put(RUN/'Preservation.json',protected)
    put(RUN/'private/Task_Review.json',table)
    put(RUN/'Wire_Audit.json',wires);put(RUN/'Response_Audit.json',responses)
    put(RUN/'Key_Evidence.json',special)
    summary=dict(role=ROLE,tasks=13,episodes=52,actual_first_two_wires=len(wires),raw_responses=len(responses),
        parsed_actions=dict(Counter(r['parser_action'] for r in responses)),
        behavior_counts={'NO_EXPLICIT_TOOL_DISCUSSION':52},reason_not_calling='UNKNOWN_NOT_STATED',
        actual_call_count=0,lost_legal_calls=0,embedded_invalid_calls=0,native_call_fields=0,
        wire_mismatch=0,interface_blocker_evidence=False,dsml_closing_tag_responses=len([r for r in responses if r.get('marker_review')]),
        length_limited_responses=[r['request_id'] for r in responses if r['finish_reason']=='length'],
        old_final_results={'B_PASS':24,'B_runs':26,'R_PASS':26,'R_runs':26},
        path='C_PREPARE_BOUNDED_CALL_DIAGNOSTIC',
        rationale='Most auxiliary quantities are easy and both final B failures are outside local function responsibility. However three factoring tasks have unsupplied nontrivial computations, including a real 4096-token arithmetic error/recovery on omni-row-1790. Normal wires plus no stated tool rationale leave selection vs parameter construction unobserved. Not chosen merely because calls=0.',
        selection_rule='Both original grid tasks + first two credible factor tasks in original order; do not substitute omni-row-1790 or choose B failures.',
        named_function_ability='NOT_TESTED',new_model_requests=0,new_workers=0,old_records_changed=0)
    put(RUN/'Audit_Summary.json',summary)
    write_report(table,summary)
    return summary

def write_report(table,s):
    OUT.mkdir(parents=True,exist_ok=True)
    lines=['# 零调用开发诊断','',f'标记：`{ROLE}`。13 道题已曝光，旧评分和续跑结案均不变。',
      '', '现有题目有少量可由程序承担的非平凡计算，但多数相关标签只表示数学上可映射，并不表示高收益机会。三个较明确的分解需求是 159137、101101101101、150280；旧轨迹已完成它们。',
      '没有找到零调用的具体接口阻断：104 份前两轮实际 wire 与冻结模板和目录一致；208 份原始响应没有合法、嵌入式或原生通道调用被遗漏。52 局均未明确讨论工具，选择原因记 UNKNOWN，不能代写为“拒绝工具”或“认为不适用”。',
      '给出函数名称后能否自行构造参数和使用返回，目前尚未测试。选择路径 C，准备一次四题诊断；这不是新的独立迁移结果，也不用于估计稳定准确率提升。新调用需单独授权，当前新增模型 0、Worker 0。',
      '下一步先分辨工具选择与参数建模；之后按训练流中的真实计算错误、计算负担和重复需求安排学习投入。重复需求用于排序，不是“先有两个来源才准学习”的门槛。',
      '', '## 任务需求与实际行为（13 行）','',
      '| 任务 | 需要的量、程序边界与题面供给 | Actor 实际处理及开发判断 | B 两次 | R 两次 |',
      '|---|---|---|---|---|']
    for t in table:
        a=t['review'];link=p.REPO/t['episodes'][0]['lock_ref']
        demand=' '.join(a[k] for k in ('intermediate','program_part','supplied'))
        behavior=' '.join(a[k] for k in ('observed','gap'))
        lines.append(f'| [{t["task_id"]}]({link}) | {demand} | {behavior} | {" / ".join(t["B_verdicts"])} | {" / ".join(t["R_verdicts"])} |')
    lines += ['', '## 关键证据与边界','',
      '两处 B 终局失败不能归为局部函数算错：754/r1 正确得到单向 89，却漏掉两行独立组合；1216/r1 已知道 9=3²，但 a=1 错沿用 a=0 的计数上界。后者各轮表达的答案 31→43→52→52，保存中途修复后退步的事实，旧终局仍 FAIL。',
      '1790/B/r0/s0 把 101×9901 算成 999901 并重复纠结，provider 明确记 finish_reason=length、completion_tokens=4096；s1 自行恢复，终局仍 PASS。其全局输出 5103 tokens，其他三局为 794、950、1111。这是计算负担证据，不证明 R 的较短响应由未调用的代码造成。754/B/r1/s0 也耗尽 4096 tokens，问题是整题状态建模。',
      '题面没有直接给出这些目标数的完整质因数分解；10、15、9、4 等是很容易识别的结构，不能混写为“题面已给分解”。三个非平凡目标不能被这一简化说法抹去。',
      f'严格解析分布：{canonical(s["parsed_actions"])}。33 份格式拒绝中未发现调用丢失；6 份 work 响应附带 DSML 关闭标签，并无函数/参数调用。此处保留为交付格式观察，不据此改解析器或补算旧执行。',
      '前两轮 system 明确允许自身计算，calls_allowed=true，给出 action:call / operation_id / arguments；reply_instruction 允许调用。仅后两轮要求数值提交并关闭外部调用，与冻结四轮一致。R 五项完整契约、B 两项共同契约的身份、参数和返回说明逐次核对；目录没有在公开投影中丢失。',
      '固定四题为 math-train-number_theory-49、math-train-intermediate_algebra-920、math-train-number_theory-501、omni-row-754。按原顺序取两道质因子题，另取全部两道匹配题，不因 1790 的计算错误替换题目。两道因子题很简单，所测主要是调用衔接，不能视为充分增益机会。',
      '条件 A 为原 R；条件 B 仅增加统一的函数名指示，参数由 Actor 形成。两组保持原目录、四轮、前两轮调用窗口和两次调用上限。B 提供选择信息，不能称为原设置自主复用。最多 8 局、32 请求、16 Worker，Teacher 0，授权后一次完成，不改提示、不补题、不追加重复。',
      '', '## 可追溯附件','',
      f'- [逐题完整审查与私有适用依据]({RUN / "private/Task_Review.json"})（仅宿主分析，禁止送 Actor）。',
      f'- [104 份实际 wire 逐条校验]({RUN / "Wire_Audit.json"})。',
      f'- [208 份完整响应的解析、原文位置和哈希]({RUN / "Response_Audit.json"})。',
      f'- [截断与 DSML 的原始证据索引]({RUN / "Key_Evidence.json"})。',
      f'- [旧记录保护清单]({RUN / "Preservation.json"})。',
      '', '所有源码、旧请求和原始响应保持原字节；新审查只生成派生文件。没有新候选、算法修订、未来题筛选、传输改造或真实 Actor smoke。']
    path=OUT/'Zero_Call_Development_Result.md'
    content='\n'.join(lines)+'\n'
    if path.exists() and path.read_text()!=content:raise ValueError('AUDIT_REPORT_ALREADY_FROZEN')
    path.write_text(content)

if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(canonical(audit()))
