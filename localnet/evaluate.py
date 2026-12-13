"""Only public Substrate development identities. No remote provider or real wallet."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'testnet'))
from nodes import roundtrip, verify_receipt, bt

if __name__ == '__main__':
    config = json.loads(sys.stdin.read())
    assert config['block']['network'] == 'chopsticks-local'
    key = bt.Keypair.create_from_uri('//Dave')
    for node, identity in zip(config['bindings'], ['Charlie', 'Eve'], strict=True):
        if node['miner'] != bt.Keypair.create_from_uri('//'+identity).ss58_address:
            raise ValueError('Wrong local miner')
        proof = roundtrip(config['block'], node, key, identity, 'local-dev')
        verify_receipt(proof)
        print(json.dumps(proof), flush=True)
