"""Opt-in new-run schema diagnostics. No repair, model call, or source rewrite.

Every static rejection has a JSON Pointer and rule. Independent failures are
collected; checks depending on unparseable/missing values are NOT_EVALUATED.
Historical v1-v3 parsers, fixtures and verdicts are intentionally unchanged.
"""
import ast
import hashlib
import json
from . import workflow_skill_package as legacy
from .workflow_delivery_v2 import DeliveryError, error_feedback
from .workflow_delivery_v3 import return_faults
from .spreadsheet_domain import canonical

VERSION = 'workflow-json-pointer-validation-v4'
FIELDS = legacy.FIELDS
OPERATIONS = legacy.OPERATIONS
RESOURCES = dict(L1_escaped_bytes=4096, actor_request_bytes_plus_256=96000,
                 memory_mib=384, network='none', python='frozen Worker installed version', seconds=120)
CONTRACT_REQUIRED = {'operations', 'network', 'input_semantics', 'resources'}
CONTRACT_OPTIONAL = {'limitations', 'refusal_cases'}
EXAMPLE_REQUIRED = {'task_id', 'request', 'public_basis', 'expected_scoped_observation'}
EXAMPLE_OPTIONAL = {'public_input_state'}
# The same import whitelist as the existing Worker package parser.
IMPORTS = {'openpyxl','pathlib','os','shutil','subprocess','tempfile','json','re','math',
 'decimal','fractions','datetime','time','collections','hashlib','copy','statistics',
 'itertools','typing','zipfile','xml','uuid','functools','sys','numpy','pandas',
 'contextlib','dataclasses','traceback','shlex','io','csv','string','operator','unicodedata'}

def ptr(path, key):
    return path + '/' + str(key).replace('~','~0').replace('/','~1')

