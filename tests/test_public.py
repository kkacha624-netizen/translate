import unittest
from translate.public_eval import first_pair, paired


class Public(unittest.TestCase):
    def test_alignment(self):
        self.assertEqual(first_pair("Title\n\nIt is 1.5. More.", "題\n\n1.5です。次です。"),("It is 1.5.","1.5です。"))
        self.assertIsNone(first_pair("Title\n\nTwo. Sentences.", "題\n\n一文。"))

    def test_pairing(self):
        self.assertEqual(paired([1,2,3],[1,2,3],[1,2,3],[2,8,5],[4,7,5]),[1,1,1,1])
        for ids in ([],[1],[2,1],[1,1]):
            with self.assertRaises(ValueError):
                paired([1,2],ids,[1,2],[1,2],[2,3])
        with self.assertRaises(ValueError):
            paired([],[],[],[],[])
