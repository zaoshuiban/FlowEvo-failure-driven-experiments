import hashlib,json
TOPOLOGY_KEYS={'type','mode','max_probe_turns','max_script_turns','max_repairs','enable_fallback','fallback_mode','max_fallback_turns','reset_workspace_on_fallback','fallback_on'}
def validate_topology(o):
    if set(o)!=TOPOLOGY_KEYS or o['type']!='TopologyOperator' or o['mode'] not in ('direct','compiled'):raise ValueError('TOPOLOGY_SCHEMA')
    for k in ('max_probe_turns','max_script_turns','max_repairs','max_fallback_turns'):
        if type(o[k])!=int or not 0<=o[k]<=32:raise ValueError('TOPOLOGY_COUNT')
    if o['max_probe_turns']>1 or o['max_script_turns']<1:raise ValueError('STAGES')
    if o['mode']=='compiled' and o['max_repairs']>o['max_script_turns']-1:raise ValueError('REPAIRS')
    if o['mode']=='direct' and o['max_repairs']!=0:raise ValueError('DIRECT_REPAIRS')
    if type(o['enable_fallback'])!=bool or type(o['reset_workspace_on_fallback'])!=bool:raise ValueError('BOOLEAN')
    if not isinstance(o['fallback_on'],list) or any(x not in ('WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED') for x in o['fallback_on']):raise ValueError('EVENT')
    if o['enable_fallback']:
        if o['fallback_mode'] not in ('direct','compiled') or o['fallback_mode']==o['mode'] or o['max_fallback_turns']<1:raise ValueError('FALLBACK')
    elif (o['fallback_mode'],o['max_fallback_turns'],o['reset_workspace_on_fallback'],o['fallback_on'])!=(None,0,False,[]):raise ValueError('INACTIVE_FIELDS')
    if o['max_probe_turns']+o['max_script_turns']+o['max_fallback_turns']>32:raise ValueError('SHARED_BUDGET')
    return o

def effective_sha(config):return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

import ast,re
GUARD_IMPORTS={'openpyxl','json','math','statistics','collections','itertools','re','decimal','fractions'}
def validate_guard_source(source):
    if not isinstance(source,str) or len(source.encode())>65536:raise ValueError('GUARD_SOURCE_SIZE')
    tree=ast.parse(source)
    funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='check_artifact']
    if len(funcs)!=1 or len(funcs[0].args.args)!=3:raise ValueError('GUARD_INTERFACE')
    for n in ast.walk(tree):
        if isinstance(n,ast.Import) and any(x.name.split('.')[0] not in GUARD_IMPORTS for x in n.names):raise ValueError('GUARD_IMPORT')
        if isinstance(n,ast.ImportFrom) and (n.level or (n.module or '').split('.')[0] not in GUARD_IMPORTS):raise ValueError('GUARD_IMPORT')
        if isinstance(n,ast.Name) and (n.id.startswith('__') or n.id in {'open','exec','eval','compile','getattr','setattr','globals','locals','vars','input','breakpoint','help','__import__'}):raise ValueError('GUARD_CAPABILITY')
        if isinstance(n,ast.Attribute) and (n.attr.startswith('_') or n.attr in {'save','system','popen','spawn','load_module','import_module','write','write_bytes','write_text'}):raise ValueError('GUARD_ATTRIBUTE')
        if isinstance(n,ast.Constant) and isinstance(n.value,str) and any(x in n.value.lower() for x in ('task_id','source_group','official_outcome','future196','dev40','candidate_sha','input_sha')):raise ValueError('IDENTITY_BRANCH')
    return source

def validate_handoff(o,has_receiver):
    allowed={'type','events','feedback_max_bytes','include_script','script_max_bytes','include_guard_feedback','include_artifact_metadata','total_handoff_max_bytes'}
    if set(o)!=allowed or o['type']!='HandoffOperator' or not has_receiver:raise ValueError('HANDOFF_SCHEMA_OR_NO_RECEIVER')
    for k,cap in [('feedback_max_bytes',6144),('script_max_bytes',16384),('total_handoff_max_bytes',24576)]:
        if type(o[k])!=int or not 0<=o[k]<=cap:raise ValueError('HANDOFF_LIMIT')
    for k in ('include_script','include_guard_feedback','include_artifact_metadata'):
        if type(o[k])!=bool:raise ValueError('HANDOFF_BOOL')
    if not o['include_script'] and o['script_max_bytes']!=0:raise ValueError('INACTIVE_SCRIPT')
    if not isinstance(o['events'],list) or any(x not in ('WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED') for x in o['events']):raise ValueError('HANDOFF_EVENTS')
    return o

