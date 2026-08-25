#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import argparse, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from xml.etree import ElementTree as ET

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SUPPORTED={'.docx','.pdf','.txt','.md','.png','.jpg','.jpeg','.tif','.tiff','.bmp'}
ARCHIVE={'.zip'}; FORBIDDEN={'.exe','.dll','.dylib','.sh','.bat','.cmd','.js','.jar','.py'}
W='http:'+'//schemas.openxmlformats.org/wordprocessingml/2006/main'; MARKER='.judgment-corpus-workspace'; SCHEMA='judgment-empirical/v1'
SECTIONS=['诉讼请求','原告诉称','被告辩称','本院查明','本院认为','裁判结果','判决如下','裁定如下']
MAX_FILES=2000; MAX_FILE=100*1024*1024; MAX_TOTAL=1024*1024*1024; MAX_RATIO=100

class PipelineError(RuntimeError): pass
def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def reliable(s): return len(re.sub(r'\s+','',s or ''))>=20 and '�' not in s
def safe_workspace(path):
 path=Path(path).resolve()
 if path.exists() and any(path.iterdir()): raise PipelineError('工作目录必须不存在或为空')
 path.mkdir(parents=True,mode=0o700); os.chmod(path,0o700); (path/MARKER).write_text('temporary\n'); return path
def cleanup(path):
 path=Path(path).resolve()
 if not (path/MARKER).is_file() or path in {Path('/').resolve(),Path.home().resolve()} or len(path.parts)<4: raise PipelineError('拒绝清理未标记或过于宽泛的目录')
 shutil.rmtree(path)
def safe_extract(archive,dest):
 total=0; outputs=[]
 with zipfile.ZipFile(archive) as z:
  if len(z.infolist())>MAX_FILES: raise PipelineError('ZIP文件数量超过安全上限')
  for info in z.infolist():
   rel=Path(info.filename)
   if info.is_dir(): continue
   if rel.is_absolute() or '..' in rel.parts: raise PipelineError('ZIP包含路径穿越条目')
   if rel.suffix.lower() in ARCHIVE: raise PipelineError('不支持嵌套压缩包')
   if rel.suffix.lower() in FORBIDDEN: raise PipelineError('ZIP包含可执行或脚本文件')
   if info.file_size>MAX_FILE or (info.compress_size and info.file_size/info.compress_size>MAX_RATIO): raise PipelineError('ZIP包含超大文件或异常压缩比')
   total+=info.file_size
   if total>MAX_TOTAL: raise PipelineError('ZIP解压总量超过安全上限')
   target=(dest/rel).resolve()
   if dest.resolve() not in target.parents: raise PipelineError('ZIP目标路径越界')
   target.parent.mkdir(parents=True,exist_ok=True)
   with z.open(info) as src,target.open('wb') as out: shutil.copyfileobj(src,out)
   outputs.append(target)
 return outputs
def collect(inputs,workspace):
 files=[]; unpack=workspace/'unpacked'; unpack.mkdir()
 for raw in inputs:
  p=Path(raw).expanduser().resolve()
  if not p.exists(): raise PipelineError(f'输入不存在：{p}')
  candidates=sorted(x for x in p.rglob('*') if x.is_file()) if p.is_dir() else [p]
  for item in candidates:
   if item.suffix.lower() in ARCHIVE: files+=safe_extract(item,unpack/f'{len(files):04d}')
   elif item.suffix.lower() in SUPPORTED: files.append(item)
   elif item.suffix.lower() in FORBIDDEN: raise PipelineError(f'拒绝可执行或脚本文件：{item.name}')
 if not files: raise PipelineError('没有发现支持的裁判文书文件')
 if len(files)>MAX_FILES: raise PipelineError('文书数量超过安全上限')
 return files
