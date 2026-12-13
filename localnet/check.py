"""Check saved local results. Does not assert consensus or independently prove chain state."""
from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'testnet'))
from nodes import verify_receipt


def check(d):
    if d['mode'] != 'Chopsticks local only' or d['spec'] != 501:
        raise ValueError('Expected Subtensor 501 local receipt')
    if len(d['proofs']) != 2 or len(set(d['ids'])) != 2:
        raise ValueError('Two miners required')
    a,b = d['proofs']
    for i,p in enumerate(d['proofs']):
        verify_receipt(p)
        c = p['context']
        if (c['block']['network']!='chopsticks-local' or c['block'] != a['context']['block']
                or c['miner_uid'] != d['ids'][i] or c['validator_uid'] != d['validator']
                or c['netuid']!=d['netuid'] or c['validator']!=d['ledger'][-1]['signer']
                or not c['validator_permit'] or len(p['result']['trials']) != 24):
            raise ValueError('Identity, trial count or block mismatch')
    scores=[p['result']['score'] for p in d['proofs']]
    weights=[int(max(0,x)*65535/max(scores)+.5) for x in scores]
    if scores != d['scores'] or weights != d['weights'] or d['actual'] != [list(x) for x in zip(d['ids'],weights)]:
        raise ValueError('Score or weight mismatch')
    last=d['ledger'][-1]
    if last['call']!='setWeights' or not {'WeightsSet','ExtrinsicSuccess'}.issubset(last['events']):
        raise ValueError('Missing recorded weight event')
    print('Verified 2 signed evaluations, 48 simulations and recorded weights', d['actual'])


if __name__ == '__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'receipt.json'
    check(json.loads(path.read_text()))
