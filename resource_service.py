"""Local official-source cache. No user preparation text is accepted or stored."""
from activity_details import enrich
import unicodedata
import json,re,subprocess,tempfile,urllib.parse,datetime,time,threading,os
from pathlib import Path
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data/resources.json'
MOHW='https://sps.mohw.gov.tw/mhs/Home/QueryServiceOrg'
EVENTS='https://mental-health.gov.taipei/ActiveList.aspx?n=6CCBECECB36BFE4E&sms=F62510C10F2670B1'
TZ=datetime.timezone(datetime.timedelta(hours=8))
def now():return datetime.datetime.now(TZ).isoformat(timespec='seconds')
class Node:
 def __init__(self,tag='',attrs=(),parent=None):self.tag=tag;self.attrs=dict(attrs);self.parent=parent;self.children=[]
 def text(self):return ' '.join(c.text() if isinstance(c,Node) else c for c in self.children).strip()
 def all(self,p):
  out=[]
  for c in self.children:
   if isinstance(c,Node):
    if p(c):out.append(c)
    out+=c.all(p)
  return out
class Tree(HTMLParser):
 def __init__(self,s):super().__init__(convert_charrefs=True);self.root=Node();self.cur=self.root;self.feed(s)
 def handle_starttag(self,t,a):
  n=Node(t,a,self.cur);self.cur.children.append(n)
  if t not in ('br','img','input','meta','link','hr','source','wbr','area','embed'):self.cur=n
 def handle_endtag(self,t):
  n=self.cur
  while n.parent:
   if n.tag==t:self.cur=n.parent;return
   n=n.parent
 def handle_data(self,s):self.cur.children.append(s)
def clean(s):return unicodedata.normalize('NFKC',Tree(str(s or '')).root.text())
def get(url,args=()):return subprocess.check_output(['curl','-sSfL','--max-time','30',url,*args],stderr=subprocess.PIPE).decode('utf-8-sig')
def safeurl(u):return u if urllib.parse.urlparse(u).scheme in ('http','https') else ''
def anchor(s):
 a=Tree(s or '').root.all(lambda n:n.tag=='a');return safeurl(a[0].attrs.get('href','')) if a else ''
def providers():
 with tempfile.TemporaryDirectory() as t:
  args=['-c',t+'/c','-b',t+'/c'];h=get(MOHW,args)
  tokens=Tree(h).root.all(lambda n:n.attrs.get('name')=='__RequestVerificationToken')
  token=tokens[0].attrs['value']
  raw=json.loads(get(MOHW+'JsonList',args+['--data',urllib.parse.urlencode(dict(__RequestVerificationToken=token,county=1,orgName='',NowPage=1,PageSize=500,FirstSearch='false'))]))
 if not raw.get('rows') or len(raw['rows'])!=raw['total']:raise ValueError('機構筆數不完整，保留上次資料')
 ranges=list(dict.fromkeys(re.findall(r'20\d{2}/\d{2}/\d{2}\s*[~～]\s*(?:20\d{2}/)?\d{2}/\d{2}',re.sub(r'<br\s*/?>',' ',h))))
 out=[]
 for r in raw['rows']:
  if r['countyName']!='臺北市':continue
  addr=clean(r['address']);district=re.search(r'(?:臺|台)北市(.{2}區)',addr)
  out.append(dict(name=clean(r['orgName']),url=anchor(r['orgName']),address=addr,district=district[1] if district else '',phone=clean(r['phone']),fee=clean(r.get('payDetail')),remote=r.get('strTeleconsultation')=='是',slots=[r.get(k) for k in ['thisWeekCount','nextWeekCount','next2WeekCount','next3WeekCount']],updated=r.get('editDate'),source=MOHW))
 return dict(items=out,weekLabels=ranges[:4],fetchedAt=now(),error=None)
def youth_activities():
 url='https://class.tpyd.gov.taipei/participate/?mode=detail&node=518'
 doc=Tree(get(url)).root
 text=re.sub(r'\s+',' ',doc.text())
 out=[]
 for chunk in text.split('場次名稱：')[1:]:
  title=chunk.split('報名時段：')[0].strip()
  date=re.search(r'日期：\s*(20\d{2}-\d{2}-\d{2})',chunk)
  deadline=re.search(r'報名時段：.*?至\s*(20\d{2}-\d{2}-\d{2} \d{2}:\d{2})',chunk)
  fee=re.search(r'報名費：\s*免費',chunk)
  if not date:continue
  out.append(dict(title=title,url=url,dates=[date[1]],start=date[1],end=date[1],deadline=deadline[1] if deadline else '',fee='免費' if fee else '待確認',evidence='官方標示報名費免費，15 至 45 歲，會員報名及審核制',full=False,online=False,professional=False,location='臺北市青年局多功能練習場',source='臺北市青年局',dateConflict=False))
 for item in out:enrich(item,doc,now())
 if not out:raise ValueError('青年局場次格式改變')
 return out