def native_text(path):
 suffix=path.suffix.lower(); chunks=[]
 if suffix in {'.txt','.md'}: return path.read_text(encoding='utf-8',errors='replace'),'全文'
 if suffix=='.docx':
  with zipfile.ZipFile(path) as z:
   root=ET.fromstring(z.read('word/document.xml'))
   for i,p in enumerate(root.findall(f'.//{{{W}}}p'),1):
    s=''.join(x.text or '' for x in p.findall(f'.//{{{W}}}t')).strip()
    if s: chunks.append(f'<!-- 段落 {i} -->\n{s}')
  return '\n\n'.join(chunks),'DOCX段落'
 if suffix=='.pdf':
  try:
   from pypdf import PdfReader
   for i,page in enumerate(PdfReader(str(path)).pages,1):
    s=(page.extract_text() or '').strip()
    if s: chunks.append(f'<!-- 第 {i} 页 -->\n{s}')
  except Exception: pass
  return '\n\n'.join(chunks),'PDF页'
 return '',''
def markitdown(path):
 try:
  from markitdown import MarkItDown
  obj=MarkItDown(); method=getattr(obj,'convert_local',obj.convert); result=method(str(path)); s=getattr(result,'markdown',None) or getattr(result,'text_content',None) or ''
  return s,'MarkItDown convert_local'
 except Exception as e: return '',f'MarkItDown失败：{type(e).__name__}'
def ocr(path):
 try:
  p=subprocess.run(['tesseract',str(path),'stdout','-l','chi_sim+eng'],text=True,capture_output=True,timeout=300)
  if p.returncode==0 and reliable(p.stdout): return p.stdout,'本地Tesseract OCR（待复核）'
 except (FileNotFoundError,subprocess.SubprocessError): pass
 return '','本地OCR不可用或无可靠结果'
def convert(path):
 md,note=markitdown(path); native,locator=native_text(path)
 if reliable(native): md=native
 if not reliable(md) and path.suffix.lower() in {'.png','.jpg','.jpeg','.tif','.tiff','.bmp'}: md,note=ocr(path)
 if not reliable(md): return '',note or '无法取得可靠文本'
 return md,(note+'；'+locator).strip('；')
def metadata(md):
 case=re.search(r'[（(]\d{4}[）)]\S{1,30}?号',md)
 court=re.search(r'([\u4e00-\u9fa5]{2,30}(?:人民法院|法院))',md)
 date=re.search(r'(20\d{2})年(\d{1,2})月(\d{1,2})日',md)
 dtype=next((x for x in ['判决书','裁定书','调解书','决定书'] if x in md),'未知')
 return {'case_number_candidate':case.group(0) if case else '', 'court_candidate':court.group(1) if court else '', 'date_candidate':f'{date.group(1)}-{int(date.group(2)):02d}-{int(date.group(3)):02d}' if date else '', 'document_type_candidate':dtype}
def make_chunks(md,doc_id):
 starts=[]
 for title in SECTIONS:
  for m in re.finditer(re.escape(title),md): starts.append((m.start(),title))
 starts=sorted(set(starts)); chunks=[]
 if not starts:
  size=6000
  for i in range(0,len(md),size): chunks.append({'chunk_id':f'{doc_id}-C{len(chunks)+1:03d}','section':'连续文本','start':i,'end':min(i+size,len(md))})
 else:
  if starts[0][0]>0: starts.insert(0,(0,'文首'))
  for i,(pos,title) in enumerate(starts): chunks.append({'chunk_id':f'{doc_id}-C{i+1:03d}','section':title,'start':pos,'end':starts[i+1][0] if i+1<len(starts) else len(md)})
 return chunks
