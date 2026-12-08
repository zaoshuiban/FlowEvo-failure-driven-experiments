"""New-run static gate plus unchanged v3 executable matrix; no old file edits."""
from pathlib import Path
from failure_evo.workflow_delivery_v4 import parse_delivery
from spreadsheet_w2_validation_v3 import validate_candidate as executable_validation

def validate_candidate(candidate_file, fixture_root, out, pool, dispatch):
    import json
    text=Path(candidate_file).read_text()
    value=json.loads(text)
    parse_delivery(text,value.get('skill_id'))
    return executable_validation(candidate_file,fixture_root,out,pool,dispatch)
