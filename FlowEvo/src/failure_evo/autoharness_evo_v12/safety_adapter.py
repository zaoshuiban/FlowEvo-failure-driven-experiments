"""Neutral bounded process receipts; does not import historical executors."""
import hashlib,subprocess,time,uuid

def logged_process(argv,timeout):
    started=time.monotonic()
    try:
        p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
        return {'execution_status':'RETURNED','exit_code':p.returncode,'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest(),'elapsed_seconds':time.monotonic()-started}
    except subprocess.TimeoutExpired:return {'execution_status':'TIMEOUT','elapsed_seconds':time.monotonic()-started}

def echo_health(image):
    return logged_process(['docker','run','--rm','--pull','never','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--memory','32m','--memory-swap','32m','--pids-limit','16',image,'echo','HEALTHY'],10)
