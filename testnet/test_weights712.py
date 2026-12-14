import unittest
from unittest.mock import MagicMock,patch
from types import SimpleNamespace as Obj
import weights712 as w

class WeightsTest(unittest.TestCase):
    @patch('weights712.atomic')
    def test_gate(self,save):
        s=MagicMock()
        s.subnet.return_value=Obj(netuid=712,owner_coldkey='c',owner_hotkey='o',
            network_registered_at=8653557,subnet_name='EmbodiedArena')
        g=Obj(netuid=712,block=10,hotkeys=['o','m','v'],coldkeys=['c']*3,
              uids=[0,1,2],validator_permit=[True,False,False])
        s.metagraph.return_value=g
        hp=Obj(min_allowed_weights=1,max_weight_limit=65535,weights_rate_limit=100,
               commit_reveal_weights_enabled=True,subnet_is_active=False)
        s.get_subnet_hyperparameters.return_value=hp
        def gate():
            return w.check(s,{'height':10},'c',dict(miner='m',validator='v'),'o')[1]
        self.assertIn('permit',gate())
        g.validator_permit[2]=True
        self.assertIn('active',gate())
        hp.subnet_is_active=True
        s.blocks_since_last_update.return_value=100
        self.assertIn('rate',gate())
        s.blocks_since_last_update.return_value=101
        self.assertIsNone(gate())
        s.weights.return_value=[(2,[(1,65535)])]
        self.assertEqual(gate(),'Existing weights match')
        s.weights.return_value=[(2,[(0,65535)])]
        self.assertIn('no overwrite',gate())
        s.set_weights.assert_not_called()

    @patch('weights712.atomic')
    def test_owner_only_for_explicit_712(self,save):
        s=MagicMock()
        s.subnet.return_value=Obj(netuid=712,owner_coldkey='c',owner_hotkey='o',
            network_registered_at=8653557,subnet_name='EmbodiedArena')
        g=Obj(netuid=712,block=10,hotkeys=['o','m','v'],coldkeys=['c']*3,
              uids=[0,1,2],validator_permit=[True,False,False])
        s.metagraph.return_value=g
        s.get_subnet_hyperparameters.return_value=Obj(min_allowed_weights=1,max_weight_limit=65535,
            weights_rate_limit=100,commit_reveal_weights_enabled=True,subnet_is_active=True)
        s.blocks_since_last_update.return_value=101
        args=(s,{'height':10},'c',dict(miner='m',validator='o'),'o')
        with self.assertRaises(ValueError):
            w.check(*args)
        state,reason=w.check(*args,owner_mode=True)
        self.assertIsNone(reason)
        self.assertEqual(state['validator_uid'],0)
        g.validator_permit[0]=False
        self.assertIn('permit',w.check(*args,owner_mode=True)[1])
        g.uids=[2,1,0]
        with self.assertRaises(ValueError):
            w.check(*args,owner_mode=True)
        s.set_weights.assert_not_called()
