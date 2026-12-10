"""Public legality only. No task values, candidate source, or strategy preferences."""
RULES = {
'DIRECT_REPAIRS': (['mode','max_repairs'], 'When mode is direct, max_repairs must equal 0.'),
'REPAIRS': (['mode','max_script_turns','max_repairs'], 'When mode is compiled, max_repairs must be at most max_script_turns - 1.'),
'FALLBACK': (['enable_fallback','mode','fallback_mode','max_fallback_turns','fallback_on'], 'When enable_fallback is true, fallback_mode must be the other mode (direct or compiled), max_fallback_turns must be at least 1, and fallback_on must be nonempty.'),
'INACTIVE_FIELDS': (['enable_fallback','fallback_mode','max_fallback_turns','reset_workspace_on_fallback','fallback_on'], 'When enable_fallback is false, fallback_mode must be null, max_fallback_turns 0, reset_workspace_on_fallback false, and fallback_on an empty array.'),
'HANDOFF_SCHEMA_OR_NO_RECEIVER': (['handoff','enable_fallback'], 'Handoff requires the exact declared Handoff fields and an enabled fallback receiver in the applied harness, including inherited topology and inherited Handoff.'),
'OPERATOR_COUNT': (['operators'], 'A candidate must contain one or two operator operations.'),
'DUPLICATE_OPERATOR_TYPE': (['operators'], 'A candidate may contain at most one operation of each type, including at most one Guard add or replace.'),
'ACTIVE_GUARD_LIMIT': (['guards'], 'The applied harness may have at most three active Guards.'),
'GUARD_ID_COLLISION': (['guards'], 'Active Guard IDs must be unique.'),
'REPLACE_GUARD_MISSING': (['operation','guard_id'], 'A replace operation must identify exactly one existing active Guard.'),
'ADD_GUARD_DUPLICATE': (['operation','guard_id'], 'An add operation must use an ID not already active.'),
'INACTIVE_SCRIPT': (['include_script','script_max_bytes'], 'When include_script is false, script_max_bytes must equal 0.'),
'SHARED_BUDGET': (['max_probe_turns','max_script_turns','max_fallback_turns'], 'The sum of probe, script and fallback turns must not exceed 32.'),
'STAGES': (['max_probe_turns','max_script_turns'], 'max_probe_turns must be 0 or 1; max_script_turns must be at least 1.'),
'TOPOLOGY_SCHEMA': (['topology'], 'Topology must have exactly the declared fields, type TopologyOperator, and mode direct or compiled.'),
'TOPOLOGY_COUNT': (['max_probe_turns','max_script_turns','max_repairs','max_fallback_turns'], 'Turn counts must be integers from 0 to 32; booleans are not integers.'),
'BOOLEAN': (['enable_fallback','reset_workspace_on_fallback'], 'These fields must be JSON booleans.'),
'EVENT': (['fallback_on'], 'Events must be drawn from WORKLOAD_ERROR, NO_OUTPUT, GUARD_REJECT and STAGE_EXHAUSTED.'),
'HANDOFF_LIMIT': (['feedback_max_bytes','script_max_bytes','total_handoff_max_bytes'], 'Byte limits must be integers: feedback 0..6144, script 0..16384, total 0..24576.'),
'HANDOFF_BOOL': (['include_script','include_guard_feedback','include_artifact_metadata'], 'Handoff inclusion flags must be JSON booleans.'),
'HANDOFF_EVENTS': (['events'], 'Handoff events must be drawn from WORKLOAD_ERROR, NO_OUTPUT, GUARD_REJECT and STAGE_EXHAUSTED.'),
'CANDIDATE_SCHEMA': (['schema_version','parent_harness_sha','operators','mechanism_claim','evidence_refs','synthetic_tests','rank'], 'Use exactly the declared candidate fields, schema_version v1.2 and the supplied parent harness SHA.'),
'CANDIDATE_METADATA': (['rank','mechanism_claim','evidence_refs'], 'rank must be integer 1 or 2; mechanism_claim a string; evidence_refs an array of strings.'),
'TWO_SYNTHETIC_TESTS_REQUIRED': (['synthetic_tests'], 'Provide exactly two synthetic tests.'),
'EXECUTABLE_SYNTHETIC_TEST_REQUIRED': (['synthetic_tests'], 'Each synthetic test must be an object containing a python string executed only on synthetic fixtures.'),
'OPERATOR_TYPE': (['operators'], 'Allowed operator types are TopologyOperator, GuardOperator and HandoffOperator.'),
'GUARD_SCHEMA': (['operation','guard_id','source'], 'A Guard operation must have exactly type, operation, guard_id and source; operation is add or replace and guard_id is a string.'),
'GUARD_SOURCE_SIZE': (['source'], 'Guard source must be a string of at most 65536 UTF-8 bytes.'),
'GUARD_INTERFACE': (['source'], 'Guard source must define exactly one check_artifact function with three positional arguments.'),
'GUARD_IMPORT': (['source'], 'Guard imports are limited to openpyxl, json, math, statistics, collections, itertools, re, decimal and fractions; relative imports are forbidden.'),
'GUARD_CAPABILITY': (['source'], 'Guard source must not use forbidden dynamic, reflective, input or file capabilities.'),
'GUARD_ATTRIBUTE': (['source'], 'Guard source must not access private attributes or forbidden writing/process attributes.'),
'IDENTITY_BRANCH': (['source'], 'Guard source must not branch on task, source-group, scoring, dataset or artifact-identity metadata.'),
'GUARD_SOURCE_SYNTAX': (['source'], 'Guard source must parse as Python before execution.'),
'NO_EFFECTIVE_CHANGE': (['operators'], 'The applied harness must differ effectively from its parent.'),
'DUPLICATE_EFFECTIVE_CONFIG': (['operators'], 'This effective configuration has already been considered in this evolution run.'),
'SELFTEST_FAILED': (['synthetic_tests'], 'Each synthetic self-test passes on normal exit code 0 with no uncaught exception or failed assertion. Ordinary debug print to stdout or stderr is allowed; each log is independently truncated to 65536 bytes and never parsed as the machine receipt. Tests run only on synthetic fixtures, without network, under a read-only root, 384 MiB memory and a shared 30 second sandbox deadline including startup, inspection and cleanup; the default script execution window is at most 22 seconds because 8 seconds are reserved for trusted control and cleanup. The trusted host records a separate machine receipt. Assertion errors, syntax errors, timeout, OOM and nonzero exit fail the self-test. This does not change the formal business Guard requirement of exactly one JSON object on stdout.'),
'GUARD_GATE_FAILED': (['source'], 'Guard combinations may reject at most one known PASS; a changed Guard must independently reject at least three FAIL source groups. Execution errors do not count as rejections.'),
'CORPUS_SHA_DRIFT': ([], 'Registered public artifact identity must match its frozen SHA; identity failures cannot be treated as business rejection.'),
'GATE_EXECUTION_FAILURE': ([], 'The offline gate could not complete safely; no raw exception data is exposed.'),
'HANDOFF_TOTAL_LIMIT': (['total_handoff_max_bytes'], 'The encoded public Handoff payload must fit total_handoff_max_bytes.'),
}
NEUTRALITY = 'These rules describe legality only. They express no preference among direct, compiled, fallback enabled or disabled, or any operator type. Choose any legal configuration from the permitted operator space based only on the supplied public evidence.'
class ContractViolation(ValueError):
 def __init__(self,rule_id,fields=None,explanation=None):
  super().__init__(rule_id);self.diagnostic=diagnostic(rule_id,fields,explanation)
