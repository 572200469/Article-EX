import unittest
from .audit import chooser, titlekey, author_proof, signals, metadata

class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.raw=dict(title='Nine Sloughs: Profiling the Climate History of the Yuan and Ming Dynasties, 1260–1644',
                      authors='Timothy Brook',year='2017',journal='Journal of Chinese History',doi='10.1017/jch.2016.25',url='')
        self.article=dict(**self.raw)
        self.article.update(title=self.raw['title'].upper()+'†',year='2016',volume_year='2017',
                            kind='journal-article',source='publisher')
        self.erratum=dict(self.article,title=self.raw['title']+' – ERRATUM',doi='10.1017/jch.2017.12')
    def test_original_wins_without_collapsing_erratum(self):
        c,reason=chooser(self.raw,[self.erratum,self.article])
        self.assertEqual(c['doi'],self.article['doi'])
        self.assertEqual(reason,'unique')
        self.assertTrue(signals(self.raw,c)['year_agrees'])
        self.assertNotIn('year_error',metadata(self.raw,c,[],{})[0])
    def test_doi_alone_is_insufficient(self):
        self.assertIsNone(chooser(dict(self.raw,title='An unrelated article about elections'),[self.article])[0])
    def test_competing_exact_works_are_pending(self):
        other=dict(self.article,doi='10.1017/test.7')
        self.assertEqual(chooser(dict(self.raw,doi=''),[other,self.article]),(None,'competing'))
    def test_unicode_and_inverted_author(self):
        self.assertEqual(titlekey('Ｆｏｏ—Ｂａｒ†'),titlekey('foo-bar'))
        self.assertTrue(author_proof(['Brook, Timothy'],['Timothy Brook']))
        self.assertFalse(author_proof(['Brian Cook'],['Timothy Brook']))

if __name__=='__main__':
    unittest.main()