def observed(value):
    # Large code/output is already archived. Feedback gives a bounded excerpt
    # and exact hash rather than duplicating it at every static rejection.
    text = canonical(value)
    if len(text.encode()) <= 2048:
        return value
    return {'excerpt': text[:1024], 'canonical_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'canonical_bytes': len(text.encode()), 'truncated_in_feedback': True}

def finding(code, path, rule, value=None, actual_path=None, **extra):
    return dict(error_code=code, expected_path=path, expected_rule=rule,
                actual_path_found=actual_path, actual_value=observed(value), **extra)

class Pairs(list):
    pass

def strict_object(text):
    try:
        if not isinstance(text,str): raise TypeError('formal content must be text')
        def constant(value): raise ValueError('non-JSON constant '+value)
        tree=json.loads(text,object_pairs_hook=Pairs,parse_constant=constant)
    except (json.JSONDecodeError,ValueError,TypeError) as e:
        at=getattr(e,'pos',None)
        error=finding('JSON_PARSE_ERROR','','one complete strict JSON object',
            text[max(0,at-60):at+60] if at is not None else str(e),'',
            parser_type=type(e).__name__,position=at,line=getattr(e,'lineno',None),column=getattr(e,'colno',None))
        raise DeliveryError('JSON_PARSE_ERROR',errors=[error],field_checks='NOT_EVALUATED') from e
    errors=[]
    def walk(node,path):
        if isinstance(node,Pairs):
            result={}
            for key,value in node:
                if key in result: errors.append(finding('DUPLICATE_JSON_KEY',ptr(path,key),'key occurs exactly once',value,ptr(path,key)))
                result[key]=walk(value,ptr(path,key))
            return result
        if isinstance(node,list): return [walk(v,ptr(path,i)) for i,v in enumerate(node)]
        return node
    value=walk(tree,'')
    if errors: raise DeliveryError('DUPLICATE_JSON_KEY',errors=errors,field_checks='NOT_EVALUATED')
    if not isinstance(value,dict):
        raise DeliveryError('TOP_LEVEL_NOT_OBJECT',errors=[finding('TOP_LEVEL_NOT_OBJECT','','JSON object',value,'')],field_checks='NOT_EVALUATED')
    return value

def audit_delivery(content, expected_skill):
    value=strict_object(content); errors=[]; skipped=[]
    def paths_for(key,node=value,path=''):
        found=[]
        if isinstance(node,dict):
            for k,v in node.items():
                p=ptr(path,k)
                if k==key: found.append((p,v))
                found.extend(paths_for(key,v,p))
        elif isinstance(node,list):
            for i,v in enumerate(node): found.extend(paths_for(key,v,ptr(path,i)))
        return found
    def err(code,path,rule,got=None,present=True,**extra):
        locations=paths_for(path.rsplit('/',1)[-1]) if not present else []
        errors.append(finding(code,path,rule,got if present else (locations[0][1] if len(locations)==1 else None),
            path if present else (locations[0][0] if len(locations)==1 else None),
            **({'alternative_locations':[p for p,_ in locations]} if locations else {}),**extra))
    def keys(obj,path,required,optional=()):
        for key in sorted(set(required)-set(obj)):
            rule='required at this exact path'
            if key=='network':rule="must equal 'none' at this exact path"
            elif path=='/contract/resources':rule='must equal '+canonical(RESOURCES[key])+' at this exact path'
            elif path=='/contract' and key=='operations':rule='must equal '+canonical(OPERATIONS.get(expected_skill,[]))+' at this exact path'
            err('FIELD_MISSING_OR_MISPLACED',ptr(path,key),rule,present=False)
        for key in sorted(set(obj)-set(required)-set(optional)):
            err('UNEXPECTED_FIELD',ptr(path,key),'no extra field at this object level',obj[key])
    def text(obj,key,path):
        if key not in obj: return False
        if not isinstance(obj[key],str) or not obj[key].strip():
            err('TEXT_FIELD',ptr(path,key),'nonempty string',obj[key]);return False
        return True
    keys(value,'',FIELDS)
    if value.get('skill_id')!=expected_skill or expected_skill not in OPERATIONS:
        err('SKILL_IDENTITY','/skill_id','must equal registered expected skill '+repr(expected_skill),value.get('skill_id'),'skill_id' in value)
    validtext={key:text(value,key,'') for key in ['version','l1_index','code','entry_point','diagnostic_guard']}
    l2=value.get('l2_workflow')
    if not isinstance(l2,list) or not l2:
        if 'l2_workflow' in value: err('L2_REQUIRED','/l2_workflow','nonempty array of nonempty workflow step strings',l2)
        skipped.append({'path':'/l2_workflow/*','status':'NOT_EVALUATED'})
    else:
        for i,item in enumerate(l2):
            if not isinstance(item,str) or not item.strip(): err('L2_STEP',ptr('/l2_workflow',i),'nonempty step string; no literal phrase matching',item)
    contract=value.get('contract')
    if not isinstance(contract,dict):
        if 'contract' in value: err('CONTRACT_TYPE','/contract','object',contract)
        skipped.append({'path':'/contract/*','status':'NOT_EVALUATED'})
    else:
        keys(contract,'/contract',CONTRACT_REQUIRED,CONTRACT_OPTIONAL)
        text(contract,'input_semantics','/contract')
        if 'limitations' in contract: text(contract,'limitations','/contract')
        if 'refusal_cases' in contract:
            if not isinstance(contract['refusal_cases'],list): err('REFUSAL_CASES','/contract/refusal_cases','array of nonempty strings',contract['refusal_cases'])
            else:
                for i,item in enumerate(contract['refusal_cases']):
                    if not isinstance(item,str) or not item.strip():err('REFUSAL_CASE',ptr('/contract/refusal_cases',i),'nonempty string',item)
        if 'network' in contract and contract['network']!='none':err('NETWORK_CONTRACT','/contract/network',"must equal 'none'",contract['network'])
        ops=contract.get('operations');required=OPERATIONS.get(expected_skill,[])
        if ops!=required:
            valid=isinstance(ops,list) and all(isinstance(x,str) for x in ops)
            err('DECLARED_OPERATIONS','/contract/operations','must equal '+canonical(required),ops,'operations' in contract,
                required_operations=required,missing_operations=sorted(set(required)-set(ops)) if valid else required,
                unexpected_operations=sorted(set(ops)-set(required)) if valid else [],
                duplicate_operations=sorted({x for x in ops if ops.count(x)>1}) if valid else [])
        resources=contract.get('resources')
        if not isinstance(resources,dict):
            if 'resources' in contract:err('RESOURCES_TYPE','/contract/resources','object',resources)
            skipped.append({'path':'/contract/resources/*','status':'NOT_EVALUATED'})
        else:
            keys(resources,'/contract/resources',RESOURCES)
            for key,expected in RESOURCES.items():
                if key in resources and (type(resources[key]) is not type(expected) or resources[key]!=expected):
                    err('RESOURCE_CONTRACT',ptr('/contract/resources',key),'must equal '+canonical(expected),resources[key])
    examples=value.get('source_examples')
    if not isinstance(examples,list):
        if 'source_examples' in value:err('EXAMPLES_TYPE','/source_examples','array of public example objects',examples)
        skipped.append({'path':'/source_examples/*','status':'NOT_EVALUATED'})
    else:
        for i,example in enumerate(examples):
            path=ptr('/source_examples',i)
            if not isinstance(example,dict):err('EXAMPLE_TYPE',path,'object',example);continue
            keys(example,path,EXAMPLE_REQUIRED,EXAMPLE_OPTIONAL)
            for k in EXAMPLE_REQUIRED-{'request'}:text(example,k,path)
            if 'public_input_state' in example:text(example,'public_input_state',path)
            request=example.get('request')
            if not isinstance(request,dict):
                if 'request' in example:err('EXAMPLE_REQUEST',ptr(path,'request'),'object; public binding executed later',request)
            elif request.get('operation') not in OPERATIONS.get(expected_skill,[]):
                err('EXAMPLE_OPERATION',path+'/request/operation','one of '+canonical(OPERATIONS.get(expected_skill,[])),request.get('operation'),'operation' in request)
    tree=None
    if validtext['code']:
        try:tree=ast.parse(value['code'])
        except SyntaxError as e:err('SOURCE_SYNTAX','/code','valid Python module',str(e),line=e.lineno,column=e.offset)
    if tree is None:skipped.append({'path':'/code','checks':['entry','imports','dynamic_code'],'status':'NOT_EVALUATED'})
    else:
        funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==value.get('entry_point')]
        if validtext['entry_point'] and len(funcs)!=1:err('UNIQUE_ENTRY_REQUIRED','/entry_point','exactly one matching top-level callable; helpers allowed',value['entry_point'],matching_functions=len(funcs))
        if len(funcs)==1:
            fn=funcs[0];args=fn.args
            if ([a.arg for a in args.args]!=['request','semantic_guard'] or args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs or len(args.defaults)!=1 or not isinstance(args.defaults[0],ast.Constant) or args.defaults[0].value is not True):
                err('ENTRY_SIGNATURE','/code','entry(request, semantic_guard=True)',ast.get_source_segment(value['code'],fn).splitlines()[0],line=fn.lineno)
            body=fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
            if not body or all(isinstance(n,ast.Pass) for n in body):err('EXECUTABLE_L3_REQUIRED','/code','entry has executable body beyond docstring/pass',value['entry_point'],line=fn.lineno)
        for node in ast.walk(tree):
            names=[a.name.split('.')[0] for a in node.names] if isinstance(node,ast.Import) else [(node.module or '').split('.')[0]] if isinstance(node,ast.ImportFrom) else []
            if set(names)-IMPORTS:err('UNDECLARED_DEPENDENCY','/code','imports limited to frozen Worker whitelist',names,line=node.lineno,allowed_imports=sorted(IMPORTS))
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in {'eval','exec','__import__'}:
                err('DYNAMIC_CODE_LOADING','/code','no eval/exec/__import__ calls',node.func.id,line=node.lineno)
    if validtext['l1_index']:
        size=len(canonical({'skill_id':expected_skill,'l1':value['l1_index']}).encode())
        if size>4096:err('L1_CAPACITY','/l1_index','canonical escaped wire bytes including skill_id <=4096',size)
    return value,dict(version=VERSION,execution='NOT_EXECUTED',errors=errors,not_evaluated=skipped,
        required_keys=sorted(FIELDS),missing_keys=sorted(FIELDS-set(value)),unexpected_extra_keys=sorted(set(value)-FIELDS))

