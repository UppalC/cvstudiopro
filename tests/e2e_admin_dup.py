"""Admin: duplicate Transaction ID warning on order cards + confirm before Approve. Run: python3 tests/e2e_admin_dup.py"""
import json,os,subprocess,sys,time,datetime
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));PORT='8767';F=[];N=[0]
def ok(c,m):
    N[0]+=1
    if not c:F.append(m)
    print('ok  ' if c else 'FAIL',m)
calls=[];now=datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
ORD=[{'row':2,'timestamp':now,'name':'Ali','whatsapp':'0300','email':'a@b.co','template':'t5','note':'','status':'Pending','code':'','orderNo':'CV-1002','txn':'TX12345','txnDup':['CV-1003','<img src=x onerror=window.__x=1>']},
     {'row':3,'timestamp':now,'name':'Sara','whatsapp':'0301','email':'s@b.co','template':'t6','note':'','status':'Pending','code':'','orderNo':'CV-1003','txn':'TX99999','txnDup':[]},
     {'row':4,'timestamp':now,'name':'Old','whatsapp':'0302','email':'o@b.co','template':'t6','note':'','status':'Pending','code':'','orderNo':'CV-1004','txn':'TX77777'}]
def handler(route):
    try:b=json.loads(route.request.post_data or '{}')
    except Exception:b={}
    calls.append(b);a=b.get('action');r={'valid':True}
    if a=='verifyOwner':r={'valid':True,'token':'tok'}
    elif a=='getSettings':r={'valid':True,'settings':{}}
    elif a=='getOrders':r={'valid':True,'orders':ORD,'codesLeft':5}
    elif a=='approveOrder':r={'valid':True,'code':'CVPRO-AAAAAAAA','emailed':True}
    route.fulfill(status=200,headers={'access-control-allow-origin':'*','content-type':'application/json'},body=json.dumps(r))
srv=subprocess.Popen(['python3','-m','http.server',PORT,'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
U=f'http://localhost:{PORT}/admin.html'
try:
 with sync_playwright() as p:
  br=p.chromium.launch();cx=br.new_context(viewport={'width':390,'height':800});pg=cx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
  msgs=[];answer=[False]
  pg.on('dialog',lambda d:(msgs.append(d.message),d.accept() if answer[0] else d.dismiss()))
  pg.route('https://script.google.com/**',handler);pg.goto(U);pg.evaluate("sessionStorage.setItem('cvStudioOwnerVerified','1');sessionStorage.setItem('cvStudioOwnerToken','tok')");pg.goto(U)
  pg.wait_for_selector('.ad-card',timeout=8000)
  ok(pg.locator('[data-dup]').count()==1,'only the order with a repeated Transaction ID shows the warning (older server without txnDup shows none)')
  t=pg.inner_text('[data-dup]')
  ok('CV-1003' in t and 'JazzCash/bank' in t,'warning names the other order and tells the owner to check the bank app')
  ok(pg.evaluate('window.__x||0')==0 and pg.locator('#ordersList img').count()==0,'order numbers in the warning are escaped (no HTML injection)')
  btn=pg.locator('[data-act=approve][data-row="2"]')
  answer[0]=False;btn.click();pg.wait_for_timeout(400)
  ok(len(msgs)==1 and 'Transaction ID' in msgs[0],'approving a flagged order asks for confirmation')
  ok(not [c for c in calls if c.get('action')=='approveOrder'],'Cancel in the confirmation sends nothing to the server')
  answer[0]=True;pg.locator('[data-act=approve][data-row="2"]').click();pg.wait_for_timeout(600)
  ok([c for c in calls if c.get('action')=='approveOrder' and c.get('rowIndex')==2],'OK in the confirmation approves the order')
  n=len(msgs);pg.locator('[data-act=approve][data-row="3"]').click();pg.wait_for_timeout(600)
  ok(len(msgs)==n and [c for c in calls if c.get('action')=='approveOrder' and c.get('rowIndex')==3],'a normal order is approved with NO extra question')
  ok(not pg.evaluate('document.documentElement.scrollWidth>innerWidth'),'no sideways scroll on phone')
  ok(not errs,'no JS errors '+';'.join(errs)[:120])
finally: srv.terminate()
print(f'\n{N[0]-len(F)}/{N[0]} passed');sys.exit(1 if F else 0)
