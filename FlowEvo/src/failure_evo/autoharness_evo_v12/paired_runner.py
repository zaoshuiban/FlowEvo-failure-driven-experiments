def identity_queue(rows):
    out=[]
    for i,row in enumerate(sorted(rows,key=lambda r:r['task_id'])):
        for arm in (('champion','candidate') if i%2==0 else ('candidate','champion')):
            out.append({'task_id':row['task_id'],'source_group_id':row['source_group_id'],'arm':arm})
    return out
def run(*args,**kwargs):raise PermissionError('PREPARATION_ONLY_ACTOR_DISABLED')