def parse_delivery(content,expected_skill):
    value,audit=audit_delivery(content,expected_skill)
    if audit['errors']:raise DeliveryError('STATIC_VALIDATION_FAILED',**audit)
    # Regression backstop: these old checks must remain a subset, never bypassed.
    try:legacy.parse_delivery(content,expected_skill)
    except (ValueError,TypeError,SyntaxError,KeyError) as e:
        raise DeliveryError('VALIDATOR_INCONSISTENCY',errors=[finding('VALIDATOR_INCONSISTENCY','',
            'v4 pass must also pass frozen v1',str(e),'')],downstream='NOT_EVALUATED') from e
    return value

def skeleton(skill):
    return dict(skill_id=skill,version='1.0',l1_index='Describe exact supported work and refusal conditions.',
        l2_workflow=['Inspect explicit public conditions.','Invoke and inspect actual result; hand back unfinished work.'],
        code='def run(request, semantic_guard=True):\n    return {"status": "NEEDS_INFO", "task_complete_claim": False}\n',
        entry_point='run',contract=dict(network='none',operations=OPERATIONS[skill],resources=dict(RESOURCES),
        input_semantics='Replace this description with the implemented public input contract.',refusal_cases=[],limitations='Describe actual limits.'),
        diagnostic_guard='Explain real guard-on/off behavior; security and original-file protection always on.',
        source_examples=[dict(task_id='public_fixture_id',public_input_state='input',request={'operation':OPERATIONS[skill][0],
            'workbook_path':'/workspace/input.xlsx','output_path':'/workspace/checked.xlsx'},
            public_basis='Cite public inputs or independently checked fixture.',expected_scoped_observation='Describe recorded scoped result, not whole-task success.')])

def closed_schema_instruction(skill):
    return ('FINAL OUTPUT: exactly one complete JSON object. These candidate fields go at the top level; '
        'delivery_schema is an INPUT description, NOT an output wrapper. No l3_module, root limitations, '
        'or aliases. l2_workflow is REQUIRED. Only the contract operations below are registered. '
        'Python helpers are allowed. Deliver a working L3 implementation, not this placeholder body. '
        'No literal prose matching; correctness is checked by execution. contract.network and '
        'contract.resources.network are BOTH required at their shown paths. Independent errors include '
        'JSON Pointers. The template specifies structure only, not an algorithm or a valid solution.\n'
        +json.dumps(skeleton(skill),ensure_ascii=False,indent=2))
