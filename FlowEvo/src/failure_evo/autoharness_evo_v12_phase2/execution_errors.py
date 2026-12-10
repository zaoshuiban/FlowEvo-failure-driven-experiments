"""Typed post-settlement delivery errors; no transport or isolation downgrades."""
import subprocess

class DeliveryFormatError(ValueError):
 def __init__(self,code='CALL_SHAPE'):
  self.code=code if code in ('INVALID_JSON','CALL_SHAPE') else 'CALL_SHAPE'
  super().__init__(self.code)
 def feedback(self):
  return {'event':'DELIVERY_FORMAT_ERROR','code':self.code,'expected':'Use only the provided tool_calls and exact tool argument fields. No prose-to-code conversion is performed. Retry within the unchanged stage and episode budgets.'}
ISOLATION_CODES=frozenset(('CONTAINER_START','WORKSPACE_RESET','OUTPUT_CLEANUP','WORKLOAD_NOT_QUIESCENT','SNAPSHOT_RACE','SNAPSHOT_CHANGED','RECOVERY_LIMIT','ISOLATION_UNCONFIRMED','ISOLATION_CLEANUP_FAILURE','GUARD_ISOLATION_UNCONFIRMED','ORIGINAL_MUTATION_STOP','PUBLIC_INPUT_DRIFT','SCORER_ISOLATION_UNCONFIRMED','SCORER_MUTATED_ORIGINAL','SCORER_RECEIPT_BINDING','GUARD_SNAPSHOT_BINDING_REQUIRED'))
def isolation_failure(exc):return isinstance(exc,(OSError,subprocess.TimeoutExpired)) or (isinstance(exc,(RuntimeError,PermissionError)) and str(exc) in ISOLATION_CODES)
