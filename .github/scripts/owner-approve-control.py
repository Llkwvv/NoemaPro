"""Owner-only, one exact control upgrade; never run by the coding agent.

The owner supplies an existing App key file explicitly. No key discovery,
credential-store access, repository setting change, or merge is performed.
"""
import argparse
import base64
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

REPO = 'Llkwvv/NoemaPro'
APP_ID = '6035198'
CHECK = 'fde-governance/admission'

def gh(path):
    return json.loads(subprocess.check_output(['gh', 'api', path], text=True))

def scope(pr, base, head):
    item = gh(f'repos/{REPO}/pulls/{pr}')
    actual = gh(f'repos/{REPO}/git/ref/heads/main')['object']['sha']
    if item['state'] != 'open' or item['base']['sha'] != base or item['head']['sha'] != head or actual != base:
        raise ValueError('PR/main changed: review the new exact candidate; do not reuse approval')
    return item

def review_state(comments, threads, head):
    # Only the installed reviewer bot's exact-head receipt is evidence.
    receipts=[]
    for comment in comments:
        if comment['user']['login'] != 'chatgpt-codex-connector[bot]' or comment['user']['type'] != 'Bot':
            continue
        match=re.search(r'<!-- codex-review-state:v1 (.*?) -->',comment['body'])
        if match:
            state=json.loads(match.group(1))['code_review']
            if state['commit_sha']==head:
                receipts.append(state)
    if not receipts or any(r['status']!='completed' or r['has_unresolved_findings'] is not False for r in receipts):
        raise ValueError('Exact candidate code review is missing, running or has unresolved findings')
    if threads['pageInfo']['hasNextPage'] or any(not t['isResolved'] for t in threads['nodes']):
        raise ValueError('Unresolved review threads or incomplete review-thread coverage')

def review_ready(pr, head):
    comments=[]
    page=1
    while True:
        batch=gh(f'repos/{REPO}/issues/{pr}/comments?per_page=100&page={page}')
        comments.extend(batch)
        if len(batch)<100:
            break
        page+=1
    query='query($number:Int!){repository(owner:"Llkwvv",name:"NoemaPro"){pullRequest(number:$number){reviewThreads(first:100){nodes{isResolved} pageInfo{hasNextPage}}}}}'
    result=json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+query,
                                             '-F','number='+str(pr)],text=True))
    review_state(comments,
                 result['data']['repository']['pullRequest']['reviewThreads'],head)

def request(method, path, token, body=None):
    req = urllib.request.Request('https://api.github.com'+path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Authorization':'Bearer '+token, 'Accept':'application/vnd.github+json',
                 'Content-Type':'application/json', 'User-Agent':'Noema-owner-exact-control-review'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read())

def approve(args):
    if not args.approve_exact_candidate:
        raise ValueError('Only the owner may explicitly approve the exact reviewed base/head')
    item = scope(args.pr,args.base,args.head)
    runs_path=f'repos/{REPO}/actions/workflows/439228001/runs?event=pull_request_target&per_page=30'
    prior={run['id'] for run in gh(runs_path)['workflow_runs']} if item['draft'] else set()
    if item['draft']:
        subprocess.run(['gh','pr','ready',str(args.pr),'--repo',REPO],check=True)
    # Observe the exact new event, not a fixed delay or an older completed run.
    for _ in range(90):
        scope(args.pr,args.base,args.head)
        # Event workflow SHA may be the trusted base; REST runs also expose
        # the candidate head. Bind either representation to this exact PR/head.
        runs=[run for run in gh(runs_path)['workflow_runs']
              if run['id'] not in prior and run['head_sha'] in (args.base,args.head)
              and any(pr['number']==args.pr and pr['head']['sha']==args.head for pr in run['pull_requests'])]
        settled=bool(runs) and all(run['status']=='completed' for run in runs)
        checks=gh(f'repos/{REPO}/commits/{args.head}/check-runs?per_page=100')['check_runs']
        pending=[c for c in checks if c['status']!='completed']
        preflight=[c for c in checks if c['name']=='candidate-control-preflight']
        if settled and not pending and preflight and all(c['conclusion']=='success' for c in preflight):
            break
        if not pending and preflight and any(c['conclusion']!='success' for c in preflight):
            raise ValueError('Candidate preflight failed; no approval published')
        time.sleep(4)
    else:
        raise ValueError('Checks have not settled; no approval published')
    review_ready(args.pr,args.head)
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    encode=lambda b:base64.urlsafe_b64encode(b).rstrip(b'=')
    now=int(time.time())
    body=encode(json.dumps({'alg':'RS256','typ':'JWT'},separators=(',',':')).encode())+b'.'+encode(json.dumps({'iat':now-30,'exp':now+300,'iss':APP_ID},separators=(',',':')).encode())
    key=serialization.load_pem_private_key(Path(args.key_file).read_bytes(),password=None)
    jwt=(body+b'.'+encode(key.sign(body,padding.PKCS1v15(),hashes.SHA256()))).decode()
    if str(request('GET','/app',jwt)['id'])!=APP_ID:
        raise ValueError('The supplied key belongs to a different App')
    installations=request('GET','/app/installations',jwt)
    candidates=[i for i in installations if i['account']['login'].lower()=='llkwvv']
    if len(candidates)!=1:
        raise ValueError('Expected exactly one owner installation')
    token=request('POST',f"/app/installations/{candidates[0]['id']}/access_tokens",jwt,
                  {'repositories':['NoemaPro'],'permissions':{'checks':'write','contents':'read','pull_requests':'read'}})['token']
    scope(args.pr,args.base,args.head)
    review_ready(args.pr,args.head)
    summary=f'Independent owner control review; project {REPO}; base {args.base}; head {args.head}. One-time 1.20.0 collaborative-review compatibility, historical evidence preserved; no general bypass, no automatic final acceptance.'
    result=request('POST',f'/repos/{REPO}/check-runs',token,
                   {'name':CHECK,'head_sha':args.head,'status':'completed','conclusion':'success',
                    'output':{'title':'Exact independent owner control approval','summary':summary}})
    print(json.dumps({'pr':args.pr,'base':args.base,'head':args.head,'check_id':result['id'],'conclusion':result['conclusion']},indent=2))
    print('No merge performed. Return this receipt to the coding agent for normal protected integration.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pr',type=int,required=True);p.add_argument('--base',required=True);p.add_argument('--head',required=True)
    p.add_argument('--key-file',required=True,help='Existing owner-held App key; never send its content to the agent')
    p.add_argument('--approve-exact-candidate',action='store_true')
    try:
        approve(p.parse_args())
    except Exception as exc:
        # No response bodies, JWTs, key bytes or token values are printed.
        print('No successful approval receipt: '+type(exc).__name__)
        raise SystemExit(1)
