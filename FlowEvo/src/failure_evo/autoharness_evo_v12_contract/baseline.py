"""Neutral H0 identity binds the interpreter, prompts, image and common protocol."""
import hashlib
from pathlib import Path
from .state import digest

def h0_config(image):
 root=Path(__file__).parent
 files=sorted(list(root.glob('*.py'))+list((root/'safety_runtime').glob('*.py')))
 closure={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
 return {'topology':{'type':'TopologyOperator','mode':'direct','max_probe_turns':0,'max_script_turns':32,'max_repairs':0,'enable_fallback':False,'fallback_mode':None,'max_fallback_turns':0,'reset_workspace_on_fallback':False,'fallback_on':[]},'guards':[],'handoff':None,'execution_binding':digest({'source_closure':closure,'image':image,'default_handoff':'handoff_0_v1'})}