def prepare(args):
 if args.processing_environment=='cloud' and not args.privacy_confirmed: raise PipelineError('云端环境必须先取得用户明确知情确认')
 research=json.loads(Path(args.research_json).read_text(encoding='utf-8'))
 if not isinstance(research,dict) or not str(research.get('title','')).strip() or not str(research.get('question','')).strip(): raise PipelineError('research-json必须包含title和question')
 workspace=safe_workspace(args.workspace); md_dir=workspace/'markdown'; ch_dir=workspace/'chunks'; md_dir.mkdir(); ch_dir.mkdir()
 try:
  files=collect(args.input,workspace); records=[]; seen={}
  for i,path in enumerate(files,1):
   source_hash=digest(path); doc_id=f'DOC-{i:05d}'; md,note=convert(path); duplicate=seen.get(source_hash); seen.setdefault(source_hash,doc_id)
   status='重复' if duplicate else ('成功' if md else '无法读取')
   rec={'document_id':doc_id,'source_name':path.name,'source_path':str(path),'source_sha256':source_hash,'format':path.suffix.lower(),'status':status,'duplicate_of':duplicate or '','processing_note':note,'markdown_path':'','chunks_path':'','char_count':len(md),'ocr_review_required':'OCR' in note}
   if md:
    header=f'# {path.name}\n\n- 文书ID：{doc_id}\n- SHA-256：{source_hash}\n- 转换：{note}\n\n'; md_path=md_dir/f'{doc_id}.md'; md_path.write_text(header+md,encoding='utf-8'); os.chmod(md_path,0o600)
    chunk_path=ch_dir/f'{doc_id}.json'; chunk_path.write_text(json.dumps(make_chunks(md,doc_id),ensure_ascii=False,indent=2),encoding='utf-8'); os.chmod(chunk_path,0o600)
    rec.update(metadata(md)); rec['markdown_path']=str(md_path); rec['chunks_path']=str(chunk_path)
   records.append(rec)
  index={'schema':SCHEMA,'research':research,'documents':records,'reading_policy':'先索引，后切片；不得默认加载全部Markdown'}
  index_path=workspace/'corpus-index.json'; index_path.write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
  bundle={'schema':SCHEMA,'created_at':datetime.now().astimezone().isoformat(timespec='seconds'),'research':research,'index_path':str(index_path),'documents':records}
  out=workspace/'corpus-bundle.json'; out.write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8'); print(out)
 except Exception: cleanup(workspace); raise
def rows(data,key):
 v=data.get(key,[])
 if not isinstance(v,list) or any(not isinstance(x,dict) for x in v): raise PipelineError(f'{key}必须是对象数组')
 return v
TABLES={
'裁判文书底表':['document_id','case_group_id','case_name','case_number','document_type','judgment_date','court','court_level','province','city','cause','trial_level','procedure','requested_amount','recognized_amount','awarded_amount','currency','outcome','facts_summary','evidence_summary','reasoning_summary','legal_basis','source_file','source_locator','confidence','review_status'],
'当事人':['document_id','party_id','role','name_or_code','party_type','source_locator'],
'请求事项':['claim_id','document_id','claimant','claim_type','requested_amount','awarded_amount','currency','result','support_rate','reason','source_locator'],
'争议焦点':['document_id','issue_id','issue','court_view','source_locator'],
'案件关联':['document_id','case_group_id','linked_document_ids','basis','confidence','review_status'],
'专题编码':['document_id','variable','value','reason','excerpt','source_locator','confidence','user_confirmed','review_status'],
'待复核':['item_id','document_id','field','candidate','reason','source_locator'],
'重复与排除样本':['document_id','source_file','type','reason','duplicate_of'],
}
KEYS={'裁判文书底表':'documents','当事人':'parties','请求事项':'claims','争议焦点':'issues','案件关联':'case_links','专题编码':'thematic_codes','待复核':'review_items','重复与排除样本':'excluded'}
def num(v):
 try:return float(v) if v not in (None,'') else None
 except:return None
def validate(data,bundle):
 if not isinstance(data,dict): raise PipelineError('analysis-json根节点必须是对象')
 valid_ids={x['document_id'] for x in bundle['documents']}; out={k:rows(data,k) for k in KEYS.values()}
 if not isinstance(data.get('findings',{}),dict): raise PipelineError('findings必须是对象')
 for d in out['documents']:
  if d.get('document_id') not in valid_ids: raise PipelineError('底表引用未知document_id')
  if not d.get('source_locator'): raise PipelineError('底表缺少来源定位')
 for c in out['claims']:
  if c.get('document_id') not in valid_ids: raise PipelineError('请求事项引用未知document_id')
  req,award=num(c.get('requested_amount')),num(c.get('awarded_amount'))
  expected=(award/req if req and award is not None else None)
  if expected is not None: c['support_rate']=round(expected,4)
 for c in out['thematic_codes']:
  conf=num(c.get('confidence')) or 0
  if conf<.9 and not c.get('user_confirmed'): c['review_status']='待复核'
  if c.get('value') in ('否','No',False) and '未提及' in str(c.get('reason','')): raise PipelineError('不得将未提及编码为否')
 return out,data['findings']