def validate_candidate(o,parent_sha,parent_config):
    required={'schema_version','parent_harness_sha','operators','mechanism_claim','evidence_refs','synthetic_tests','rank'}
    if not isinstance(o,dict) or set(o)!=required or o['schema_version']!='v1.2' or o['parent_harness_sha']!=parent_sha:raise ValueError('CANDIDATE_SCHEMA')
    if type(o['rank'])!=int or o['rank'] not in (1,2) or not isinstance(o['mechanism_claim'],str) or not isinstance(o['evidence_refs'],list) or any(not isinstance(x,str) for x in o['evidence_refs']):raise ValueError('CANDIDATE_METADATA')
    if not isinstance(o['synthetic_tests'],list) or len(o['synthetic_tests'])!=2:raise ValueError('TWO_SYNTHETIC_TESTS_REQUIRED')
    ops=o['operators']
    if not isinstance(ops,list) or not 1<=len(ops)<=2 or any(not isinstance(x,dict) for x in ops):raise ValueError('OPERATOR_COUNT')
    types=[x.get('type') for x in ops]
    if len(types)!=len(set(types)):raise ValueError('DUPLICATE_OPERATOR_TYPE')
    topo=next((x for x in ops if x['type']=='TopologyOperator'),parent_config)
    for x in ops:
        if x['type']=='TopologyOperator':validate_topology(x)
        elif x['type']=='HandoffOperator':validate_handoff(x,topo.get('enable_fallback',False))
        elif x['type']=='GuardOperator':
            if set(x)!={'type','operation','guard_id','source'} or x['operation'] not in ('add','replace') or not isinstance(x['guard_id'],str):raise ValueError('GUARD_SCHEMA')
            validate_guard_source(x['source'])
        else:raise ValueError('OPERATOR_TYPE')
    return o

def validate_active_guards(guards):
    if len(guards)>3:raise ValueError('ACTIVE_GUARD_LIMIT')
    if len({g['guard_id'] for g in guards})!=len(guards):raise ValueError('GUARD_ID_COLLISION')
    for g in guards:validate_guard_source(g['source'])

def execution_identity(config):
    keys={'topology','guards','handoff','interpreter_sha','prompt_sha','image','runtime','budget_protocol'}
    if set(config)-keys:raise ValueError('EXECUTION_IDENTITY_FIELDS')
    return effective_sha(config)

def project_handoff(config,reason,feedback,script='',guard_feedback=None,artifacts=None,reset=False):
    validate_handoff(config,True)
    if reason not in config['events']:return {'reason_code':reason,'public_feedback':'','truncated':False}
    def cut(s,n):return s.encode()[:n].decode('utf-8','ignore')
    result={'reason_code':reason,'public_feedback':cut(feedback,config['feedback_max_bytes']),'truncated':len(feedback.encode())>config['feedback_max_bytes']}
    if config['include_script']:result['public_script']=cut(script,config['script_max_bytes'])
    if config['include_guard_feedback'] and guard_feedback is not None:result['guard_feedback']=cut(guard_feedback,config['feedback_max_bytes'])
    if config['include_artifact_metadata'] and not reset:
        result['artifacts']=[{k:a[k] for k in ('role','filename','sha256') if k in a and isinstance(a[k],str)} for a in (artifacts or [])]
    if len(json.dumps(result,ensure_ascii=False).encode())>config['total_handoff_max_bytes']:raise ValueError('HANDOFF_TOTAL_LIMIT')
    return result

def default_handoff(reason,feedback):
    raw=feedback.encode('utf-8')
    return {'version':'handoff_0_v1','reason_code':reason,'public_feedback':raw[:2048].decode('utf-8','ignore'),'truncated':len(raw)>2048}
