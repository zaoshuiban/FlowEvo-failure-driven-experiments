import hashlib,json
from .contract_rules import fail,ContractViolation,prefix_error,RULES
TOPOLOGY_KEYS={'type','mode','max_probe_turns','max_script_turns','max_repairs','enable_fallback','fallback_mode','max_fallback_turns','reset_workspace_on_fallback','fallback_on'}
def validate_topology(o):
    if set(o)!=TOPOLOGY_KEYS or o['type']!='TopologyOperator' or o['mode'] not in ('direct','compiled'):fail('TOPOLOGY_SCHEMA')
    for k in ('max_probe_turns','max_script_turns','max_repairs','max_fallback_turns'):
        if type(o[k])!=int or not 0<=o[k]<=32:fail('TOPOLOGY_COUNT')
    if o['max_probe_turns']>1 or o['max_script_turns']<1:fail('STAGES')
    if o['mode']=='compiled' and o['max_repairs']>o['max_script_turns']-1:fail('REPAIRS')
    if o['mode']=='direct' and o['max_repairs']!=0:fail('DIRECT_REPAIRS')
    if type(o['enable_fallback'])!=bool or type(o['reset_workspace_on_fallback'])!=bool:fail('BOOLEAN')
    if not isinstance(o['fallback_on'],list) or any(x not in ('WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED') for x in o['fallback_on']):fail('EVENT')
    if o['enable_fallback']:
        if o['fallback_mode']==o['mode']:fail('FALLBACK',['mode','fallback_mode'], 'The declared fallback_mode equals the primary mode. When enable_fallback is true, fallback_mode must be the other mode (direct or compiled).')
        if o['fallback_mode'] not in ('direct','compiled') or o['fallback_mode']==o['mode'] or o['max_fallback_turns']<1 or not o['fallback_on']:fail('FALLBACK')
    elif (o['fallback_mode'],o['max_fallback_turns'],o['reset_workspace_on_fallback'],o['fallback_on'])!=(None,0,False,[]):fail('INACTIVE_FIELDS')
    if o['max_probe_turns']+o['max_script_turns']+o['max_fallback_turns']>32:fail('SHARED_BUDGET')
    return o

