"""Extract only public event metadata; never infer signup counts from capacity."""
import re,urllib.parse,datetime,json
from pathlib import Path

def enrich(item,doc,stamp):
 url=item['url'];youth='class.tpyd.gov.taipei' in url
 blocks=doc.all(lambda n:'user-edit' in n.attrs.get('class',''))
 text=' '.join(b.text() for b in blocks) if blocks else doc.text()
 images=doc.all(lambda n:n.tag=='img')
 candidates=[n.attrs.get('src','') for n in images if ('/active518/default/' in n.attrs.get('src','') if youth else '/relpic/' in n.attrs.get('src',''))]
 item.update(imageUrl=urllib.parse.urljoin(url,candidates[0]) if candidates else '',detailsCheckedAt=stamp,registeredCount=None,checkIn='',capacity=None,waitlistCapacity=None,organizer='臺北市青年局' if youth else '',organizerLogo='',registrationStart=item.get('registrationStart',''))
 if youth:
  posters=json.loads((Path(__file__).parent/'data/youth-posters.json').read_text())
  item['imageUrl']=posters.get(item['title'],'')
  item['organizerLogo']='https://class.tpyd.gov.taipei/archive/image/system/inside_logo.png'
  chunk=next((c for c in text.split('場次名稱：')[1:] if c.strip().startswith(item['title'])),'')
  for key,label in [('capacity','正取名額'),('waitlistCapacity','備取名額'),('registeredCount','已報名人數')]:
   m=re.search(label+r'[：:\s]*(\d+)',chunk)
   if m:item[key]=int(m[1])
  m=re.search(r'報名時段：[\s]*(20\d{2}-\d{2}-\d{2} \d{2}:\d{2})\s*至\s*(20\d{2}-\d{2}-\d{2} \d{2}:\d{2})',chunk)
  if m:item['registrationStart'],item['deadline']=m.groups()
  m=re.search(r'時間：[\s]*(\d{2}:\d{2})\s*[~～]\s*(\d{2}:\d{2})',chunk)
  if m:
   date=item['start'][:10];item['start']=date+' '+m[1];item['end']=date+' '+m[2]
   if '課程開始前30分鐘開放報到' in text:item['checkIn']=(datetime.datetime.fromisoformat(item['start'])-datetime.timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M')
 else:
  item['organizerLogo']='https://mental-health.gov.taipei/Images/major_logo.png'
  m=re.search(r'(?:主辦單位|主辦)[：:\s]+([^。\n]{2,50})',text)
  if m:
   item['organizer']=m[1].strip()
   if item['organizer']!='臺北市社區心理衛生中心':item['organizerLogo']=''
  m=re.search(r'(?:招收|名額|限額|對象)[^。]{0,100}?(\d+)\s*人',text)
  if m:item['capacity']=int(m[1])
  m=re.search(r'(?:目前已報名|已報名人數)[：:\s]*(\d+)',text)
  if m:item['registeredCount']=int(m[1])
  m=re.search(r'報到(?:時間)?[：:\s]*(\d{1,2}:\d{2})',text)
  if m:item['checkIn']=m[1]
 # Extract labeled fields up to the next label, never a fixed character cutoff.
 if not youth:
  labels=r'(?:活動地點|上課地點|課程地點|活動內容|活動時間|報到時間|參加對象|報名時間|報名方式|主辦單位|合作單位|聯繫人／電話|活動費用|講師)'
  def field(label):
   m=re.search(label+r'[：:\s]+(.*?)(?=\s*'+labels+r'[：:]|回上一頁|$)',text)
   return m[1].strip() if m else ''
  location=field(r'(?:活動地點|上課地點|課程地點)')
  if location:item['location']=location
  organizer=field('主辦單位')
  if organizer:item['organizer']=organizer;item['organizerLogo']=''
  if 'BB94E8E4AFF76670' in url:
   item.update(location='精神障礙者社區融合與自立生活支持中心（臺北市中正區青島東路7號2樓之6）',description='走訪中心空間與設施，認識社區支持服務。活動邀請同儕支持者分享陪伴與成長經驗，並由專業團隊介紹支持者培訓及自立生活服務，提供交流與學習的機會。',highlights=['同儕支持者分享陪伴歷程與服務心得','認識支持者培訓及實務運作','了解社區資源與自立生活支持服務','參觀中心空間與設施'],audience='居住臺北市的精神障礙者、家屬／照顧者及相關專業人員優先',capacity=15,checkIn='2026-10-21 14:50',registrationNote='即日起至額滿為止，目前公告已額滿，以錄取簡訊為準',organizer='臺北市政府衛生局',organizerLogo='',partner='台灣社會心理復健協會',contact='郭職能治療師（02）8661-5387 分機 7913')
 if '心理師來解惑' in item['title']:
  item.update(kind='service',online=True,imageUrl='',organizerLogo='',location='線上填寫問題，以電子郵件回覆',description='在官方表單留下想請教的問題，心理師以電子郵件答覆。這項服務與個別心理諮商不同。',capacity=None,organizer='臺北市社區心理衛生中心')
 return item
