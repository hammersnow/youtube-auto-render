import copy,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from egi_scene_schema import validate_scene
from egi_production_queue import validate,choose
from datetime import date
class SceneTests(unittest.TestCase):
    def setUp(self):self.d=json.loads((ROOT/'egi_preview/premium_scenes/ball_check_valve.json').read_text())
    def test_real_data(self):
        entries=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
        self.assertGreaterEqual(len(entries),4)
        for e in entries:
            if e.get('scene_type')=='declarative':self.assertIsNotNone(validate_scene(json.loads((ROOT/'egi_preview/premium_scenes'/f"{e['slug']}.json").read_text())))
    def reject(self,fn):
        d=copy.deepcopy(self.d);fn(d)
        with self.assertRaises(ValueError):validate_scene(d)
    def test_no_code(self):self.reject(lambda d:d['objects'][0].update({'script':'bad'}))
    def test_duplicate(self):self.reject(lambda d:d['objects'].append(d['objects'][0]))
    def test_bad_geometry(self):self.reject(lambda d:d['objects'][0].update({'dim':[-1,1,1]}))
    def test_bad_label(self):self.reject(lambda d:d['anchors'][0].append(['extra',[0,0,0]]))
    def test_backlog(self):
        es=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
        st={e['id']:{'ready':True,'attempts':1} for e in es}
        self.assertEqual(choose(es,{},date(2026,12,8),st),(None,'PREVIEW_BACKLOG_FULL'))
if __name__=='__main__':unittest.main()
