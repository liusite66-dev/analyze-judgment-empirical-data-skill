import json,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]; RUN=ROOT/'scripts/run_pipeline.py'; FIX=ROOT/'tests/fixtures'
class Tests(unittest.TestCase):
 def run_cmd(self,*args,ok=True):
  r=subprocess.run([sys.executable,str(RUN),*map(str,args)],text=True,capture_output=True)
  if ok and r.returncode:self.fail(r.stderr)
  return r
 def test_end_to_end_index_chunks_and_reports(self):
  with tempfile.TemporaryDirectory() as d:
   d=Path(d); corpus=d/'corpus'; corpus.mkdir()
   for n in ['一审.txt','二审.txt']:(corpus/n).write_bytes((FIX/n).read_bytes())
   (corpus/'重复.txt').write_bytes((FIX/'一审.txt').read_bytes())
   bundle=Path(self.run_cmd('prepare','--input',corpus,'--research-json',FIX/'research.json','--workspace',d/'w','--processing-environment','local').stdout.strip())
   index=json.loads((d/'w/corpus-index.json').read_text()); self.assertEqual(len(index['documents']),3); self.assertEqual(sum(x['status']=='重复' for x in index['documents']),1); self.assertTrue(all(Path(x['markdown_path']).exists() for x in index['documents']))
   analysis=json.loads((FIX/'analysis.json').read_text()); analysis['thematic_codes'][1]['value']='未提及'; a=d/'analysis.json'; a.write_text(json.dumps(analysis,ensure_ascii=False))
   result=json.loads(self.run_cmd('report','--corpus-bundle',bundle,'--analysis-json',a,'--output-dir',d/'out','--cleanup').stdout)
   self.assertTrue(Path(result['html']).exists()); self.assertNotIn('https://cdn',Path(result['html']).read_text())
   book=load_workbook(result['xlsx'],data_only=True); stats={r[0]:r[1] for r in book['统计汇总'].iter_rows(min_row=2,values_only=True)}; self.assertEqual(stats['文书数'],2); self.assertEqual(stats['独立纠纷数'],1); self.assertEqual(book['请求事项']['I2'].value,0.8); self.assertEqual(book['重复与排除样本'].max_row,2); book.close()
 def test_cloud_confirmation_precedes_workspace(self):
  with tempfile.TemporaryDirectory() as d:
   r=self.run_cmd('prepare','--input',FIX/'一审.txt','--research-json',FIX/'research.json','--workspace',Path(d)/'w','--processing-environment','cloud',ok=False); self.assertEqual(r.returncode,2); self.assertFalse((Path(d)/'w').exists())
 def test_zip_traversal_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   d=Path(d); z=d/'bad.zip'
   with zipfile.ZipFile(z,'w') as f:f.writestr('../escape.txt','判决书')
   r=self.run_cmd('prepare','--input',z,'--research-json',FIX/'research.json','--workspace',d/'w','--processing-environment','local',ok=False); self.assertEqual(r.returncode,2); self.assertIn('路径穿越',r.stderr)
if __name__=='__main__':unittest.main()
