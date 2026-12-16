import copy,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from egi_scene_schema import validate_scene,camera_pose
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
    def test_camera_plan(self):
        d=json.loads((ROOT/'egi_preview/premium_scenes/microwave_door_mesh.json').read_text())
        self.assertEqual(d['style'],'comic-v1')
        validate_scene(d)
        p=d['camera']
        self.assertNotEqual(camera_pose(p,0)[1],camera_pose(p,2)[1])
        self.assertNotEqual(camera_pose(p,4)[0],camera_pose(p,6)[0])
        self.assertEqual(camera_pose(p,2),camera_pose(p,3.9))
        self.assertEqual(camera_pose(p,6),camera_pose(p,7.9))
        self.assertEqual(camera_pose(p,8),camera_pose(p,13))
        self.assertEqual(camera_pose(p,13),camera_pose(p,20.9))
        self.assertNotEqual(camera_pose(p,20.9)[1],camera_pose(p,21)[1])
        self.assertEqual(camera_pose(p,21),camera_pose(p,23.9))
    def test_bad_camera_plan(self):
        d=json.loads((ROOT/'egi_preview/premium_scenes/microwave_door_mesh.json').read_text())
        bad=copy.deepcopy(d);bad['camera']['beats'][0]['move']=4
        with self.assertRaises(ValueError):validate_scene(bad)
        bad=copy.deepcopy(d);bad['camera']['beats'][2]['to'][1]=[0,20,0]
        bad['camera']['beats'][2]['from'][1]=[0,20,0]
        with self.assertRaises(ValueError):validate_scene(bad)
    def test_backlog(self):
        es=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
        st={e['id']:{'ready':True,'attempts':1} for e in es}
        self.assertEqual(choose(es,{},date(2026,12,8),st),(None,'PREVIEW_BACKLOG_FULL'))
if __name__=='__main__':unittest.main()
