"""Teacher-only SSE, using the existing killable monotonic deadline boundary.

Raw bytes are fsynced before parsing. An aggregate is replayable only after
finish + usage + [DONE]. Reasoning is archived separately and never code input.
No HTTP retry after send, no resume from a partial stream, no hidden API calls.
"""
import codecs
import hashlib
import json
import os
import time
import types
from pathlib import Path
from . import deadline_transport as base
from .workflow_delivery_v4 import strict_object

VERSION='teacher-sse-durable-v1'

class StreamError(ValueError): pass

class Collector:
    def __init__(self):
        self.decoder=codecs.getincrementaldecoder('utf-8')('strict')
        self.buffer='';self.data=[];self.done=False;self.finish=None;self.usage=None
        self.identity={};self.content=[];self.reasoning=[];self.events=0

    def feed(self,block):
        self.buffer+=self.decoder.decode(block)
        while '\n' in self.buffer:
            line,self.buffer=self.buffer.split('\n',1);line=line.removesuffix('\r')
            if self.done:
                if line.strip():raise StreamError('EVENT_AFTER_DONE')
                continue
            if not line:
                if self.data:self.event('\n'.join(self.data));self.data=[]
            elif line.startswith(':'):continue
            elif line.startswith('data:'):self.data.append(line[5:].removeprefix(' '))
            else:raise StreamError('UNSUPPORTED_SSE_FIELD')
        if self.done and self.buffer.strip():raise StreamError('TRAILING_DATA_AFTER_DONE')

    def event(self,text):
        if text=='[DONE]':
            if self.finish is None or self.usage is None:raise StreamError('DONE_WITHOUT_FINISH_OR_USAGE')
            self.done=True;return
        obj=strict_object(text);self.events+=1
        if 'error' in obj:raise StreamError('PROVIDER_STREAM_ERROR')
        for key in ('id','model','system_fingerprint','created'):
            val=obj.get(key)
            if val is not None:
                if key in self.identity and val!=self.identity[key]:raise StreamError('STREAM_IDENTITY_CONFLICT:'+key)
                self.identity[key]=val
        if not self.identity.get('id') or not self.identity.get('model'):raise StreamError('STREAM_IDENTITY_MISSING')
        choices=obj.get('choices')
        if not isinstance(choices,list) or len(choices)>1:raise StreamError('SINGLE_CHOICE_REQUIRED')
        for choice in choices:
            if not isinstance(choice,dict) or choice.get('index')!=0:raise StreamError('CHOICE_INDEX')
            delta=choice.get('delta')
            if not isinstance(delta,dict):raise StreamError('DELTA_OBJECT_REQUIRED')
            if delta.get('role') not in (None,'assistant'):raise StreamError('ROLE_CONFLICT')
            if delta.get('tool_calls') or delta.get('function_call'):raise StreamError('TEACHER_TOOL_CALL_UNEXPECTED')
            for key,dest in [('content',self.content),('reasoning_content',self.reasoning)]:
                val=delta.get(key)
                if val is not None and not isinstance(val,str):raise StreamError('DELTA_TEXT_REQUIRED:'+key)
                if val:
                    if self.finish is not None:raise StreamError('CONTENT_AFTER_FINISH')
                    dest.append(val)
            finish=choice.get('finish_reason')
            if finish is not None:
                if self.finish is not None:raise StreamError('DUPLICATE_FINISH')
                if not isinstance(finish,str) or not finish:raise StreamError('INVALID_FINISH_REASON')
                self.finish=finish
        usage=obj.get('usage')
        if usage is not None:
            if self.finish is None:raise StreamError('USAGE_BEFORE_FINISH')
            if self.usage is not None:raise StreamError('DUPLICATE_USAGE')
            if not isinstance(usage,dict):raise StreamError('USAGE_OBJECT_REQUIRED')
            for key in ['prompt_tokens','completion_tokens','total_tokens']:
                if type(usage.get(key)) is not int or usage[key]<0:raise StreamError('INVALID_USAGE:'+key)
            if usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']:raise StreamError('USAGE_SUM')
            self.usage=usage

    def result(self):
        self.decoder.decode(b'',final=True)
        if not self.done or self.data or self.buffer.strip():raise StreamError('INCOMPLETE_SSE')
        return {**self.identity,'object':'chat.completion','choices':[{'index':0,
            'finish_reason':self.finish,'message':{'role':'assistant','content':''.join(self.content),
            'reasoning_content':''.join(self.reasoning)}}],'usage':self.usage}

def receipt_at(folder,request_id,wire_sha):
    recovered=base.receipt_at(folder,request_id,wire_sha)
    if recovered is None:return None
    receipt,aggregate=recovered
    raw=(Path(folder)/'response.sse.complete.bin').read_bytes()
    if len(raw)!=receipt['sse_bytes'] or hashlib.sha256(raw).hexdigest()!=receipt['sse_sha256']:
        raise ValueError('SSE_ARCHIVE_IDENTITY_CONFLICT')
    collector=Collector();collector.feed(raw)
    if json.loads(aggregate)!=collector.result():raise ValueError('SSE_AGGREGATE_CONFLICT')
    return receipt,aggregate

