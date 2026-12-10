"""Strict index schema probe. Unknown keys and their values never escape."""
from projection import decode,digest,canonical,ProjectionError
SAFE_INDEX=frozenset(('id','task_id','group_id','source_group_id','split','status','verdict','official_outcome','input_file','output_file','final_artifact','submitted_artifact','candidate_sha','output_sha256','tasks','results','records','membership','public_files','path','role','sha256','task','name','success','passed','score','episode','task_name','task_dir','files','output','input','learn96','learn_ids','ids','episodes','items'))
def index_projection(raw,probe=False):
    obj=decode(raw);matched=set();dropped=0;count=0
    def walk(x,depth=0):
        nonlocal dropped,count
        count+=1
        if depth>24 or count>100000:raise ProjectionError('COMPLEXITY')
        if isinstance(x,dict):
            for k,v in x.items():
                if k in SAFE_INDEX:matched.add(k)
                else:dropped+=1
                # Probe only: inspect key membership, never return values.
                if isinstance(v,(dict,list)):walk(v,depth+1)
        elif isinstance(x,list):
            for v in x:walk(v,depth+1)
    walk(obj)
    if not probe:raise ProjectionError('INDEX_BINDING_SCHEMA_NOT_FROZEN')
    public={'matched_safe_keys':sorted(matched),'dropped_non_allowlist_count':dropped}
    return {'projection':public,'raw_file_sha256':digest(raw),'projected_sha256':digest(canonical(public)),'dropped_non_allowlist_count':dropped}
