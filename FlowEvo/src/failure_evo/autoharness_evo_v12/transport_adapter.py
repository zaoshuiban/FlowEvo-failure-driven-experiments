"""Frozen preflight; Phase 0 has no callable network transport entry."""
from safety_runtime import teacher_sse_transport_v2,deadline_transport
from safety_runtime.network_transport import DEFAULT_POLICY

def preflight(body,stage_remaining,authorization_remaining,episode_remaining=None,teacher=False):
    windows=[stage_remaining,authorization_remaining]+([] if episode_remaining is None else [episode_remaining])
    if min(windows)<640:raise ValueError('SEND_WINDOW_640')
    if teacher and (body.get('stream') is not True or body.get('stream_options')!={'include_usage':True}):raise ValueError('SSE_WIRE_REQUIRED')
    return {'total_seconds':min(600,min(windows)-40),'response_timeout_seconds':120,'raw_sse_limit':32*1024*1024,'decoded_limit':4*1024*1024}

def send(*args,**kwargs):raise PermissionError('PREPARATION_ONLY_NO_MODEL_TRANSPORT')
