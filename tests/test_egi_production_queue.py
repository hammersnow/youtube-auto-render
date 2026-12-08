import datetime,json,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from egi_production_queue import choose,validate,names,ROOT
class QueueTests(unittest.TestCase):
    def setUp(self):
        self.e=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
        self.d=datetime.date(2026,12,8)
        self.s={x['id']:{'ready':False,'attempts':0} for x in self.e}
    def pick(self,c=None):return choose(self.e,c or {},self.d,self.s)
    def test_first(self):self.assertEqual(self.pick()[0],self.e[0])
    def test_ready_skip(self):
        self.s[self.e[0]['id']]['ready']=True;self.assertEqual(self.pick()[0],self.e[1])
    def test_published_skip(self):self.assertEqual(self.pick({'2026-11-01':[{'id':self.e[0]['id']} ]})[0],self.e[1])
    def test_retry_limit(self):
        self.s[self.e[0]['id']]['attempts']=2;self.assertEqual(self.pick()[0],self.e[1])
    def test_buffer(self):
        c={(self.d+datetime.timedelta(days=i)).isoformat():[{'id':str(i)}] for i in range(1,5)}
        self.assertEqual(self.pick(c),(None,'APPROVED_BUFFER_FULL'))
    def test_empty(self):
        for s in self.s.values():s['ready']=True
        self.assertEqual(self.pick(),(None,'QUEUE_EMPTY_OR_RETRY_LIMIT'))
    def test_names(self):self.assertNotEqual(names(self.e[0]),names(self.e[1]))
    def test_duplicate(self):
        with self.assertRaises(ValueError):validate([self.e[0],self.e[0]])
if __name__=='__main__':unittest.main()