def _child(pipe,identity,wire,key,policy,limits,folder,deadline,factory):
    connection=None;folder=Path(folder)
    def exchange(kind,**payload):
        pipe.send((kind,payload))
        if pipe.recv()!='ACK':raise PermissionError('parent permission missing')
    try:
        for attempt in range(1,policy['max_connect_attempts']+1):
            if attempt>1:
                delay=policy['backoff_seconds'][attempt-2]
                pipe.send(('CONNECT_WAIT',dict(seconds=delay,next_attempt=attempt)));time.sleep(delay)
            if time.monotonic()>=deadline:raise TimeoutError('total deadline before connect')
            exchange('CONNECT_ATTEMPT',attempt=attempt)
            try:
                connection=factory(policy,min(policy['connect_timeout_seconds'],max(.001,deadline-time.monotonic())))
                connection.connect();break
            except Exception as exc:
                pipe.send(('CONNECT_FAILED',dict(attempt=attempt,error_type=type(exc).__name__)))
                if connection is not None:connection.close();connection=None
                if not base._retryable(exc) or attempt==policy['max_connect_attempts']:raise
        exchange('SEND_PERMISSION')
        connection.sock.settimeout(min(policy['response_timeout_seconds'],max(.001,deadline-time.monotonic())))
        connection.request('POST','/chat/completions',body=wire,
            headers={'Content-Type':'application/json','Accept':'text/event-stream','Authorization':'Bearer '+key})
        pipe.send(('WAITING_HEADERS',{}));response=connection.getresponse()
        pipe.send(('READING_SSE',dict(http_status=response.status)))
        collector=Collector();n=0;digest=hashlib.sha256()
        with (folder/'response.partial.bin').open('xb') as f:
            while not collector.done:
                if time.monotonic()>=deadline:raise TimeoutError('total deadline while reading SSE')
                block=response.read1(min(65536,limits['max_response_bytes']+1-n))
                if not block:raise EOFError('SSE ended before DONE')
                f.write(block);f.flush();os.fsync(f.fileno());n+=len(block);digest.update(block)
                if n>limits['max_response_bytes']:raise StreamError('SSE_BYTE_LIMIT')
                if response.status!=200:raise StreamError('HTTP_STATUS:'+str(response.status))
                if 'text/event-stream' not in (response.getheader('Content-Type') or ''):raise StreamError('SSE_CONTENT_TYPE')
                collector.feed(block)
        result=collector.result()
        os.replace(folder/'response.partial.bin',folder/'response.sse.complete.bin');base.fsync_dir(folder)
        aggregate=base.canonical(result).encode()
        with (folder/'response.complete.bin').open('xb') as f:f.write(aggregate);f.flush();os.fsync(f.fileno())
        base.fsync_dir(folder)
        receipt=dict(request_id=identity['request_id'],wire_sha256=identity['wire_sha256'],
            identity_sha256=base.fingerprint(identity),body_complete=True,body_sha256=hashlib.sha256(aggregate).hexdigest(),
            body_bytes=len(aggregate),http_status=response.status,response_id_header=response.getheader('x-request-id'),
            monotonic_completed=time.monotonic(),transport_version=VERSION,sse_sha256=digest.hexdigest(),sse_bytes=n,
            sse_events=collector.events,done_received=True,usage_received=True,finish_reason=collector.finish,
            delivery_complete=collector.finish=='stop',
            non_stop_policy='Complete transport with usage is settled; non-stop candidate is rejected, not executed.')
        base.durable_json(folder/'Response_Complete.json',receipt)
        pipe.send(('BODY_DURABLE',dict(body_bytes=n)))
    except BaseException as exc:
        # Persist the precise protocol/transport cause without credentials/body.
        base.durable_json(folder/'SSE_Error.json',dict(type=type(exc).__name__,message=str(exc)[:500],
            candidate_execution='NOT_EXECUTED',no_resend=True))
        try:pipe.send(('TRANSPORT_ERROR',dict(error_type=type(exc).__name__)))
        except (OSError,EOFError):pass
    finally:
        if connection is not None:connection.close()
        pipe.close()

_env=dict(base.post_with_deadline.__globals__)
_env.update(_child=_child,receipt_at=receipt_at,VERSION=VERSION)
_post=types.FunctionType(base.post_with_deadline.__code__,_env,'teacher_sse_post',base.post_with_deadline.__defaults__)
_post.__kwdefaults__=base.post_with_deadline.__kwdefaults__

def post_with_deadline(body,key,**kwargs):
    if body.get('stream') is not True or body.get('stream_options')!={'include_usage':True}:
        raise ValueError('TEACHER_SSE_WIRE_REQUIRED_BEFORE_SEND')
    return _post(body,key,**kwargs)
