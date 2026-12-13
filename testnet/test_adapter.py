import json
import unittest
from adapter import Policy, Validator, HERE, encode


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.proof = json.loads((HERE / 'receipt.json').read_text())
        self.block = json.loads((HERE / 'checkpoint.json').read_text())
        self.validator = Validator(self.block, self.proof['answer']['address'])
        self.reply = Policy(challenge=encode(self.proof['challenge']),
                            answer=encode(self.proof['answer']), signature=self.proof['signature'])

    def test_replay(self):
        self.assertEqual(self.validator.score(self.reply), self.proof['result'])
        with self.assertRaises(ValueError):
            self.validator.score(self.reply)

    def test_policy(self):
        self.reply.answer = self.reply.answer.replace('[4,', '[5,')
        with self.assertRaises(ValueError):
            self.validator.score(self.reply)

    def test_block(self):
        self.reply.challenge += ' '
        with self.assertRaises(ValueError):
            self.validator.score(self.reply)

    def test_genesis(self):
        with self.assertRaises(ValueError):
            Validator(dict(self.block, genesis='0x00'), self.proof['answer']['address'])

    def test_signature(self):
        self.reply.signature = '00' * 64
        with self.assertRaises(ValueError):
            self.validator.score(self.reply)


if __name__ == '__main__':
    unittest.main()
