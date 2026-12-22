import unittest,json
from unittest.mock import patch
from io import BytesIO
from app import select
from research import fit,rank
from audit import audit

class Tests(unittest.TestCase):
    d={'a':('a.md',1,'Sen lưu bản sao lưu 30 ngày'),'b':('b.md',2,'Sen hỗ trợ CSV')}
    def test_train(self):
        q='Sen giữ backup bao lâu'
        self.assertFalse(rank(q,self.d,{}))
        w=fit(self.d,[dict(question=q,source='a.md',quote='30 ngày')])
        self.assertEqual(rank(q,self.d,w),['a'])
        self.assertFalse(rank('Sen doanh thu',self.d,w))
    def test_invalid(self):
        for ids in [[0],[2],[True],['a'],[]]:
            self.assertNotIn('30 ngày',audit(ids,['a'],self.d,self.d))
    def test_change(self):
        self.assertIn('thay đổi',audit([1],['a'],self.d,{}))
    def test_numbers(self):
        d=dict(self.d,b=('b.md',1,'Sen lưu bản sao lưu 60 ngày'))
        self.assertIn('đối chiếu',audit([1],rank('Sen lưu bao lâu',d,{}),d,d))
    def test_numbers_ignore_passages_without_digits(self):
        d=dict(self.d,b=('b.md',1,'Sen lưu bản sao lưu theo chính sách nội bộ'))
        hits=rank('Sen lưu bản sao lưu',d,{})
        self.assertEqual(len(hits),2)
        self.assertNotIn('đối chiếu',audit([1],hits,d,d))
    def test_unknown_word_refuses(self):
        # "giá" appears in no source, so the question is out of scope even though
        # "Sen" and "lưu" match.
        self.assertFalse(rank('Giá gói lưu trữ Sen',self.d,{}))
    def test_number_in_question_must_match_source(self):
        d={'a':('a.md',1,'YSZ thiêu kết ở nhiệt độ cao hơn 1000 °C')}
        self.assertEqual(rank('YSZ thiêu kết ở nhiệt độ 1000 °C',d,{}),['a'])
        self.assertFalse(rank('YSZ thiêu kết ở nhiệt độ 2000 °C',d,{}))
    def test_training_cannot_hide_conflict(self):
        d=dict(self.d,b=('b.md',1,'Sen lưu bản sao lưu 60 ngày'))
        w=fit(d,[dict(question='Sen giữ backup bao lâu',source='a.md',quote='30 ngày')]*3)
        self.assertIn('đối chiếu',audit([1],rank('Sen lưu bản sao lưu bao lâu',d,w),d,d))
    def test_clean_html(self):
        from web_research import clean_html
        html='<p>Một\n  hai</p><script>alert(1)</script><STYLE>x{}</STYLE >ba &amp; bốn'
        self.assertEqual(clean_html(html),'Một hai ba & bốn')
    @patch('urllib.request.build_opener')
    def test_mock(self,opener):
        opener.return_value.open.return_value=BytesIO(json.dumps({'message':{'content':'{"ids":[1],"answer":"999"}'}}).encode())
        ids=select('Sen lưu bao lâu',['a'],self.d,'mock')
        self.assertEqual(audit(ids,['a'],self.d,self.d),'[a.md:1] Sen lưu bản sao lưu 30 ngày')
    def test_missing(self):
        with self.assertRaises(ValueError):
            fit(self.d,[dict(question='Sen',source='a.md',quote='999')])
