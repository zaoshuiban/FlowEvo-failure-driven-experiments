"""Actor-only Phase 2. Teacher/evolution imports are forbidden process-wide."""
import sys
class _DenyResearchUpdates:
    def find_spec(self, fullname, path=None, target=None):
        if any(x in fullname.split('.') for x in ('evolution','teacher_sse_transport','teacher_sse_transport_v2','teacher_contract','teacher_decode')):
            raise PermissionError('PHASE2_TEACHER_EVOLUTION_DISABLED')
        return None
if not any(type(x).__name__=='_DenyResearchUpdates' for x in sys.meta_path):
    sys.meta_path.insert(0,_DenyResearchUpdates())
