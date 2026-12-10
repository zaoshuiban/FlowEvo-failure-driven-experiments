"""Finalize evidence only after all numbered acceptance categories pass."""
import json,hashlib,ast
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';MOD=Path(__file__).parent
read=lambda n:json.loads((OUT/n).read_text())
def save(n,o):(OUT/n).write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
accept=read('Acceptance_Status.json');assert len(accept)==30 and all(r['status']=='PASS' for r in accept)
manifest=read('Learn96_Public_Corpus_Manifest.json');assert manifest['counts']['N_pass_artifact']==65 and manifest['counts']['N_fail_artifact']==17
assert len(read('Remaining_Input_Readability.json'))+len(read('Real_Corpus_Readability.json'))==96
assert len(read('Public_Field_Provenance.json')['fields'])==96
packets=read('Teacher_Request_Preview.json');assert all(p['retained_examples']>0 for p in packets['packets'])
for p in packets['packets']:
 wire=json.dumps(p['body'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();assert hashlib.sha256(wire).hexdigest()==p['wire_sha256']
code=[]
for p in sorted(list(MOD.glob('*.py'))+list((MOD/'safety_runtime').glob('*.py'))):
 ast.parse(p.read_bytes());code.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p),'syntax':'PASS'})
save('Code_SHA_Manifest.json',code)
protocol=OUT/'Protocol.md';text=protocol.read_text()
addition='''
## Final Phase 0 supplement — 2026-12-08

Public layout v12-layout-1 is bound to the v2.2 archive/export writer and one authorized metadata probe. Only verified Learn IDs instantiate its exact paths. Archive members are never extractall'ed. Formal candidate eligibility requires the Locked receipt SHA; FAIL_NO_FINISH preserved outputs remain separate diagnostics.

Labels: PASS 65, formal FAIL 17, FAIL_NO_FINISH 14. Readable terminal candidates: PASS 65, formal FAIL 17. FAIL_NO_FINISH preserved candidates: 3; no saved output found in the authorized exact member for 11. All 96 original public inputs are readable. No private range is used to populate public_task_meta.

Budget uses the user-approved 2026-12-08 official-price plan snapshot and locally measured UTF-8 wire bytes plus a 4096-byte/token reserve. The reviewed repository wire estimator uses UTF8_BYTES_PLUS_256_UPPER; the new packet reserve is more conservative. No standalone DeepSeek tokenizer module was found in the one-level source filename inventory; no separate tokenizer invocation is claimed. No live remote model/price/tokenizer certification occurred at API=0. First authorized requests must reconcile actual usage, stop on reservation drift, and preserve UNKNOWN reservations. This absence of remote certification is not a Phase 0 blocker under the user's latest ruling.

Guard runtime is 384 MiB, network none, non-root, readonly root, 30-second shared wall limit including cleanup reserve; fsize is 8 MiB (Docker units are bytes). Macro/DDE/OLE/ActiveX/external packages are diagnosed as UNSUPPORTED before LO. Runtime uses a separate empty profile, strongest macro policy, and no admitted active contents. No recalculation observation is automatically a production business rejection. Cache defaults disabled; explicit deterministic keys bind content and all runtime/profile policies.

All synthetic Guards, local actors and synthetic scorer callbacks are acceptance fixtures, excluded from H0 and Teacher evidence. The real-corpus control is readability plus constant-status Gate2a arithmetic; it does not establish diagnostic validity or task rescue. Official Scoring remains zero.

PREPARATION_COMPLETE_AWAIT_PHASE1 does not grant network authority. Phase 1 and Phase 2 CLI routes remain disabled pending independent explicit authorization. No paid stage deadline has started.
'''
if '## Final Phase 0 supplement' not in text:protocol.write_text(text+addition)
h0=read('H0_Freeze.json');h0.update(status='FROZEN_OFFLINE_ACCEPTED',protocol_sha256=sha(protocol),actor={'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'max_request_output':8192},prompt='Use the public instruction and public input workbook. Use Bash/Python tools as needed. Submit the declared output workbook once. No official scoring feedback is available.',code_manifest_sha256=sha(OUT/'Code_SHA_Manifest.json'),default_handoff='handoff_0_v1',guard_count_limit=12,official_scoring_limit=1);h0['source_sha']=sha(MOD/'neutral_executor.py');h0['effective_config_sha']=hashlib.sha256(json.dumps({k:h0[k] for k in ('config','image','limits','actor','prompt','code_manifest_sha256','protocol_sha256','default_handoff')},sort_keys=True).encode()).hexdigest();save('H0_Freeze.json',h0)
for packet in packets['packets']:
 payload=json.loads(packet['body']['messages'][1]['content']);payload['parent_harness_sha']=h0['effective_config_sha'];payload['current_harness']=h0['config'];payload['sandbox']={'memory_mib':384,'network':'none','readonly_root':True,'guard_seconds':30,'max_active_guards':3,'guard_interface':'check_artifact(input_xlsx_path, output_xlsx_path, public_task_meta)','allowed_meta':['public_instruction','public_input_roles','public_output_contract']};payload['public_protocol']={'repair_before_fallback':True,'fallback_count':1,'old_output_removed_before_script':True,'bash_before_finish':True,'handoff_default':'handoff_0_v1','official_scoring_visible':False}
 packet['body']['messages'][1]['content']=json.dumps(payload,ensure_ascii=False,sort_keys=True)
 wire=json.dumps(packet['body'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode();packet['wire_sha256']=hashlib.sha256(wire).hexdigest();packet['input_byte_upper_plus_reserve']=len(wire)+4096;assert len(wire)+4096<=100000
save('Teacher_Request_Preview.json',packets)
ep=read('Episode_Envelope_Protocol.json');ep['integration_status']='PASS: isolated UsageUpperBudget/PersistentBudget under fsynced outer episode intent and stage lock; actual usage reconciliation and restart/UNKNOWN tests';save('Episode_Envelope_Protocol.json',ep)
phase2=read('Phase2_Identity_Freeze.json')
for row in phase2['queue']:row['arm']={'champion':'H0','candidate':'H_auto'}.get(row['arm'],row['arm'])
save('Phase2_Identity_Freeze.json',phase2)
g=read('Guard_Runtime_Freeze.json');g.update(status='FROZEN_OFFLINE_ACCEPTED',launcher_sha256=sha(MOD/'recalc_runtime.py'),sandbox_sha256=sha(MOD/'guard_sandbox.py'),remaining=[],final_integration_evidence='Final_LO_Integration.json',adversarial_evidence='Adversarial_Tests.json',cache_default='DISABLED',shared_timeout_seconds=30);save('Guard_Runtime_Freeze.json',g)
provenance=read('Safety_Infrastructure_Provenance.json');provenance['limitation']='No whole historical controller is imported. Safety transport modules are isolated with extracted dependencies; strict delivery parser is a documented thin adaptation. No real network call is made.';provenance['new_module_sha_manifest']='Code_SHA_Manifest.json';save('Safety_Infrastructure_Provenance.json',provenance)
budget=read('Budget_Preview.json');budget.update(status='FROZEN_UNDER_USER_ZERO_API_POLICY',wire_estimator='UTF8_BYTES_PLUS_4096',standalone_tokenizer_invoked=False,remote_authentication=False,actual_usage_policy='reconcile first independently authorized real usage; stop on reservation drift',budget_preview_is_actual_invoice=False);save('Budget_Preview.json',budget)
(OUT/'Budget_Preview.md').write_text('''# 冻结预算预览

本阶段 Model / Teacher / Actor / Official Scoring = 0。使用用户批准的 2026-12-08 官方标价计划快照；未在 0 API 下做实时远程认证，实际以首次授权后真实 usage 结算。

Actor 每局上界按 200000 输入、32000 输出计算为 $0.0984。Pilot48 批准入仅检查 $4.7232，不产生整批预留。$10 可覆盖两批理论最坏费用；第三轮需已结算余额足够启动完整批次。最多三轮，不扩大到第四轮。Teacher 最多六次：$1.57056768；Phase2 的 80 局上界 $7.872；均未授权执行。

本地测量冻结 wire UTF-8 字节数，采用 bytes+4096 保守预留。已审阅仓库原请求写入器的 bytes+256 算法；未声称执行了独立 tokenizer 模块。此冻结口径依用户新指令不阻塞 Phase0。缓存折扣不影响比较，invoice_actual=None。

逐局包络覆盖真实请求；批检查不扣费；UNKNOWN/pending 不释放。阶段外层锁覆盖请求账本，写前意图 fsync；直接 reconcile_usage，不先 legacy settle 再重复结算。恢复沿用原截止时间。
''')
policy=read('Public_Read_Policy.json');policy.update(runtime_status='FROZEN_EXACT_LAYOUT',layout_schema='Learn96_Public_Layout_Schema.json',exact_registry='Bound_Public_Path_Registry.json',workbook_projection='OOXML structure, SHA and readonly isolated openpyxl readability; no cell values to terminal',archive_policy='exact regular member only, bounded entries/bytes, reject traversal/links/collisions');save('Public_Read_Policy.json',policy)
manifest['status']='FROZEN_PUBLIC_CORPUS';manifest['counts']['N_input_readable']=96;manifest['counts']['N_fail_no_finish_without_saved_output']=11;manifest['N_source_groups']=len({r['source_group_id'] for r in manifest['records']});save('Learn96_Public_Corpus_Manifest.json',manifest)
local=[json.loads(l) for l in (OUT/'Local_Dispatch.jsonl').read_text().splitlines()];kinds=Counter(r['kind'] for r in local)
save('Local_Compute_Report.json',{'scope':'All instrumented workload/container dispatches in this continuation; earlier user-accepted v12 fixtures retain their original receipts, their missing dispatch totals are not invented','dispatches':len(local),'by_kind':dict(kinds),'wall_seconds_sum':sum(r['elapsed_seconds'] for r in local),'physical_recovery_plus_one_dispatches':kinds['recovery_plus_one'],'model_requests':0})
zero='# Zero API 验收\n\n30 / 30 项 PASS。Model API = Teacher = Actor = Official Scoring = 0；Future 正文读取 = 0；Pilot/Dev 执行 = 0。\n\n真实数据：96 份输入、65 份 PASS 终态、17 份正式 FAIL 终态、3 份 FAIL_NO_FINISH 保存工件通过容器可读性检查。真实工件 Gate2a 常量对照与合成有效 Guard 测试分别报告，不宣称真实诊断有效性或救回收益。\n\n|编号|验收|结果|证据|\n|---|---|---|---|\n'
for row in accept:zero+=f"|{row['test_id']}|{row['name']}|{row['status']}|{', '.join(row['evidence'])}|\n"
zero+='\n本地派发与时间见 Local_Compute_Report.json / Local_Dispatch.jsonl。此前用户认可的回执单列保留，不虚构其未记录的总派发数。合成评分回调仅验证身份与一次性调用，不是正式评分。测试通过证明列出的行为，不证明任意生成代码数学上绝对安全。\n';(OUT/'Zero_API_Report.md').write_text(zero)
(OUT/'Code_Evidence_Map.md').write_text('''# 代码证据映射

七个指定基础设施文件已逐项审阅；原 router、Layer A、Pre-Lock、实质 Diff 与 LoopMonitor 策略未导入。CLEANUP 精确提取并用真实容器及合成进程消失竞态验收。安全传输/账本依赖闭包在 safety_runtime/ 隔离，strict_object 使用无值错误的薄适配。来源及新文件 SHA 见 Safety_Infrastructure_Provenance.json、Code_SHA_Manifest.json。

中性执行入口：neutral_executor.py + execution_session.py；受限 DSL：operator_schema.py；Guard：guard_sandbox.py + recalc_runtime.py；读取绑定：public_read_guard.py + bind_corpus.py + trace_projection.py；请求预览：freeze_packets.py；分档晋升：evolution.py；账本：accounting.py + transport_adapter.py。scorer_bridge.py、teacher_packet.send 与付费 CLI 均在准备模式拒绝实际调用。
''')
# Add exact bootstrap identities to the audit without any source values.
audit=read('Corpus_Read_Audit.json');source_paths={ROOT/'FlowEvo/src/failure_evo'/n for n in ('compiled_v32.py','compiled_v32_executor.py','spreadsheet_domain_v23.py','teacher_sse_transport_v2.py','deadline_transport.py','persistent_budget.py','spreadsheet_budget_v2.py')}
for entry in read('Bootstrap_Extension_Registry.json'):source_paths.add(ROOT/entry['path'])
for p in sorted(source_paths):audit['events'].append({'path':str(p),'role':'bootstrap_code_review','allowed':True,'raw_file_sha256':sha(p),'projected_sha256':sha(p),'dropped_non_allowlist_count':0,'purpose':'exact source review or safety symbol extraction; no runtime data'})
save('Corpus_Read_Audit.json',audit)
(OUT/'Preparation_Result.md').write_text('''# PREPARATION_COMPLETE_AWAIT_PHASE1

Phase 0 在原 v12 目录完成；30 项（原 28 + 嵌套投影 2 项）零 API 行为验收全部通过。未启动付费阶段。

|项目|实际结果|
|---|---|
|四集身份|96 / 24 / 40 / 196；ID 与 source_group 跨集交集均为 0|
|Learn 标签|65 PASS、17 正式 FAIL、14 FAIL_NO_FINISH；不再误标为基础设施 UNVERIFIED|
|可读正式终态|N_pass_artifact = 65；N_fail_artifact = 17；均核验 Locked 回执与候选 SHA|
|未 finish 的保存工件|3 份诊断工作簿；另外 11 条未在授权精确归档成员中找到保存输出，不混入正式 FAIL 池|
|公开输入|96 / 96 通过只读容器 openpyxl 检查|
|Guard/LO|真实 384 MiB、无网络、只读根环境下重算副本；原 SHA 不变；宏/外链等活跃内容不进入重算；故障不计拒绝|
|执行器|H0 Direct 无 Guard/无 fallback；中性 Compiled 修复优先，清理旧输出；Direct bash 串行后静止封存；后台写入阻止快照|
|共享身份|Guard 与合成评分回调使用同一不可变 candidate_sha；正式评分为 0|
|Gate2a|真实工件可读性与常量状态对照、独立合成 Guard 组合门槛已验收；没有 Teacher 生成的正式 Guard，不宣称已诊断或救回真实失败|
|预算|旧安全账本隔离集成；包络覆盖子请求、批准入不扣费、UNKNOWN 不释放；恢复不延长截止时间|
|请求预览|三轮样本冻结；完整独立正向消息包与 wire SHA 已保存，全部不可发送。后续轮的冠军配置需在实际获授权时按固定样本重新绑定|

Model API = 0；Teacher = 0；Actor = 0；Official Scoring = 0；Future 内容读取 = 0。没有 Pilot24/Dev40 运行，没有修改旧 v11 现场，没有 git 提交或推送。

预算依用户批准的 2026-12-08 标价快照和保守字节预留冻结；未做实时远程认证，也未声称执行独立 tokenizer。首次获授权的真实请求必须按真实 usage 结算并拒绝预算漂移。最多三轮；$10 能覆盖两批最坏费用，第三批仅在结算后余额满足完整批次准入时可开始。

本次续跑的本地派发已记录，含单次物理恢复 +1；此前用户认可的测试保留原回执，不虚构缺失的旧派发总数。结果仅证明列出的离线验收，不是所有未来工作簿都能在限额内重算或生成 Guard 有效的保证。

详见 Acceptance_Status.json、Zero_API_Report.md、Learn96_Public_Corpus_Manifest.json、Safety_Infrastructure_Provenance.json、Local_Compute_Report.json。当前无阻塞本次 Phase0 的未通过项。停止等待新的 Phase1 明确授权；当前程序中的模型与正式评分发送入口仍拒绝运行。
''')
identity=read('Run_Identity.json');identity.update(status='PREPARATION_COMPLETE_AWAIT_PHASE1',reason=None,acceptance_passed=30,model_api=0,teacher=0,official_scoring=0);save('Run_Identity.json',identity)
required=['Protocol.md','Code_Evidence_Map.md','Safety_Infrastructure_Provenance.json','Public_Read_Policy.json','Corpus_Read_Audit.json','Dataset_Identity_Audit.json','Learn96_Public_Corpus_Manifest.json','Round_Sampling_Freeze.json','H0_Freeze.json','Operator_DSL.schema.json','Gate2a_Protocol.json','Gate2b_Protocol.json','Teacher_Request_Preview.json','Pilot24_Queue_Identity_Freeze.json','Phase2_Identity_Freeze.json','Zero_API_Report.md','Budget_Preview.json','Budget_Preview.md','Preparation_Result.md','Public_Path_Registry.json','Path_Discovery_Audit.json','Public_Field_Provenance.json','Guard_Runtime_Freeze.json','Guard_Recalc_Zero_API.json','Handoff0_Freeze.json','State_Transition_Tests.json','Episode_Envelope_Protocol.json','Budget_No_Double_Count_Test.json','Revision_1_1_Change_Log.md','Learn96_Public_Layout_Schema.json']
for n in required:assert (OUT/n).is_file()
save('Delivery_Manifest.json',{'status':'PREPARATION_COMPLETE_AWAIT_PHASE1','files':[{'file':n,'sha256':sha(OUT/n)} for n in required],'acceptance_sha256':sha(OUT/'Acceptance_Status.json'),'code_manifest_sha256':sha(OUT/'Code_SHA_Manifest.json')})
print(json.dumps({'status':'PREPARATION_COMPLETE_AWAIT_PHASE1','acceptance_passed':30,'required_files':len(required),'model_api':0}))
