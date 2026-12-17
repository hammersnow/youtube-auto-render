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
        for a,b in zip(p['beats'],p['beats'][1:]):
            self.assertEqual(a['to'],b['from'])
        self.assertNotEqual(camera_pose(p,4),camera_pose(p,6))
        self.assertEqual(camera_pose(p,6),camera_pose(p,7.9))
        self.assertNotEqual(camera_pose(p,8),camera_pose(p,9.5))
        self.assertEqual(camera_pose(p,9.5),camera_pose(p,13))
        self.assertEqual(camera_pose(p,13),camera_pose(p,20.9))
        self.assertEqual(camera_pose(p,22.7),camera_pose(p,23.9))
        self.assertEqual(camera_pose(p,0),camera_pose(p,23.9))
    def test_in_place_cutaway(self):
        d=json.loads((ROOT/'egi_preview/premium_scenes/microwave_door_mesh.json').read_text())
        obj={o['name']:o for o in d['objects']}
        wires=[o for o in obj.values() if o['name'].startswith('Fine door screen')]
        self.assertEqual(len(wires),57)
        self.assertTrue(all('visible' not in o for o in wires))
        self.assertFalse(any(n.startswith(('Macro grid','Macro backing','Screen edge section')) for n in obj))
        housing=obj['Oven rear housing']
        self.assertNotIn('visible',housing)
        self.assertEqual(housing['opacity'][0],[0,1])
        self.assertEqual(housing['opacity'][-1],[24,1])
        self.assertLess(min(v for t,v in housing['opacity']),.5)
        incident=obj['In-place incident microwave']['points']
        reflected=obj['In-place reflected microwave']['points']
        self.assertEqual(incident[-1],reflected[0])
        light=obj['In-place transmitted visible light']['points']
        self.assertLess(light[0][2],.18)
        self.assertGreater(light[-1][2],.18)
        for point in light:
            if abs(point[2]-.18)<=.04:
                for w in wires:
                    axis=0 if 'vertical' in w['name'] else 1
                    self.assertGreater(abs(point[axis]-w['loc'][axis]),w['dim'][axis]/2+.012)
    def test_bad_camera_plan(self):
        d=json.loads((ROOT/'egi_preview/premium_scenes/microwave_door_mesh.json').read_text())
        bad=copy.deepcopy(d);bad['camera']['beats'][0]['move']=4
        with self.assertRaises(ValueError):validate_scene(bad)
        bad=copy.deepcopy(d);bad['camera']['beats'][3]['to'][1]=[0,20,0]
        bad['camera']['beats'][3]['from'][1]=[0,20,0]
        with self.assertRaises(ValueError):validate_scene(bad)
        bad=copy.deepcopy(d);next(o for o in bad['objects'] if 'opacity' in o)['opacity']=[[0,1],[24,1.5]]
        with self.assertRaises(ValueError):validate_scene(bad)
    def test_backlog(self):
        es=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
        st={e['id']:{'ready':True,'attempts':1} for e in es}
        self.assertEqual(choose(es,{},date(2026,12,8),st),(None,'PREVIEW_BACKLOG_FULL'))
if __name__=='__main__':unittest.main()