def effective_sha(config):return hashlib.sha256(json.dumps(config,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

import ast,re
GUARD_IMPORTS={'openpyxl','json','math','statistics','collections','itertools','re','decimal','fractions'}
def validate_guard_source(source):
    if not isinstance(source,str) or len(source.encode())>65536:fail('GUARD_SOURCE_SIZE')
    try:tree=ast.parse(source)
    except SyntaxError:fail('GUARD_SOURCE_SYNTAX')
    funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='check_artifact']
    if len(funcs)!=1 or len(funcs[0].args.args)!=3:fail('GUARD_INTERFACE')
    for n in ast.walk(tree):
        if isinstance(n,ast.Import) and any(x.name.split('.')[0] not in GUARD_IMPORTS for x in n.names):fail('GUARD_IMPORT')
        if isinstance(n,ast.ImportFrom) and (n.level or (n.module or '').split('.')[0] not in GUARD_IMPORTS):fail('GUARD_IMPORT')
        if isinstance(n,ast.Name) and (n.id.startswith('__') or n.id in {'open','exec','eval','compile','getattr','setattr','globals','locals','vars','input','breakpoint','help','__import__'}):fail('GUARD_CAPABILITY')
        if isinstance(n,ast.Attribute) and (n.attr.startswith('_') or n.attr in {'save','system','popen','spawn','load_module','import_module','write','write_bytes','write_text'}):fail('GUARD_ATTRIBUTE')
        if isinstance(n,ast.Constant) and isinstance(n.value,str) and any(x in n.value.lower() for x in ('task_id','source_group','official_outcome','future196','dev40','candidate_sha','input_sha')):fail('IDENTITY_BRANCH')
    return source

def validate_handoff(o,has_receiver):
    allowed={'type','events','feedback_max_bytes','include_script','script_max_bytes','include_guard_feedback','include_artifact_metadata','total_handoff_max_bytes'}
    if set(o)!=allowed or o['type']!='HandoffOperator':fail('HANDOFF_SCHEMA_OR_NO_RECEIVER')
    if not has_receiver:fail('HANDOFF_SCHEMA_OR_NO_RECEIVER',['type','applied_topology.enable_fallback'],'The applied harness has no enabled fallback receiver. A HandoffOperator requires enable_fallback=true after applying candidate operations and inheritance.')
    for k,cap in [('feedback_max_bytes',6144),('script_max_bytes',16384),('total_handoff_max_bytes',24576)]:
        if type(o[k])!=int or not 0<=o[k]<=cap:fail('HANDOFF_LIMIT')
    for k in ('include_script','include_guard_feedback','include_artifact_metadata'):
        if type(o[k])!=bool:fail('HANDOFF_BOOL')
    if not o['include_script'] and o['script_max_bytes']!=0:fail('INACTIVE_SCRIPT')
    if not isinstance(o['events'],list) or any(x not in ('WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED') for x in o['events']):fail('HANDOFF_EVENTS')
    return o

def validate_candidate(o,parent_sha,parent_config):
    required={'schema_version','parent_harness_sha','operators','mechanism_claim','evidence_refs','synthetic_tests','rank'}
    if not isinstance(o,dict) or set(o)!=required or o['schema_version']!='v1.2' or o['parent_harness_sha']!=parent_sha:fail('CANDIDATE_SCHEMA')
    if type(o['rank'])!=int or o['rank'] not in (1,2) or not isinstance(o['mechanism_claim'],str) or not isinstance(o['evidence_refs'],list) or any(not isinstance(x,str) for x in o['evidence_refs']):fail('CANDIDATE_METADATA')
    if not isinstance(o['synthetic_tests'],list) or len(o['synthetic_tests'])!=2:fail('TWO_SYNTHETIC_TESTS_REQUIRED')
    ops=o['operators']
    if not isinstance(ops,list) or not 1<=len(ops)<=2 or any(not isinstance(x,dict) for x in ops):fail('OPERATOR_COUNT')
    types=[x.get('type') for x in ops]
    if len(types)!=len(set(types)):fail('DUPLICATE_OPERATOR_TYPE')
    if any(x.get('type') not in ('TopologyOperator','HandoffOperator','GuardOperator') for x in ops):fail('OPERATOR_TYPE')
    topo=next((x for x in ops if x['type']=='TopologyOperator'),parent_config)
    for i,x in enumerate(ops):
        try:
            if x['type']=='TopologyOperator':validate_topology(x)
            elif x['type']=='HandoffOperator':validate_handoff(x,topo.get('enable_fallback',False))
            elif x['type']=='GuardOperator':
                if set(x)!={'type','operation','guard_id','source'} or x['operation'] not in ('add','replace') or not isinstance(x['guard_id'],str):fail('GUARD_SCHEMA')
                validate_guard_source(x['source'])
            else:fail('OPERATOR_TYPE')
        except ContractViolation as exc:prefix_error(exc,'operators['+str(i)+']')
    return o

def validate_active_guards(guards):
    if len(guards)>3:fail('ACTIVE_GUARD_LIMIT')
    if len({g['guard_id'] for g in guards})!=len(guards):fail('GUARD_ID_COLLISION')
    for g in guards:validate_guard_source(g['source'])

def execution_identity(config):
    keys={'topology','guards','handoff','interpreter_sha','prompt_sha','image','runtime','budget_protocol'}
    if set(config)-keys:fail('EXECUTION_IDENTITY_FIELDS')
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
    if len(json.dumps(result,ensure_ascii=False).encode())>config['total_handoff_max_bytes']:fail('HANDOFF_TOTAL_LIMIT')
    return result

def default_handoff(reason,feedback):
    raw=feedback.encode('utf-8')
    return {'version':'handoff_0_v1','reason_code':reason,'public_feedback':raw[:2048].decode('utf-8','ignore'),'truncated':len(raw)>2048}