def diagnostic(rule_id,fields=None,explanation=None):
 rule_id=rule_id if rule_id in RULES else 'GATE_EXECUTION_FAILURE';f,text=RULES[rule_id]
 return {'rule_id':rule_id,'offending_fields':list(f if fields is None else fields),'expected_constraint_explanation':text if explanation is None else explanation}
def fail(rule_id,fields=None,explanation=None):raise ContractViolation(rule_id,fields,explanation)
def prefix_error(exc,prefix):
 if isinstance(exc,ContractViolation):
  d=exc.diagnostic;raise ContractViolation(d['rule_id'],[prefix+'.'+x for x in d['offending_fields']],d['expected_constraint_explanation']) from None
 raise exc

def system_constraints():
 return NEUTRALITY+'\nFrozen legality constraints:\n'+'\n'.join(k+': '+v[1] for k,v in sorted(RULES.items()))+'\nGuard Python AST, sandbox behavior and real public artifact gates remain separate executable checks. JSON Schema alone does not prove those execution properties.'

# Only these generated categories and synthetic line locations may enter Teacher feedback.
SELFTEST_ERROR_TYPES={'ASSERTION_ERROR','SYNTAX_ERROR','TIMEOUT','OOM','RUNTIME_ERROR','NONZERO_EXIT','SANDBOX_ERROR','PROTOCOL_ERROR','UNKNOWN_ERROR','ISOLATION_ERROR'}
SELFTEST_EXECUTION_STATUSES={'RETURNED','COMPLETED','ERROR','TIMEOUT','OOM','INVALID','NOT_STARTED'}
SELFTEST_ERROR_KEYS={'test_index','execution_status','error_type','exit_code','public_traceback'}
def project_selftest_error(value):
 import re
 value=value if isinstance(value,dict) else {}
 kind=value.get('error_type');kind=kind if isinstance(kind,str) and kind in SELFTEST_ERROR_TYPES else 'UNKNOWN_ERROR'
 state=value.get('execution_status');state=state if isinstance(state,str) and state in SELFTEST_EXECUTION_STATUSES else 'INVALID'
 index=value.get('test_index');index=index if type(index)==int and 0<=index<2 else 0
 code=value.get('exit_code');code=code if type(code)==int and -255<=code<=255 else None
 # Ignore arbitrary traceback text, filenames, function names, exception messages and
 # source lines. Reconstruct only canonical locations inside the synthetic test.
 raw=value.get('public_traceback');raw=raw if isinstance(raw,str) else ''
 frames=[]
 for line in raw[:8192].splitlines():
  match=re.fullmatch(r'\s*(?:File \"/script/selftest\.py\", line ([0-9]{1,7})(?:, in [A-Za-z_][A-Za-z0-9_]*)?|/script/selftest\.py:(?:line )?([0-9]{1,7}))\s*',line)
  if match:
   number=int(match.group(1) or match.group(2))
   if number>0 and number not in frames:frames.append(number)
  if len(frames)>=12:break
 trace='Synthetic traceback (source text and exception messages omitted):\n'+''.join('  /script/selftest.py:line '+str(n)+'\n' for n in frames)+kind
 return {'test_index':index,'execution_status':state,'error_type':kind,'exit_code':code,'public_traceback':trace.encode()[:2048].decode('utf-8','ignore')}
