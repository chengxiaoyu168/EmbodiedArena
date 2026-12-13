"""Local Bittensor protocol round-trip, no persisted wallet or extrinsics."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import ClassVar

import bittensor as bt
from bittensor_wallet import Keypair
from chain import checkpoint, rpc, GENESIS

HERE = Path(__file__).resolve().parent


class Policy(bt.Synapse):
    challenge: str = ''
    answer: str = ''
    signature: str = ''
    required_hash_fields: ClassVar[tuple[str, ...]] = ('challenge',)


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(',', ':'), sort_keys=True)


def challenge(block, *, local=False):
    if local:
        if block['network'] != 'chopsticks-local' or block['genesis'] != '0x' + '45'*32:
            raise ValueError('Wrong dev chain')
    elif block['network'] != 'test' or block['genesis'] != GENESIS:
        raise ValueError('Wrong network')
    return encode(dict(protocol='EA1', task='crossing', **{
        k: block[k] for k in ('genesis', 'height', 'hash')}))


class Miner:
    def __init__(self, key, theta=None):
        self.theta = theta or [4, 3, .065, .145, 1.3, 1.2]
        self.key = key

    async def forward(self, synapse: Policy) -> Policy:
        synapse.answer = encode(dict(address=self.key.ss58_address,
                                     theta=self.theta))
        synapse.signature = self.key.sign((synapse.challenge + '\n' + synapse.answer).encode()).hex()
        return synapse


class Validator:
    def __init__(self, block, address, *, local=False):
        self.expected = challenge(block, local=local)
        self.address = address
        self.used = False

    def score(self, response):
        if self.used or response.challenge != self.expected:
            raise ValueError('Unexpected or repeated challenge')
        answer = json.loads(response.answer)
        payload = (self.expected + '\n' + response.answer).encode()
        if answer['address'] != self.address or not Keypair(ss58_address=self.address).verify(
                payload, bytes.fromhex(response.signature)):
            raise ValueError('Invalid miner signature')
        data = dict(**json.loads(self.expected), theta=answer['theta'])
        result = subprocess.run(['node', str(HERE / 'verify.cjs')], input=encode(data),
                                text=True, capture_output=True, timeout=10, check=True)
        self.used = True
        return json.loads(result.stdout)


async def demo(block):
    key = Keypair.create_from_seed(os.urandom(32).hex())
    validator = Validator(block, key.ss58_address)
    request = Policy(challenge=validator.expected)
    reply = await Miner(key).forward(Policy.model_validate_json(request.model_dump_json()))
    response = Policy.model_validate_json(reply.model_dump_json())
    return dict(mode='local', challenge=json.loads(response.challenge), answer=json.loads(response.answer),
                signature=response.signature, result=validator.score(response))


if __name__ == '__main__':
    import asyncio
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        proof = json.loads((HERE / 'receipt.json').read_text())
        block = json.loads((HERE / 'checkpoint.json').read_text())
        head = checkpoint()
        actual, = rpc(('chain_getBlockHash', [block['height']]))
        if head['height'] < block['height'] or actual != block['hash']:
            raise ValueError('Checkpoint not confirmed')
        reply = Policy(challenge=encode(proof['challenge']), answer=encode(proof['answer']),
                       signature=proof['signature'])
        if Validator(block, proof['answer']['address']).score(reply) != proof['result']:
            raise ValueError('Replay differs')
        print('Confirmed block, signature and 24 trials', actual)
    else:
        block = checkpoint() if args.live else json.loads((HERE / 'checkpoint.json').read_text())
        print(json.dumps(asyncio.run(demo(block)), indent=2))
