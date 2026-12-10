import json,os,signal,time
report={'killed':[],'vanished':[],'errors':[],'remaining':[]}
def live_workloads():
 found=[]
 for name in os.listdir('/proc'):
  if not name.isdigit() or int(name)<=1:continue
  try:
   if os.stat('/proc/'+name).st_uid!=65534:continue
   with open('/proc/'+name+'/stat') as f:state=f.read().rsplit(')',1)[1].split()[0]
   if state!='Z':found.append(int(name))
  except (FileNotFoundError,ProcessLookupError):report['vanished'].append(int(name))
  except OSError as e:report['errors'].append({'pid':int(name),'error':repr(e)})
 return found
for pid in live_workloads():
 try:os.kill(pid,signal.SIGKILL);report['killed'].append(pid)
 except ProcessLookupError:report['vanished'].append(pid)
 except OSError as e:report['errors'].append({'pid':pid,'error':repr(e)})
for _ in range(10):
 report['remaining']=live_workloads()
 if not report['remaining']:break
 time.sleep(.05)
print(json.dumps(report,sort_keys=True))
raise SystemExit(1 if report['remaining'] or report['errors'] else 0)