def activities():
 root=Tree(get(EVENTS)).root
 cards=root.all(lambda n:'area-essay' in n.attrs.get('class','') and 'active' in n.attrs.get('class',''))
 out=[];errors=[]
 for c in cards[:40]:
  caps=c.all(lambda n:'caption' in n.attrs.get('class',''))
  links=caps[0].all(lambda n:n.tag=='a') if caps else []
  if not links:continue
  a=links[0];title=a.text();url=urllib.parse.urljoin(EVENTS,a.attrs['href'])
  dates=re.findall(r'(\d{3})-(\d{2})-(\d{2}) (\d{2}:\d{2})',c.text())
  dates=[f'{int(y)+1911}-{m}-{d} {hm}' for y,m,d,hm in dates]
  fee='待確認';evidence='';detail='';location='詳見官方公告';doc=None
  try:
   doc=Tree(get(url)).root
   blocks=doc.all(lambda n:'area-editor' in n.attrs.get('class',''))
   # Restrict fee evidence to the article, never the site's free hotline footer.
   if not blocks:blocks=doc.all(lambda n:n.attrs.get('class')=='essay')
   detail=' '.join(b.text() for b in blocks)
   m=re.search(r'.{0,14}(?:課程免費|免費參加|全程免費|免費講座|費用[\s：:]*免費|免收費|免費活動).{0,25}',detail)
   if m:fee='免費';evidence=m[0]
   lm=re.search(r'(?:活動地點|上課地點|課程地點)[\s：:]*([^。\n]{3,65})',detail)
   if lm:location=lm[1]
  except Exception:errors.append(title)
  out.append(dict(title=title,url=url,dates=dates,start=dates[0] if dates else '',end=dates[-1] if dates else '',fee=fee,evidence=evidence,full='額滿' in title,online='線上' in title,professional=bool(re.search('專業人員|教育訓練|研討會',title)),location=location,source='臺北市社區心理衛生中心',dateConflict=bool(len(dates)==2 and dates[-1]<dates[0])))
  if doc:enrich(out[-1],doc,now())
  time.sleep(.15)
 if not out:raise ValueError('活動列表格式改變，保留上次資料')
 try:out+=youth_activities()
 except Exception:errors.append('青年局課程')
 out+=json.loads((ROOT/'data/additional-activities.json').read_text())
 return dict(items=out,fetchedAt=now(),error='部分活動內文讀取失敗，費用保留待確認' if errors else None,source=EVENTS)
RESOURCES=[
 dict(title='臺北市立聯合醫院松德院區',note='心理健康衛教與院區活動。費用和報名資格依各則公告確認',url='https://tpech.gov.taipei/mp109201/News.aspx?n=6870539E99756251&sms=1A1A5F47FB24787D',type='公立醫院'),
 dict(title='臺大醫院健康教育中心',note='健康課程與衛教資訊。並非每項課程皆為心理健康或免費',url='https://www.ntuh.gov.tw/health/Fpage.action?fid=3622&muid=3830',type='公立醫院'),
 dict(title='臺北市家庭教育中心',note='親職、家庭關係與講座。請至官方頁確認最新場次與費用',url='https://family.gov.taipei/',type='公立單位'),
 dict(title='臺北市青年局課程',note='青年溝通與職涯課程。各場次有不同年齡與報名條件',url='https://class.tpyd.gov.taipei/',type='公立單位'),
 dict(title='臺北市社區心理衛生中心',note='心理健康活動、服務與衛教資料',url='https://mental-health.gov.taipei/',type='公立單位')]
lock=threading.Lock()
def load():
 try:return json.loads(DATA.read_text())
 except (FileNotFoundError,json.JSONDecodeError):return {}
def refresh(force=False):
 if not lock.acquire(False):return
 try:
  d=load()
  for key,fn,ttl in [('providers',providers,900),('activities',activities,21600)]:
   old=d.get(key,{})
   age=(datetime.datetime.now(TZ)-datetime.datetime.fromisoformat(old['fetchedAt'])).total_seconds() if old.get('fetchedAt') else 1e9
   if age<ttl and not force:continue
   try:d[key]=fn()
   except Exception as e:d[key]={**old,'error':str(e)[:180],'attemptedAt':now()}
  d['resources']=RESOURCES;DATA.parent.mkdir(exist_ok=True)
  tmp=DATA.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2));tmp.replace(DATA)
  (ROOT/'data/snapshot.js').write_text('window.RESOURCE_SNAPSHOT='+json.dumps(d,ensure_ascii=False).replace('</','<\\/')+';')
 finally:lock.release()
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
 def do_GET(self):
  if self.path.split('?')[0]=='/api/resources':
   cached=load()
   due=any(not cached.get(k,{}).get('fetchedAt') or (datetime.datetime.now(TZ)-datetime.datetime.fromisoformat(cached[k]['fetchedAt'])).total_seconds()>ttl for k,ttl in [('providers',900),('activities',21600)])
   if due and not lock.locked():threading.Thread(target=refresh,daemon=True).start()
   body=json.dumps({**load(),'syncing':lock.locked()},ensure_ascii=False).encode();self.send_response(200);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
  elif self.path=='/':self.path='/index.html';super().do_GET()
  elif self.path.endswith('.py'):self.send_error(404)
  else:super().do_GET()
 def log_message(self,*a):pass
if __name__=='__main__':
 import sys
 if '--refresh' in sys.argv:refresh(True);print(json.dumps({k:len(v.get('items',[])) for k,v in load().items() if isinstance(v,dict)},ensure_ascii=False))
 else:
  threading.Thread(target=refresh,daemon=True).start()
  print('工具包 http://127.0.0.1:8766  資源頁 http://127.0.0.1:8766/find-support.html',flush=True)
  ThreadingHTTPServer(('127.0.0.1',8766),Handler).serve_forever()
