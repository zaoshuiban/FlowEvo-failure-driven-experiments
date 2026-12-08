"""Versioned L1/L2/L3 packaging; no model, dataset or scoring access.

The invocation helper executes inside the existing offline Docker boundary.
It is not an in-process sandbox. Semantic guard-off exists only in the local
counterfactual harness, never in a deployed package's invocation interface.
"""
import ast
import copy
import hashlib
import json
import re
import types
from pathlib import Path

from . import spreadsheet_domain_v22 as common
from .spreadsheet_domain import canonical, digest, EpisodeLimit

VERSION = 'workflow-skill-package-v1'
FIELDS = {'skill_id', 'version', 'l1_index', 'l2_workflow', 'code', 'entry_point',
          'contract', 'source_examples', 'diagnostic_guard'}
OPERATIONS = {
    'formula_recalc_public_checks': ['verify_formulas'],
    'explicit_binding_layout_guard': ['profile_workbook', 'guarded_write'],
}


def parse_delivery(content, expected_skill):
    def reject_constant(value):
        raise ValueError('NON_JSON_CONSTANT:'+value)
    json.loads(content,parse_constant=reject_constant)
    value = common.strict_json(content)
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise ValueError('TOP_LEVEL_DELIVERY_FIELDS')
    if value['skill_id'] != expected_skill or expected_skill not in OPERATIONS:
        raise ValueError('SKILL_IDENTITY')
    if not all(isinstance(value[k], str) and value[k].strip()
               for k in ('version', 'l1_index', 'code', 'entry_point', 'diagnostic_guard')):
        raise ValueError('TEXT_FIELDS')
    if not isinstance(value['l2_workflow'], list) or not value['l2_workflow']:
        raise ValueError('L2_REQUIRED')
    if not isinstance(value['contract'], dict) or not isinstance(value['source_examples'], list):
        raise ValueError('CONTRACT_OR_EXAMPLES')
    tree = ast.parse(value['code'])
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == value['entry_point']]
    if len(functions) != 1:
        raise ValueError('UNIQUE_ENTRY_REQUIRED')
    fn = functions[0]
    if ([a.arg for a in fn.args.args] != ['request', 'semantic_guard'] or
            fn.args.vararg or fn.args.kwarg or fn.args.kwonlyargs or fn.args.posonlyargs or
            len(fn.args.defaults) != 1 or not isinstance(fn.args.defaults[0], ast.Constant) or
            fn.args.defaults[0].value is not True):
        raise ValueError('ENTRY_MUST_ACCEPT_REQUEST_AND_DEFAULT_TRUE_SEMANTIC_GUARD')
    # Concrete executable-body check, not a prose match or correctness claim.
    body = fn.body[1:] if (fn.body and isinstance(fn.body[0], ast.Expr) and
                          isinstance(fn.body[0].value, ast.Constant) and
                          isinstance(fn.body[0].value.value, str)) else fn.body
    if not body or all(isinstance(n, ast.Pass) for n in body):
        raise ValueError('EXECUTABLE_L3_REQUIRED')
    allowed_imports = {'openpyxl', 'pathlib', 'os', 'shutil', 'subprocess', 'tempfile',
                       'json', 're', 'math', 'decimal', 'fractions', 'datetime', 'time',
                       'collections', 'hashlib', 'copy', 'statistics', 'itertools',
                       'typing', 'zipfile', 'xml', 'uuid', 'functools', 'sys',
                       'numpy', 'pandas', 'contextlib', 'dataclasses', 'traceback',
                       'shlex', 'io', 'csv', 'string', 'operator', 'unicodedata'}
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name.split('.')[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or '').split('.')[0]]
        if set(names) - allowed_imports:
            raise ValueError('UNDECLARED_DEPENDENCY:' + ','.join(names))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {'eval', 'exec', '__import__'}:
            raise ValueError('DYNAMIC_CODE_LOADING')
    if value['contract'].get('operations') != OPERATIONS[expected_skill]:
        raise ValueError('DECLARED_OPERATIONS')
    if value['contract'].get('network') != 'none':
        raise ValueError('NETWORK_CONTRACT')
    if len(canonical({'skill_id': expected_skill, 'l1': value['l1_index']}).encode()) > 4096:
        raise ValueError('L1_CAPACITY')
    return value


