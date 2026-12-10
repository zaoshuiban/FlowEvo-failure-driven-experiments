"""Identity projection only. No content or scoring metadata leaves this broker."""
import json
from .public_read_guard import save
SPLIT='runs/spreadsheet_workflow_w0_20261201/splits.json'

def identities(reader, learn_ids):
    def projection(b):
        o=json.loads(b)
        return [{'task_id':str(x['id']),'source_group_id':str(x['group_id']),'dataset_role':str(x['split'])}
                for x in o['membership']]
    rows=reader.read(SPLIT,projection)
    by_id={r['task_id']:r for r in rows}
    if len(by_id)!=len(rows):raise ValueError('DUPLICATE_ID')
    if any(x not in by_id or by_id[x]['dataset_role']!='Learn' for x in learn_ids):raise ValueError('LEARN_ROLE_MISMATCH')
    partitions={'Learn96':[], 'Pilot24':[], 'Dev40':[], 'Future196':[], 'OtherGate':[]}
    for row in rows:
        role=row['dataset_role'];tid=row['task_id']
        key=('Learn96' if tid in learn_ids else 'Pilot24') if role=='Learn' else {'Dev':'Dev40','Future':'Future196','Gate':'OtherGate'}[role]
        partitions[key].append(row)
    intersections=[]
    keys=['Learn96','Pilot24','Dev40','Future196']
    for i,a in enumerate(keys):
        for b in keys[i+1:]:
            ids=sorted({r['task_id'] for r in partitions[a]} & {r['task_id'] for r in partitions[b]})
            groups=sorted({r['source_group_id'] for r in partitions[a]} & {r['source_group_id'] for r in partitions[b]})
            intersections.append(dict(left=a,right=b,task_ids=ids,source_groups=groups))
    result=dict(partitions=partitions,intersections=intersections,passed=not any(x['task_ids'] or x['source_groups'] for x in intersections),
                source=SPLIT,source_role='USER_SUPPLIED_LOCAL_ENTRY',content_read=False)
    save(reader.out/'Dataset_Identity_Audit.json',result)
    return result
