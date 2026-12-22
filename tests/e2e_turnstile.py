"""Order form captcha (Cloudflare Turnstile) in the browser, with a fake Cloudflare script and a fake backend. Run: python3 tests/e2e_turnstile.py"""
import json,os,subprocess,sys,time
from playwright.sync_api import sync_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'));PORT='8767';F=[];N=[0]
def ok(c,m):
    N[0]+=1
    if not c:F.append(m)
    print('ok  ' if c else 'FAIL',m)
FAKE="""window.__ts={n:0,resets:0,opts:null};window.turnstile={render:function(el,o){window.__ts.opts=o;var d=document.createElement('div');d.id='fakeTsWidget';d.textContent='fake captcha';el.appendChild(d);
 setTimeout(function(){window.__ts.n++;o.callback('TOK'+window.__ts.n)},300);return 'w1'},reset:function(){window.__ts.resets++;setTimeout(function(){window.__ts.n++;window.__ts.opts.callback('TOK'+window.__ts.n)},300)}};"""
srv=subprocess.Popen(['python3','-m','http.server',PORT,'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
U=f'http://localhost:{PORT}/builder.html'
def setup(pg,mode,bodies,reply):
    pg.on('dialog',lambda d:(msgs.append(d.message),d.accept()))
    if mode=='ok':pg.route('https://challenges.cloudflare.com/**',lambda r:r.fulfill(status=200,content_type='application/javascript',body=FAKE))
    else:pg.route('https://challenges.cloudflare.com/**',lambda r:r.abort())
    def api(route):
        b=json.loads(route.request.post_data or '{}')
        if b.get('action')=='submitOrder':bodies.append(b);out=reply[0]
        else:out={'valid':True,'settings':{}}
        route.fulfill(status=200,headers={'access-control-allow-origin':'*','content-type':'application/json'},body=json.dumps(out))
    pg.route('https://script.google.com/**',api)
try:
 with sync_playwright() as p:
  br=p.chromium.launch()
  # 1) normal flow
  msgs=[];bodies=[];reply=[{'valid':True,'orderNo':'CV-1002'}]
  cx=br.new_context(viewport={'width':390,'height':800});pg=cx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
  cf=[];pg.on('request',lambda r:cf.append(r.url) if 'challenges.cloudflare.com' in r.url else None)
  setup(pg,'ok',bodies,reply);pg.goto(U);pg.wait_for_selector('#builderApp .nav',timeout=8000);pg.wait_for_timeout(800)
  ok(not cf,'nothing is requested from Cloudflare when the builder opens')
  pg.evaluate("state.form.name='Ali Khan';state.form.phone='+92 300 1234567';state.form.email='ali@example.com';openOrder()")
  ok(not cf,'nothing is requested from Cloudflare on payment step 1')
  pg.evaluate("orderStep(2)");pg.wait_for_selector('#fakeTsWidget',timeout=5000)
  ok(len(cf)==1 and 'turnstile/v0/api.js?render=explicit' in cf[0],'Turnstile script loads only when order step 2 opens: '+str(cf))
  ok(pg.evaluate("__ts.opts.sitekey")=='0x4AAAAAAG8Jy-LxtzQIgYg2','widget uses the public site key')
  ok(pg.evaluate("document.querySelectorAll('#tsBox #fakeTsWidget').length")==1,'widget sits inside the order step')
  pg.evaluate("orderStep(1)");pg.evaluate("orderStep(2)");pg.wait_for_timeout(300)
  ok(pg.evaluate("document.querySelectorAll('#fakeTsWidget').length")==1 and len(cf)==1,'opening the step again does not add a second widget or script')
  pg.click('#submitOrderBtn');pg.wait_for_timeout(1500)
  ok(len(bodies)==1 and bodies[0].get('turnstile')=='TOK1','order is sent with the captcha token: '+str(bodies[:1])[:160])
  ok(pg.evaluate("__ts.resets")==1,'widget is reset after the order (token is single-use)')
  ok(not msgs,'no error popup on success: '+str(msgs))
  # Batch 96: after a successful order the button and Transaction ID are locked (no duplicate order, no lost Transaction ID)
  ok(pg.evaluate("[document.getElementById('submitOrderBtn').disabled,document.getElementById('submitOrderBtn').textContent,document.getElementById('txnInput').readOnly]")==[True,'Order submitted: CV-1002',True],'after success: Submit button locked and shows the order number, Transaction ID is read-only')
  pg.wait_for_timeout(6500)
  ok(pg.evaluate("document.getElementById('submitOrderBtn').disabled"),'still locked after 6.5 seconds (it used to unlock)')
  pg.evaluate("document.getElementById('submitOrderBtn').click()");pg.wait_for_timeout(600)
  ok(len(bodies)==1,'a second click sends nothing')
  ok('send your Transaction ID' in pg.evaluate("document.getElementById('txnNote').textContent"),'note tells the customer to send the Transaction ID on WhatsApp')
  txt=pg.evaluate("document.getElementById('orderDone').innerText")
  ok('If you have not paid yet' in txt and 'by email' in txt and 'Transaction ID too' in txt,'order-received text: pay-if-not-paid-yet, code by email (email given), Transaction ID hint: '+txt[:90].replace('\n',' '))
  ok('Status: Received' not in pg.content() and 'How it works' in pg.content(),'invented status line is gone')
  pg.evaluate("orderStep(1)");pg.evaluate("orderStep(2)");pg.wait_for_timeout(300)
  ok(pg.evaluate("document.getElementById('submitOrderBtn').disabled")==True and pg.evaluate("document.getElementById('orderDone').innerText").count('CV-1002')>=1,'reopening the step keeps the lock and the order number')
  pg.evaluate("fullRender();openOrder();orderStep(2)");pg.wait_for_timeout(500)
  ok(pg.evaluate("document.getElementById('submitOrderBtn').disabled")==True,'lock survives a full page re-render')
  pg.evaluate("state.form.phone='+92 301 1112223';orderStep(1);orderStep(2)");pg.wait_for_timeout(300)
  ok(pg.evaluate("[document.getElementById('submitOrderBtn').disabled,document.getElementById('submitOrderBtn').textContent,document.getElementById('txnInput').readOnly]")==[False,'Submit Order Online',False],'a different phone number (new customer/order) unlocks the form')
  pg.evaluate("state.form.email=''");pg.click('#submitOrderBtn');pg.wait_for_timeout(1500)
  ok(len(bodies)==2 and bodies[1].get('turnstile')=='TOK2','new order uses a fresh token')
  ok('on WhatsApp (you did not give an email)' in pg.evaluate("document.getElementById('orderDone').innerText"),'no email given: text says the code comes on WhatsApp')
  # 2) server says captcha failed
  pg.evaluate("state.form.phone='+92 302 3334445';orderStep(1);orderStep(2)");pg.wait_for_timeout(300)
  reply[0]={'valid':False,'error':'captcha_failed'};msgs.clear()
  pg.click('#submitOrderBtn');pg.wait_for_timeout(1500)
  ok(any('security check did not pass' in m for m in msgs),'captcha_failed shows a clear message: '+str(msgs))
  ok(pg.evaluate("document.getElementById('submitOrderBtn').textContent")=='Submit Order Online' and not pg.evaluate("document.getElementById('submitOrderBtn').disabled"),'button works again after a captcha failure (not locked)')
  ok(not errs,'no JS errors '+';'.join(errs)[:120]);cx.close()
  # Batch 97: very narrow phones (320px) get the compact widget so it does not stick out; normal phones keep the normal one
  for w,want in [(320,'compact'),(360,'normal'),(390,'normal')]:
    cx=br.new_context(viewport={'width':w,'height':700});pg=cx.new_page();setup(pg,'ok',[],[{'valid':True}]);pg.goto(U);pg.wait_for_selector('#builderApp .nav',timeout=8000)
    pg.evaluate("state.form.name='Ali';state.form.phone='+92 300 1234567';openOrder();orderStep(2)");pg.wait_for_selector('#fakeTsWidget',timeout=5000)
    ok(pg.evaluate("__ts.opts.size")==want,f'{w}px wide phone: captcha size is {want}')
    cx.close()
  # 3) Cloudflare blocked (ad blocker): no hang, request still goes out, server decides
  msgs=[];bodies=[];reply=[{'valid':False,'error':'captcha_missing'}]
  cx=br.new_context(viewport={'width':390,'height':800});pg=cx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
  setup(pg,'blocked',bodies,reply);pg.goto(U);pg.wait_for_selector('#builderApp .nav',timeout=8000)
  pg.evaluate("state.form.name='Ali Khan';state.form.phone='+92 300 1234567';openOrder();orderStep(2)");pg.wait_for_timeout(800)
  t=time.time();pg.click('#submitOrderBtn');pg.wait_for_timeout(1500)
  ok(len(bodies)==1 and bodies[0].get('turnstile')=='' and time.time()-t<5,'blocked captcha script: no long wait, order still sent with empty token')
  ok(any('WhatsApp' in m and 'security check' in m for m in msgs),'customer is told to use the WhatsApp order instead: '+str(msgs))
  ok(pg.is_visible('#sendOrderBtn'),'WhatsApp order button is still there')
  ok(not errs,'no JS errors (blocked) '+';'.join(errs)[:120]);cx.close()
finally: srv.terminate()
print(f'\n{N[0]-len(F)}/{N[0]} passed');sys.exit(1 if F else 0)