INVOKER = r'''import hashlib,importlib.util,json,pathlib,sys,time,uuid
def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
sid,request_file=sys.argv[1:]
root=pathlib.Path('/skills');index=json.load(open(root/'Index.json'))
assert sid in index['skills'],'SKILL_NOT_REGISTERED'
manifest=json.load(open(root/sid/'Manifest.json'))
assert manifest['run_id']==index['run_id'],'PERMISSION_SCOPE'
assert manifest['package_sha256']==index['skills'][sid],'PACKAGE_IDENTITY'
code=root/sid/'skill.py'
assert hashlib.sha256(code.read_bytes()).hexdigest()==manifest['source_sha256'],'SOURCE_IDENTITY'
rp=pathlib.Path(request_file).resolve();assert rp.is_relative_to('/workspace'),'REQUEST_PATH'
request=json.load(open(rp));assert isinstance(request,dict),'REQUEST_OBJECT'
assert 'semantic_guard' not in request and 'guard_off' not in request,'PRODUCTION_GUARD_ALWAYS_ON'
assert request.get('operation') in manifest['contract']['operations'],'OPERATION_NOT_REGISTERED'
for key in ('workbook_path','output_path','baseline_path'):
 if request.get(key):
  p=pathlib.Path(request[key]);assert p.is_absolute() and p.resolve().is_relative_to('/workspace'),'WORKSPACE_PATH_ONLY'
  assert p.suffix=='.xlsx','XLSX_REQUIRED'
if request.get('output_path'):
 assert pathlib.Path(request['output_path']).resolve()!=pathlib.Path(request['workbook_path']).resolve(),'COPY_REQUIRED'
spec=importlib.util.spec_from_file_location('frozen_skill',code);module=importlib.util.module_from_spec(spec)
started=time.monotonic();record={'skill_id':sid,'source_sha256':manifest['source_sha256'],'package_sha256':manifest['package_sha256'],'run_id':index['run_id'],'arguments':request,'semantic_guard':True}
try:
 spec.loader.exec_module(module);result=getattr(module,manifest['entry_point'])(request,semantic_guard=True)
 assert isinstance(result,dict) and result.get('status') in ('OK','DECLINE','NEEDS_INFO','ERROR'),'RETURN_CONTRACT'
 assert result.get('task_complete_claim') is False,'NO_TASK_SUCCESS_CLAIM'
 record.update(executed=True,result=result)
except Exception as e:
 result={'status':'ERROR','error_type':type(e).__name__,'message':str(e)[:2000],'task_complete_claim':False}
 record.update(executed=True,result=result)
record['elapsed_seconds']=time.monotonic()-started
folder=pathlib.Path('/workspace/.workflow_skill_calls');folder.mkdir(exist_ok=True)
(folder/(uuid.uuid4().hex+'.json')).write_text(enc(record))
print(enc(result))
'''


class WorkflowSkillPackage:
    def __init__(self, candidate, run_id):
        self.candidate = parse_delivery(canonical(candidate), candidate['skill_id'])
        self.run_id = run_id
        self.source_sha256 = hashlib.sha256(candidate['code'].encode('utf-8')).hexdigest()
        deployed = {k: candidate[k] for k in ('skill_id', 'version', 'l1_index',
                                             'l2_workflow', 'entry_point', 'contract')}
        self.identity = {**deployed, 'source_sha256': self.source_sha256,
                         'runtime_version': VERSION, 'run_id': run_id}
        self.sha256 = hashlib.sha256(canonical(self.identity).encode()).hexdigest()

    def export(self, root):
        root = Path(root)
        folder = root / self.candidate['skill_id']
        folder.mkdir(parents=True, exist_ok=False)
        (folder / 'skill.py').write_bytes(self.candidate['code'].encode('utf-8'))
        (folder / 'Manifest.json').write_text(canonical({**self.identity, 'package_sha256': self.sha256}))
        (folder / 'L2.json').write_text(canonical(self.candidate['l2_workflow']))
        assert digest(folder / 'skill.py') == self.source_sha256
        return self.identity


def export_packages(packages, root):
    root = Path(root)
    if root.exists():
        raise FileExistsError(root)
    root.mkdir(parents=True)
    scopes = {p.run_id for p in packages}
    if len(scopes) != 1:
        raise ValueError('ONE_RUN_SCOPE_REQUIRED')
    for p in packages:
        p.export(root)
    (root / 'Index.json').write_text(canonical({'run_id': next(iter(scopes)),
        'skills': {p.candidate['skill_id']: p.sha256 for p in packages}}))
    (root / 'invoke.py').write_text(INVOKER)


class WorkflowActor:
    """Scoped catalog injection into the exact unchanged v2.2 control loop.

    No global monkeypatch, extra requests, automatic selection or free tool call.
    A local function globals copy supplies this builder; all other v2.2 bytecode
    is unchanged. Requests archived by the loop are the actual extended requests.
    """
    def __init__(self, packages=()):
        self.packages = tuple(packages)
        self.catalog = [{'skill_id': p.candidate['skill_id'], 'source_sha256': p.source_sha256,
                         'package_sha256': p.sha256, 'l1_index': p.candidate['l1_index'],
                         'l2_path': '/skills/' + p.candidate['skill_id'] + '/L2.json',
                         'contract': p.candidate['contract']} for p in packages]

    def build_request(self, public, blocks, state, **kwargs):
        if not self.packages:
            return common.build_request(public, blocks, state, **kwargs)
        suffix = ('\nThe following frozen workflow skills are available through the SAME bash tool. '
                  'They are optional; general tools remain available. Read the indicated L2 file '
                  'when needed (ordinary metered bash), write public arguments to /workspace/call.json, '
                  'then run python /skills/invoke.py <skill_id> /workspace/call.json. '
                  'DECLINE/NEEDS_INFO returns control to you with the SAME remaining budget and state. '
                  'Do not treat OK as completion of untested task requirements.\n' + canonical(self.catalog))
        retained = list(blocks)
        while True:
            wire, bound = common.build_request(public, retained, state, **kwargs)
            wire['messages'][0]['content'] += suffix
            size = len(canonical(wire).encode()) + 256
            if size <= min(kwargs.get('remaining_input', 200000), 96000):
                bound.update(input_token_upper=size, skill_catalog_sha256=hashlib.sha256(
                    canonical(self.catalog).encode()).hexdigest(), workflow_runtime=VERSION)
                return wire, bound
            if not retained:
                raise EpisodeLimit('INPUT_BUDGET')
            retained.pop(0)

    def run(self, public, session, request, archive):
        env = dict(common.run_episode.__globals__)
        env['build_request'] = self.build_request
        runner = types.FunctionType(common.run_episode.__code__, env,
                                    'scoped_workflow_episode', common.run_episode.__defaults__)
        return runner(public, session, request, archive)