def stats(data):
 docs=[x for x in data['documents'] if x.get('review_status') not in {'待复核','排除'}]; groups={x.get('case_group_id') for x in docs if x.get('case_group_id')}; claims=data['claims']
 def dist(field): return Counter(str(x.get(field) or '未知') for x in docs)
 awards=[num(x.get('awarded_amount')) for x in claims]; awards=[x for x in awards if x is not None]
 summary=[('文书数',len(docs)),('独立纠纷数',len(groups)),('请求事项数',len(claims)),('待复核专题编码数',sum(x.get('review_status')=='待复核' for x in data['thematic_codes'])),('支持金额中位数',median(awards) if awards else '')]
 chart={k:dict(dist(k)) for k in ['judgment_date','court_level','province','cause','trial_level','outcome']}
 cross=Counter((str(x.get('variable')),str(x.get('value'))) for x in data['thematic_codes'] if x.get('review_status')!='待复核')
 return summary,chart,cross
def style(ws):
 for c in ws[1]: c.fill=PatternFill('solid',fgColor='1F4E78'); c.font=Font(color='FFFFFF',bold=True); c.alignment=Alignment(wrap_text=True)
 for row in ws.iter_rows(min_row=2):
  for c in row:c.alignment=Alignment(vertical='top',wrap_text=True)
 ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
 for i in range(1,ws.max_column+1): ws.column_dimensions[get_column_letter(i)].width=min(38,max(12,max(len(str(ws.cell(r,i).value or '')) for r in range(1,min(ws.max_row,100)+1))+2))
def add(book,name,cols,data):
 ws=book.create_sheet(name); ws.append(cols)
 for r in data: ws.append([json.dumps(r.get(c),ensure_ascii=False) if isinstance(r.get(c),(list,dict)) else r.get(c,'') for c in cols])
 style(ws)
