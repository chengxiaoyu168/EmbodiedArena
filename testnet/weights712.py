"""Single-miner SN712 test. Read-only by default. Never stakes or starts emissions."""
import argparse
import json
from connect import bt, OUT, OWNER, ROLES, wallet, public, binding, discover, final_block, audit, atomic

NET = 712

def check(s, block, address, roles, owner):
    b = block['height']
    sub = discover(s, block, address, NET)
    if sub.owner_hotkey != owner or sub.network_registered_at != 8653557 or sub.subnet_name != 'EmbodiedArena':
        raise ValueError('Unexpected subnet identity')
    graph = s.metagraph(NET, lite=True, block=b)
    state = binding(graph, sub, address, roles)
    m, v = state['miner_uid'], state['validator_uid']
    rows = dict(s.weights(NET, block=b))
    row = [(int(i),int(w)) for i,w in rows.get(v,[]) if w]
    hp = s.get_subnet_hyperparameters(NET,block=b)
    state.update(block=block, weights=row, active=bool(hp.subnet_is_active),
                 commit_reveal=bool(hp.commit_reveal_weights_enabled))
    atomic(OUT/'weights-712.json',state)
    print('test',b,'miner',m,'validator',v,'permit',state.get('validator_permit'),
          'active',state['active'],'weights',row,flush=True)
    if m is None or v is None:
        return state, 'Missing UID'
    if row:
        return state, 'Existing weights match' if row==[(m,65535)] else 'Existing weights differ; no overwrite'
    if not state.get('validator_permit'):
        return state, 'Validator permit unavailable'
    if not state['active']:
        return state, 'Subnet not active'
    if hp.min_allowed_weights!=1 or hp.max_weight_limit!=65535 or len(graph.hotkeys)!=3:
        return state, 'Single miner test no longer appropriate'
    if s.blocks_since_last_update(NET,v,block=b)<=hp.weights_rate_limit:
        return state, 'Waiting for weights rate limit'
    return state, None

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--submit',action='store_true')
    a=p.parse_args()
    OUT.mkdir(exist_ok=True)
    address=wallet(OWNER).coldkeypub.ss58_address
    roles={r:public(n) for r,n in ROLES.items()}
    owner=public(OWNER)
    with bt.Subtensor(network='test') as s:
        state,reason=check(s,final_block(s),address,roles,owner)
    if reason or not a.submit:
        print(reason or 'Read-only check passed')
        return
    path=max(OUT.glob('test-712-*.json'),key=lambda x:x.stat().st_mtime,default=None)
    if not path:
        raise SystemExit('Run bash testnet/ea.sh run 712 first')
    audit(path)
    data=json.loads(path.read_text())
    ctx=data['context']
    if data['result']['score']<=0 or any(ctx[k]!=state[k] for k in ('netuid','miner','validator','miner_uid','validator_uid','owner','owner_hotkey')):
        raise SystemExit('No eligible matching score')
    if input(f"Testnet SN712 · score {data['result']['score']} · 100% to sole miner UID {state['miner_uid']}. Type YES to submit once: ")!='YES':
        return
    w=wallet(ROLES['validator'])
    if w.hotkey.ss58_address!=roles['validator']:
        raise SystemExit('Wrong validator')
    with bt.Subtensor(network='test') as s:
        block=final_block(s)
        fresh,reason=check(s,block,address,roles,owner)
        if reason or not 0<=block['height']-ctx['block']['height']<=360 or any(fresh[k]!=state[k] for k in ('miner_uid','validator_uid')):
            raise SystemExit(reason or 'Refresh signed round')
        with (OUT/'weights-712.pending').open('x') as f:
            f.write(f"{block['height']} {path.name}\n")
        result=s.set_weights(wallet=w,netuid=NET,uids=[state['miner_uid']],weights=[1.0],
                             max_attempts=1,wait_for_inclusion=True,wait_for_finalization=True)
        print('Submission',result.success,result.message,'Check again after reveal. Do not resubmit.')
        check(s,final_block(s),address,roles,owner)

if __name__=='__main__':
    main()
