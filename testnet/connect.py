"""Discover an owned test subnet and run one verified two-process exchange."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import time

import bittensor as bt
from chain import GENESIS
from nodes import atomic, roundtrip, verify_receipt

WALLET = 'ea-test'
OWNER = 'arena-owner'
ROLES = {'miner': 'arena-miner', 'validator': 'arena-validator'}
OUT = Path('runs')


def final_block(s):
    if s.substrate.get_block_hash(0) != GENESIS:
        raise ValueError('Unexpected genesis. Stopping.')
    h = s.substrate.get_chain_finalised_head()
    return dict(hash=h, network='test', genesis=GENESIS,
                height=int(s.substrate.get_block_number(h)),
                checkedAt=datetime.now(timezone.utc).isoformat(timespec='seconds'))


def discover(s, block, address, netuid):
    b = block['height']
    candidates = [s.subnet(netuid, block=b)] if netuid else s.all_subnets(block=b)
    found = [x for x in candidates if x and x.netuid > 0 and x.owner_coldkey == address]
    if netuid and not found:
        raise ValueError('NetUID missing or wrong coldkey. Check finality and owner.')
    if len(found) > 1:
        raise ValueError('Multiple owned subnets. Supply --netuid.')
    return found[0] if found else None


def gate(s, b):
    last = int(s.query_subtensor('LastRateLimitedBlock', params=['NetworkLastRegistered'], block=b).value)
    limit = int(s.query_subtensor('NetworkRateLimit', block=b).value)
    return last + limit, max(0, last + limit - b)


def wallet(name):
    return bt.Wallet(name=WALLET, hotkey=name, path=str(Path.home()/'.bittensor/wallets'))


def public(name):
    w = wallet(name)
    if not w.hotkey_file.exists_on_device():
        raise ValueError(f'Missing {name}. Run bash testnet/ea.sh prepare.')
    if w.hotkeypub_file.exists_on_device():
        return w.hotkeypub.ss58_address
    print('Unlock locally to read public address:', name, flush=True)
    return w.hotkey.ss58_address


def binding(graph, subnet, address, roles, *, owner_mode=False):
    if int(graph.netuid) != subnet.netuid or subnet.owner_coldkey != address:
        raise ValueError('Subnet mismatch')
    if owner_mode:
        if (subnet.netuid != 712 or int(subnet.network_registered_at) != 8653557
                or roles['validator'] != subnet.owner_hotkey or roles['miner'] == roles['validator']):
            raise ValueError('Invalid SN712 owner role')
    elif len({subnet.owner_hotkey, roles['miner'], roles['validator']}) != 3:
        raise ValueError('Use three distinct hotkeys')
    data = dict(netuid=subnet.netuid, owner=address, owner_hotkey=subnet.owner_hotkey,
                registered_at=int(subnet.network_registered_at), **roles)
    for role, hotkey in roles.items():
        uid = None
        if hotkey in graph.hotkeys:
            i = graph.hotkeys.index(hotkey)
            if graph.coldkeys[i] != address:
                raise ValueError('Unexpected node owner')
            uid = int(graph.uids[i])
            if role == 'validator':
                data['validator_permit'] = bool(graph.validator_permit[i])
        data[role+'_uid'] = uid
    if owner_mode:
        if data['validator_uid'] != 0 or data['miner_uid'] != 1:
            raise ValueError('Expected SN712 UID 0 -> UID 1')
        data['owner_mode'] = True
    return data


def register(role, netuid):
    # Only called after explicit --register and a fresh ownership / UID check.
    if not sys.stdin.isatty():
        raise RuntimeError('Interactive terminal required')
    print(f'Testnet {netuid}: review {role} burn and fee in BTCLI. Decline to stop.', flush=True)
    subprocess.run([str(Path(sys.executable).with_name('btcli')), 'subnet', 'register',
                    '--network', 'test', '--netuid', str(netuid), '--wallet-name', WALLET,
                    '--wallet-path', str(Path.home()/'.bittensor/wallets'),
                    '--hotkey', ROLES[role], '--prompt'], check=True)


def audit(path):
    receipt = json.loads(path.read_text())
    verify_receipt(receipt)
    c = receipt['context']
    uid = c['netuid']
    if not isinstance(uid, int) or not 1 <= uid <= 65535:
        raise ValueError('Registered receipt required')
    block = c['block']
    b = block['height']
    with bt.Subtensor(network='test') as s:
        if final_block(s)['height'] < b or s.substrate.get_block_hash(b) != block['hash']:
            raise ValueError('Unconfirmed block')
        sub = discover(s, block, c['owner'], uid)
        graph = s.metagraph(uid, lite=True, block=b)
        expected = binding(graph, sub, c['owner'], {r:c[r] for r in ROLES}, owner_mode=c.get('owner_mode') is True)
        if int(graph.block) != b or any(c[k] != v for k,v in expected.items()):
            raise ValueError('Historical metagraph mismatch')
        if any(expected[r+'_uid'] is None for r in ROLES):
            raise ValueError('Unregistered participant')
    print('Verified historical ownership, UIDs, permit status, signatures and score.', uid, b)
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit', type=Path)
    p.add_argument('--netuid', type=int)
    p.add_argument('--watch', action='store_true', help='wait for ownership')
    p.add_argument('--address', help='public coldkey, read only')
    p.add_argument('--run', action='store_true', help='run registered nodes once')
    p.add_argument('--register', action='store_true', help='prompt once per missing node')
    a = p.parse_args()
    if a.audit:
        return audit(a.audit)
    if a.netuid is not None and not 1 <= a.netuid <= 65535:
        p.error('Invalid NetUID')
    if a.register and not a.run or a.run and a.address:
        p.error('Use --run [--register] without --address')
    address = a.address or wallet(OWNER).coldkeypub.ss58_address
    bt.Keypair(ss58_address=address)
    OUT.mkdir(exist_ok=True)
    selected = a.netuid
    if a.run:
        for name in [OWNER, *ROLES.values()]:
            if not wallet(name).hotkey_file.exists_on_device():
                raise ValueError(f'Missing {name}. Run bash testnet/ea.sh prepare.')
    roles = None
    attempted = {}
    while True:
        with bt.Subtensor(network='test') as s:
            block = final_block(s)
            b = block['height']
            sub = discover(s, block, address, selected)
            if not sub:
                target, left = gate(s, b)
                print(f'test #{b} | no owned subnet | registration threshold #{target} | {left} blocks left', flush=True)
                if not a.watch:
                    return 2
            else:
                selected = int(sub.netuid)
                print(f'test #{b} | verified coldkey | NetUID {selected}', flush=True)
                if not a.run:
                    atomic(OUT/'discovery.json', dict(block=block, netuid=selected, owner=address,
                           owner_hotkey=sub.owner_hotkey, registered_at=int(sub.network_registered_at)))
                    print(f'\aReady: bash testnet/ea.sh join {selected}')
                    return 0
                if roles is None:
                    print('\aChecking local hotkeys...', flush=True)
                    owner_key = public(OWNER)
                    roles = {r: public(n) for r,n in ROLES.items()}
                    continue  # refresh after any password prompts
                if owner_key != sub.owner_hotkey:
                    raise ValueError('Owner hotkey differs from arena-owner')
                graph = s.metagraph(selected, lite=True, block=b)
                if int(graph.block) != b:
                    raise ValueError('Stale metagraph')
                data = binding(graph, sub, address, roles)
                atomic(OUT/f'status-{selected}.json', dict(block=block, **data))
                missing = next((r for r in roles if data[r+'_uid'] is None), None)
                if not missing:
                    print('UIDs', data['miner_uid'], data['validator_uid'],
                          'validator permit', data['validator_permit'], flush=True)
                    break
                if not a.register:
                    raise ValueError('Missing UID: '+missing+'. Use join for interactive registration.')
                if missing in attempted:
                    if time.monotonic()-attempted[missing] > 180:
                        raise TimeoutError('UID not finalized. Check status before any retry.')
                    print('Waiting for finalized UID:', missing, flush=True)
                else:
                    register(missing, selected)
                    attempted[missing] = time.monotonic()
        time.sleep(15 if sub else 30)
    # No Subtensor connection or coldkey is passed to the two processes.
    print('解锁验证者热钥 / Unlock validator hotkey', flush=True)
    receipt = roundtrip(block, data, wallet(ROLES['validator']).hotkey, ROLES['miner'], WALLET)
    dest = OUT/f"test-{selected}-{b}-{receipt['context']['nonce'][:8]}.json"
    atomic(dest, receipt)
    print('Verified registered local exchange; no weights submitted.', dest)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