def render_html(path,title,summary,chart,cross,findings):
 payload=json.dumps({'summary':summary,'charts':chart,'cross':[[a,b,n] for (a,b),n in cross.items()]},ensure_ascii=False).replace('</','<\\/')
 cards=''.join(f'<div class="card"><b>{html.escape(str(k))}</b><strong>{html.escape(str(v))}</strong></div>' for k,v in summary)
 body=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{html.escape(title)}</title><style>body{{font-family:-apple-system,BlinkMacSystemFont,"Microsoft YaHei",sans-serif;margin:0;color:#202124;background:#f6f7f9}}main{{max-width:1100px;margin:auto;padding:32px}}h1{{font-size:28px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}}.card,section{{background:white;border:1px solid #dde1e6;border-radius:6px;padding:16px;margin:14px 0}}strong{{display:block;font-size:26px;margin-top:8px}}.bar{{height:20px;background:#2f6f61;margin:5px 0;color:white;padding-left:6px;min-width:2px}}small{{color:#666}}</style><main><h1>{html.escape(title)}</h1><p>{html.escape(str(findings.get('summary','')))}</p><div class="cards">{cards}</div><section><h2>分布图表</h2><div id="charts"></div></section><section><h2>研究限制</h2><p>{html.escape(str(findings.get('limitations','低置信、OCR及关联冲突样本未进入主统计；相关性不代表因果关系。')))}</p></section><small>本报告离线生成；统计口径为已纳入主统计的文书与案件组。</small></main><script>const DATA={payload};const root=document.getElementById('charts');for(const [name,obj] of Object.entries(DATA.charts)){{const s=document.createElement('div');s.innerHTML='<h3>'+name+'</h3>';const max=Math.max(1,...Object.values(obj));for(const [k,v] of Object.entries(obj)){{s.innerHTML+='<div>'+k+'（'+v+'）</div><div class="bar" style="width:'+Math.max(2,v/max*90)+'%"></div>'}}root.appendChild(s)}}</script></html>'''
 path.write_text(body,encoding='utf-8')
def report(args):
 bundle_path=Path(args.corpus_bundle).resolve(); workspace=bundle_path.parent
 if not (workspace/MARKER).is_file(): raise PipelineError('corpus-bundle不在受管工作目录')
 bundle=json.loads(bundle_path.read_text(encoding='utf-8')); data,findings=validate(json.loads(Path(args.analysis_json).read_text(encoding='utf-8')),bundle); summary,chart,cross=stats(data)
 automatic_exclusions=[]
 existing={str(x.get('document_id')) for x in data['excluded']}
 for item in bundle['documents']:
  if item['status'] in {'重复','无法读取'} and item['document_id'] not in existing:
   automatic_exclusions.append({'document_id':item['document_id'],'source_file':item['source_name'],'type':item['status'],'reason':item['processing_note'],'duplicate_of':item.get('duplicate_of','')})
 data['excluded']+=automatic_exclusions
 outdir=Path(args.output_dir).resolve(); outdir.mkdir(parents=True,exist_ok=True); base=re.sub(r'[\\/:*?"<>|]','_',bundle['research']['title']); xlsx=outdir/f'{base}_裁判文书实证数据.xlsx'; html_path=outdir/f'{base}_裁判文书实证分析报告.html'
 if xlsx.exists() or html_path.exists(): raise PipelineError('输出已存在，拒绝覆盖')
 book=Workbook(); intro=book.active; intro.title='研究说明'; intro.append(['项目','内容'])
 for row in [('研究题目',bundle['research']['title']),('研究问题',bundle['research']['question']),('统计单位','逐文书+关联案件组'),('文书数量',summary[0][1]),('独立纠纷数量',summary[1][1]),('说明','待复核值排除主统计；相关性不代表因果关系')]:intro.append(row)
 style(intro)
 processing=[]
 for x in bundle['documents']: processing.append({'document_id':x['document_id'],'source_file':x['source_name'],'sha256':x['source_sha256'],'status':x['status'],'conversion':x['processing_note'],'chars':x['char_count'],'ocr_review':x['ocr_review_required']})
 add(book,'样本与处理记录',['document_id','source_file','sha256','status','conversion','chars','ocr_review'],processing)
 for name,cols in TABLES.items(): add(book,name,cols,data[KEYS[name]])
 add(book,'统计汇总',['metric','value'],[{'metric':k,'value':v} for k,v in summary])
 add(book,'交叉分析',['variable','value','count'],[{'variable':a,'value':b,'count':n} for (a,b),n in cross.items()])
 chart_rows=[]
 for dimension,values in chart.items():
  for category,count in values.items(): chart_rows.append({'dimension':dimension,'category':category,'count':count})
 add(book,'图表数据',['dimension','category','count'],chart_rows)
 book.save(xlsx); book.close(); render_html(html_path,bundle['research']['title'],summary,chart,cross,findings)
 if args.cleanup: cleanup(workspace)
 print(json.dumps({'xlsx':str(xlsx),'html':str(html_path)},ensure_ascii=False)); return 0
def main():
 p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='command',required=True)
 a=sub.add_parser('prepare'); a.add_argument('--input',nargs='+',required=True); a.add_argument('--research-json',required=True); a.add_argument('--workspace',required=True); a.add_argument('--processing-environment',choices=['local','cloud'],required=True); a.add_argument('--privacy-confirmed',action='store_true'); a.set_defaults(func=prepare)
 b=sub.add_parser('report'); b.add_argument('--corpus-bundle',required=True); b.add_argument('--analysis-json',required=True); b.add_argument('--output-dir',required=True); b.add_argument('--cleanup',action='store_true'); b.set_defaults(func=report)
 args=p.parse_args()
 try:return args.func(args) or 0
 except (PipelineError,OSError,ValueError,json.JSONDecodeError,zipfile.BadZipFile,ET.ParseError) as e: print(f'错误：{e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
