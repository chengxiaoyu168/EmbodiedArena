import unittest as u
from types import SimpleNamespace
import numpy as np
from sim.miners import Policy, marginal_reward
from sim.proof import audit, challenge, commit, receipts, reveal, winner
from sim.env import sample_envs, rollout, episode_score
from sim.redteam import verify, solves
from sim.settlement import resolve, allocate
from sim.protocol import yuma

A = np.array([1.846255,2.376964,.071281,.182357,1.667605,1.014234])
B = np.array([1.775222,3.364293,.085238,.179356,1.77363,.944204])


class Arena(u.TestCase):
    def test_commit(self):
        p=Policy(A.copy(),{"x":B.copy()})
        h=commit(p,"crossing",2,0,"salt")
        reveal(h,p,"crossing",2,0,"salt")
        for rnd,salt in [(1,"salt"),(2,"new")]:
            with self.assertRaises(ValueError):
                reveal(h,p,"crossing",rnd,0,salt)
        for x in [p.theta,p.table["x"]]:
            x[0]+=1e-9
            with self.assertRaises(ValueError):
                reveal(h,p,"crossing",2,0,"salt")
            x[0]-=1e-9
        self.assertNotEqual(challenge("tote",1),challenge("tote",1))
        self.assertEqual(challenge("tote",1,7),challenge("tote",1,7))

    def test_blind(self):
        seeds=list(range(64))
        r=rollout(sample_envs(seeds,"sim","crossing"),A)
        hashes=receipts(seeds,episode_score(r)[None,:])
        def check(x):
            return audit([Policy(A)],seeds,x,"crossing",True,.1,3)
        report=check(hashes)
        self.assertTrue(report["ok"])
        self.assertFalse(check([])["ok"])
        self.assertFalse(check(["bad"]*64)["ok"])
        hashes[report["indices"][0]]="bad"
        self.assertFalse(check(hashes)["ok"])

    def test_repeat(self):
        env=sample_envs(list(range(200)),"sim","crossing")
        valid=np.where(~solves(env,A)&solves(env,B))[0]
        self.assertGreater(len(valid),0)
        entry=dict(seed=int(valid[0]),witness=B)
        seen=set()
        def run():
            return verify({0:[entry,entry]},A,"crossing",seen)
        self.assertEqual(run()[1][0],1)
        self.assertEqual(run()[1][0],0)

    def test_no_winner(self):
        self.assertIsNone(winner(np.zeros((3,2))))
        self.assertEqual(winner(np.array([[2,1],[1,2]])),1)
        self.assertEqual(winner(np.ones((2,2))),0)
        self.assertFalse(yuma(np.ones((2,3)),np.zeros(2))[0].any())

    def test_duplicates(self):
        s=np.array([[1,0,1],[0,1,1]],bool)
        a=marginal_reward(['a','b'],s)
        b=marginal_reward(['a','b','b'],s[[0,1,1]])
        self.assertEqual(a.sum(),b.sum())

    def test_gates(self):
        spec=SimpleNamespace(bounty_usd=12000,sla_success=.7,sla_collision=.15)
        info=dict(winner='a', acceptance=dict(passed=True),
                  miners=[dict(name='a',real_passed=True,weight=1,version='v')],
                  validators=[dict(name=str(i),dividend=w) for i,w in enumerate([1,1,5])])
        row=dict(version="v",n=30,real3d=dict(success=.8,collision=.2,timeout=0,dropped=0))
        self.assertEqual(resolve(info,spec,{})["status"],"pending")
        self.assertEqual(resolve(info,spec,{'a':row})['refund'],12000)
        row['real3d'].update(success=.9,collision=.1)
        s=resolve(info,spec,{'a':row})
        self.assertEqual(sum(round(100*x) for x in s['validators'].values()),180000)
        self.assertEqual(s["miners"]["a"]+s["protocol"]+s["insurance"],10200)
        row["version"]="changed"
        self.assertFalse(resolve(info,spec,{'a':row})['released'])
        info["winner"]=None
        self.assertEqual(resolve(info,spec,{})["refund"],12000)
        self.assertEqual(allocate(1,[1,1]),[1,0])
