"""Read-only testnet checkpoint. No wallet, network override or transaction path."""
import datetime
import json
import re
import ssl
import urllib.request
from pathlib import Path

RPC = 'https://test.finney.opentensor.ai/'
GENESIS = '0x8f9cf856bf558a14440e75569c9e58594757048d7b3a84b5d25f6bd978263105'


def rpc(*calls):
    ctx = ssl.create_default_context()
    if Path('/etc/ssl/cert.pem').exists():
        ctx.load_verify_locations('/etc/ssl/cert.pem')
    data = [dict(jsonrpc='2.0', id=i, method=m, params=p)
            for i, (m, p) in enumerate(calls)]
    request = urllib.request.Request(RPC, json.dumps(data).encode(),
        {'Content-Type': 'application/json', 'User-Agent': 'EmbodiedArena-SDK/1.0'})
    with urllib.request.urlopen(request, timeout=20, context=ctx) as res:
        results = {row['id']: row['result'] for row in json.load(res)}
    return [results[i] for i in range(len(calls))]


def checkpoint():
    genesis, block = rpc(('chain_getBlockHash', [0]), ('chain_getFinalizedHead', []))
    if genesis != GENESIS or not re.fullmatch('0x[a-f0-9]{64}', block):
        raise ValueError('Unexpected chain or block')
    header, = rpc(('chain_getHeader', [block]))
    height = int(header['number'], 16)
    if height <= 0:
        raise ValueError('Invalid height')
    return dict(network='test', genesis=genesis, height=height, hash=block,
                checkedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))


if __name__ == '__main__':
    print(json.dumps(checkpoint(), indent=2))
