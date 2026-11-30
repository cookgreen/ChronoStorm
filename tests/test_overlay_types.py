import unittest
from parsers.ini_parser import IniParser
from parsers.overlay_types import overlay_ids, overlay_identifier


class OverlayIndexTests(unittest.TestCase):
    def test_ini_order_not_numeric_key(self):
        rules=IniParser(data='[OverlayTypes]\n1=GASAND\n3=GAWALL\n42=TRACKS01\ncustom=TIB01\n')
        ids=overlay_ids(rules)
        self.assertEqual(ids,('GASAND','GAWALL','TRACKS01','TIB01'))
        self.assertEqual(overlay_identifier(ids,0),'GASAND')
        self.assertEqual(overlay_identifier(ids,2),'TRACKS01')
        self.assertEqual(overlay_identifier(ids,3),'TIB01')

    def test_retail_gap_shifts_later_indices(self):
        # Stock list omits keys 40 and 41. Low bridge 01 is internal 74.
        lines=[f'{i}=TYPE{i}' for i in range(1,77) if i not in (40,41)]
        lines+=['77=LOBRDG01','78=LOBRDG02','79=LOBRDG03']
        ids=overlay_ids(IniParser(data='[OverlayTypes]\n'+'\n'.join(lines)))
        self.assertEqual(overlay_identifier(ids,74),'LOBRDG01')
        self.assertEqual(overlay_identifier(ids,75),'LOBRDG02')
        self.assertEqual(overlay_identifier(ids,76),'LOBRDG03')

    def test_invalid_and_empty_marker(self):
        ids=tuple(str(i) for i in range(256))
        for index in (-1,255,256):
            self.assertIsNone(overlay_identifier(ids,index))
        self.assertIsNone(overlay_identifier(('A',),1))


if __name__=='__main__': unittest.main()
