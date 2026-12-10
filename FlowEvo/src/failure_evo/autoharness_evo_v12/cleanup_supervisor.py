import subprocess,os,time,json
child=subprocess.Popen(['python','-c','import os,time;os.setuid(65534);time.sleep(60)'])
time.sleep(.1)
p=subprocess.run(['python','/cleanup.py'],capture_output=True,timeout=4)
r=json.loads(p.stdout);child.wait(timeout=2)
assert p.returncode==0 and not r['remaining'] and not r['errors']
print(json.dumps({'status':'PASS','workload_killed':child.returncode!=0,'remaining_count':len(r['remaining']),'error_count':len(r['errors'])}))
