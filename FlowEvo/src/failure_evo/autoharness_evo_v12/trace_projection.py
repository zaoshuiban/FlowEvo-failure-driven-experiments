"""Positive reconstruction of public native-tool scripts and execution receipts."""
from projection import decode,project,canonical,ProjectionError

def unwrap(x,depth=0):
 if depth>24:raise ProjectionError('NESTING')
 if isinstance(x,str) and x.strip().startswith(('{','[','"')):return unwrap(decode(x),depth+1)
 return x

def response(raw):
 o=decode(raw);scripts=[];finishes=[];dropped=0
 if not isinstance(o,dict):raise ProjectionError('RESPONSE_OBJECT')
 for choice in o.get('choices',[]):
  if not isinstance(choice,dict):raise ProjectionError('CHOICE')
  msg=choice.get('message',{})
  if not isinstance(msg,dict):raise ProjectionError('MESSAGE')
  dropped+=len(set(msg)-{'tool_calls'})
  for call in msg.get('tool_calls',[]):
   if not isinstance(call,dict) or not isinstance(call.get('function'),dict):raise ProjectionError('TOOL')
   f=call['function'];args=unwrap(f.get('arguments',{}))
   if not isinstance(args,dict):raise ProjectionError('ARGS')
   if f.get('name')=='bash' and isinstance(args.get('command'),str):scripts.append(args['command']);dropped+=len(set(args)-{'command'})
   elif f.get('name')=='finish' and isinstance(args.get('output_path'),str):finishes.append(args['output_path']);dropped+=len(set(args)-{'output_path'})
   else:dropped+=len(args)
 dropped+=len(set(o)-{'choices'})
 return {'public_scripts':scripts,'public_finish_paths':finishes},dropped

def request(raw):
 result=project(raw);return result['projection'],result['dropped_non_allowlist_count']
