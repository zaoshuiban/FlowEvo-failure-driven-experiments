def guard_gate(pass_records,new_fail_records,expected_pass_count):
    if expected_pass_count==0:return {'status':'INSUFFICIENT_PASS_CORPUS'}
    if len(pass_records)!=expected_pass_count:return {'status':'INCOMPLETE'}
    all_records=pass_records+new_fail_records
    if any(r['status'] not in ('PASS','REJECT') for r in all_records):return {'status':'EXECUTION_FAILURE'}
    rejected=[r for r in pass_records if r['status']=='REJECT']
    caught={r['source_group_id'] for r in new_fail_records if r['status']=='REJECT'}
    return {'status':'PASS' if len(rejected)<=1 and len(caught)>=3 else 'FAIL','false_reject_count':len(rejected),'known_fail_reject_source_groups':len(caught)}
