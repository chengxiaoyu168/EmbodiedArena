"""Two-process Axon / Dendrite runner. Loopback only. No chain writes."""
import argparse
import asyncio
import dataclasses
import json
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

import bittensor as bt
import uvicorn
from adapter import HERE, Miner, Policy, Validator, challenge, encode
from chain import checkpoint

HOST = '127.0.0.1'


def ephemeral():
    return bt.Keypair.create_from_seed(secrets.token_hex(32))


def atomic(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(encode(value) + '\n')
    tmp.replace(path)


def request_text(context):
    local = context['block']['network'] == 'chopsticks-local'
    base = json.loads(challenge(context['block'], local=local))
    if local:
        base['network'] = 'chopsticks-local'
    return encode(dict(base, protocol='EA1-loopback', netuid=context['netuid'],
                       miner=context['miner'], validator=context['validator'],
                       nonce=context['nonce']))


def unlock_miner(wallet):
    # Axon reads wallet.hotkey during request verification and response signing.
    # Resolve the encrypted key once before the endpoint becomes reachable.
    print('解锁矿工热钥 / Unlock miner hotkey', flush=True)
    return SimpleNamespace(hotkey=wallet.hotkey, coldkeypub=wallet.coldkeypub)


def serve(folder, wallet=None, dev=None):
    if wallet is not None:
        wallet = unlock_miner(wallet)
    context = json.loads((folder/'request.json').read_text())
    if dev:
        if dev not in ('Charlie','Eve') or context['block']['network'] != 'chopsticks-local':
            raise ValueError('Invalid development context')
        key = bt.Keypair.create_from_uri('//'+dev)
        wallet = SimpleNamespace(hotkey=key, coldkeypub=key)
    if wallet is None:
        if context['netuid'] is not None:
            raise ValueError('Missing registered miner')
        key = ephemeral()
        wallet = SimpleNamespace(hotkey=key, coldkeypub=key)
        context['miner'] = key.ss58_address
    if wallet.hotkey.ss58_address != context['miner']:
        raise ValueError('Miner mismatch')
    expected = request_text(context)
    miner = Miner(wallet.hotkey, [6,2,0,.06,0,2] if dev=='Eve' else None)

    async def forward(synapse: Policy) -> Policy:
        if (synapse.dendrite.hotkey != context['validator'] or
                synapse.challenge != expected or synapse.answer or synapse.signature):
            raise ValueError('Unexpected request')
        response = await miner.forward(synapse)
        server.should_exit = True
        return response

    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
        axon = bt.Axon(wallet=wallet, ip=HOST, external_ip=HOST, port=port,
                       external_port=port, max_workers=2)
        axon.attach(forward_fn=forward)
        # SDK 10.5.0's default server binds all interfaces. Use our bound socket.
        server = uvicorn.Server(uvicorn.Config(axon.app, host=HOST, port=port,
                                log_level='warning', access_log=False, loop='asyncio'))
        atomic(folder/'endpoint.json', dataclasses.asdict(axon.info()))
        server.run(sockets=[sock])


async def validate(info, context, key):
    if info.ip != HOST or info.hotkey != context['miner'] or key.ss58_address != context['validator']:
        raise ValueError('Endpoint mismatch')
    judge = Validator(context['block'], info.hotkey, local=context['block']['network']=='chopsticks-local')
    judge.expected = request_text(context)
    # No external IP lookup for the local client. Avoid SDK's same-IP rewrite.
    with patch('bittensor.core.dendrite.networking.get_external_ip', return_value='127.0.0.2'):
        client = bt.Dendrite(wallet=key)
    async with client:
        reply = await client.forward(axons=info, synapse=Policy(challenge=judge.expected),
                                     timeout=30, deserialize=False)
        if isinstance(reply, list):
            reply, = reply
        if not reply.is_success:
            raise RuntimeError(f'Axon {reply.dendrite.status_code}: {reply.dendrite.status_message}')
        result = judge.score(reply)
    payload = dict(context=context, answer=json.loads(reply.answer),
                   miner_signature=reply.signature, result=result, weights_submitted=False)
    payload['validator_signature'] = key.sign(encode(payload).encode()).hex()
    return payload


def verify_receipt(data):
    payload = data.copy()
    signature = bytes.fromhex(payload.pop('validator_signature'))
    c = payload['context']
    if not bt.Keypair(ss58_address=c['validator']).verify(encode(payload).encode(), signature):
        raise ValueError('Invalid validator signature')
    v = Validator(c['block'], c['miner'], local=c['block']['network']=='chopsticks-local')
    v.expected = request_text(c)
    result = v.score(Policy(challenge=v.expected, answer=encode(payload['answer']),
                            signature=payload['miner_signature']))
    if result != payload['result']:
        raise ValueError('Replay mismatch')


def roundtrip(block, binding=None, validator=None, miner_name=None, wallet_name=None):
    key = validator if binding else ephemeral()
    c = dict(block=block, netuid=None, miner=None, validator=key.ss58_address,
             nonce=secrets.token_hex(16), transport='loopback')
    if binding:
        c.update(binding)
        if key.ss58_address != c['validator']:
            raise ValueError('Validator mismatch')
    with tempfile.TemporaryDirectory(prefix='ea-nodes-') as tmp:
        folder = Path(tmp)
        atomic(folder/'request.json', c)
        cmd = [sys.executable, str(HERE/'nodes.py'), 'miner', tmp]
        if binding:
            cmd.extend([wallet_name, miner_name])
        proc = subprocess.Popen(cmd)
        try:
            end = time.monotonic() + (150 if binding else 30)
            while time.monotonic() < end:
                if proc.poll() is not None:
                    raise RuntimeError('Miner exited before startup')
                if (folder/'endpoint.json').exists():
                    info = bt.AxonInfo(**json.loads((folder/'endpoint.json').read_text()))
                    if info.ip != HOST:
                        raise ValueError('Loopback required')
                    with socket.socket() as s:
                        if s.connect_ex((HOST, info.port)) == 0:
                            break
                time.sleep(.1)
            else:
                raise TimeoutError('Miner startup expired')
            if not binding:
                c['miner'] = info.hotkey
            data = asyncio.run(validate(info, c, key))
            verify_receipt(data)
            return data
        finally:
            if proc.poll() is None:
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == '__main__':
    if sys.argv[1:2] == ['miner']:
        if len(sys.argv)==5 and sys.argv[3]=='local-dev':
            serve(Path(sys.argv[2]), dev=sys.argv[4])
        else:
            wallet = bt.Wallet(name=sys.argv[3], hotkey=sys.argv[4]) if len(sys.argv)==5 else None
            serve(Path(sys.argv[2]), wallet)
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument('--live', action='store_true')
        parser.add_argument('--verify', type=Path)
        args = parser.parse_args()
        if args.verify:
            verify_receipt(json.loads(args.verify.read_text()))
            print('Both signatures and 24 trials verified locally')
        else:
            block = checkpoint() if args.live else json.loads((HERE/'checkpoint.json').read_text())
            data = roundtrip(block)
            out = Path('runs')/f"loopback-{block['height']}-{data['context']['nonce'][:8]}.json"
            out.parent.mkdir(exist_ok=True)
            atomic(out, data)
            print('Verified Axon / Dendrite, unregistered, block', block['height'],
                  'score', data['result']['score'], out)
