"""All chain objects are fixtures. No real wallet, RPC, or extrinsics."""
from pathlib import Path
from types import SimpleNamespace as Obj
import json
import tempfile
import unittest
from unittest.mock import patch

import connect
from nodes import HERE, roundtrip, verify_receipt


class NodesTest(unittest.TestCase):
    def setUp(self):
        self.sub = Obj(netuid=44, owner_hotkey='owner', owner_coldkey='cold', network_registered_at=400)
        self.graph = Obj(netuid=44, block=450, hotkeys=['m','v'], coldkeys=['cold','cold'],
                         uids=[0,7], validator_permit=[False,False])
        self.roles = dict(miner='m', validator='v')
        self.block = json.loads((HERE/'checkpoint.json').read_text())

    def test_unlock_once_before_serving(self):
        from nodes import unlock_miner, ephemeral
        class Locked:
            count = 0
            coldkeypub = ephemeral()
            @property
            def hotkey(self):
                self.count += 1
                if self.count > 1:
                    raise AssertionError('Repeated password prompt')
                return ephemeral()
        source = Locked()
        cached = unlock_miner(source)
        sig = cached.hotkey.sign(b'challenge')
        self.assertTrue(cached.hotkey.verify(b'challenge', sig))
        self.assertEqual(source.count, 1)
        self.assertIs(cached.coldkeypub, source.coldkeypub)

    def test_two_processes(self):
        data = roundtrip(self.block)
        verify_receipt(data)
        self.assertEqual(data['result']['score'], 118286)
        self.assertFalse(data['weights_submitted'])
        data['context']['netuid'] = 44
        with self.assertRaises(ValueError):
            verify_receipt(data)

    def test_network(self):
        with self.assertRaises(ValueError):
            connect.final_block(Obj(substrate=Obj(get_block_hash=lambda _: 'other')))

    def test_discovery(self):
        s = Obj(subnet=lambda *a,**kw:self.sub, all_subnets=lambda **kw:[self.sub,self.sub])
        with self.assertRaises(ValueError):
            connect.discover(s,self.block,'other',44)
        with self.assertRaises(ValueError):
            connect.discover(s,self.block,'cold',None)

    def test_identity(self):
        data = connect.binding(self.graph,self.sub,'cold',self.roles)
        self.assertEqual(data['miner_uid'],0)
        self.assertFalse(data['validator_permit'])
        with self.assertRaises(ValueError):
            connect.binding(self.graph,self.sub,'cold',dict(miner='m', validator='m'))
        self.graph.coldkeys[1] = 'other'
        with self.assertRaises(ValueError):
            connect.binding(self.graph,self.sub,'cold',self.roles)

    def test_join_only_missing(self):
        addresses = {'arena-owner':'owner', 'arena-miner':'m','arena-validator':'v'}
        cold = connect.bt.Keypair.create_from_seed('ab'*32).ss58_address
        self.sub.owner_coldkey = cold
        self.graph.coldkeys = [cold,cold]
        local = Obj(hotkey_file=Obj(exists_on_device=lambda:True),
                    coldkeypub=Obj(ss58_address=cold),hotkey='fixture')
        self.graph.hotkeys = ['m']
        def register(role, netuid):
            self.assertEqual((role, netuid), ('validator',44))
            self.graph.hotkeys.append('v')
        with (tempfile.TemporaryDirectory() as tmp, patch.object(connect,'OUT',Path(tmp)),
              patch('sys.argv',['connect','--run','--register','--netuid','44']),
              patch.object(connect,'public',side_effect=addresses.get),
              patch.object(connect,'wallet',return_value=local),
              patch.object(connect,'final_block',return_value={'height':450}),
              patch.object(connect.bt,'Subtensor') as chain,
              patch.object(connect,'register',side_effect=register) as reg,
              patch.object(connect.time,'sleep'),
              patch.object(connect,'roundtrip',return_value={'context':{'nonce':'fixture'}})):
            s = chain.return_value.__enter__.return_value
            s.subnet.return_value = self.sub
            s.metagraph.return_value = self.graph
            self.assertEqual(connect.main(),0)
            self.assertEqual(connect.main(),0)
            reg.assert_called_once_with('validator',44)

    def test_confirmation(self):
        with patch('sys.stdin.isatty',return_value=True),patch('subprocess.run') as run:
            connect.register('miner',44)
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[cmd.index('--network')+1],'test')
            self.assertIn('--prompt',cmd)
            self.assertNotIn('--yes',cmd)


if __name__ == '__main__':
    unittest.main()
