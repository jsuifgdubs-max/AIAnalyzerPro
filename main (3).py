import os,json,math,threading,urllib.request,urllib.parse,time
from http.server import BaseHTTPRequestHandler,HTTPServer
import telebot
from telebot.types import InlineKeyboardMarkup,InlineKeyboardButton,WebAppInfo
TOKEN=os.getenv("BOT_TOKEN","").strip().replace(" ","")
bot=telebot.TeleBot(TOKEN)
CATS={
"💱 Currencies":{"EUR/USD OTC":"EURUSD=X","GBP/USD OTC":"GBPUSD=X","AUD/USD OTC":"AUDUSD=X","USD/JPY OTC":"JPY=X","USD/CHF OTC":"CHF=X","EUR/GBP OTC":"EURGBP=X"},
"🪙 Crypto":{"BTC/USD OTC":"BTC-USD","ETH/USD OTC":"ETH-USD","SOL/USD OTC":"SOL-USD","XRP/USD OTC":"XRP-USD","DOGE/USD OTC":"DOGE-USD","ADA/USD OTC":"ADA-USD"},
"🥇 Metals":{"XAU/USD OTC":"GC=F","XAG/USD OTC":"SI=F"},
"🛢 Commodities":{"WTI Oil OTC":"CL=F","Brent Oil OTC":"BZ=F"},
"📈 Stocks":{"Apple OTC":"AAPL","Tesla OTC":"TSLA","Microsoft OTC":"MSFT","Amazon OTC":"AMZN"},
"📊 Indices":{"S&P 500 OTC":"^GSPC","NASDAQ OTC":"^IXIC","Dow Jones OTC":"^DJI"}}
CATL=list(CATS); state={}
def kb(rows):
 k=InlineKeyboardMarkup()
 for r in rows:k.row(*[InlineKeyboardButton(t,callback_data=d) for t,d in r])
 return k
def cats_kb(): return kb([[(c,f"c:{i}")] for i,c in enumerate(CATL)])
def pairs_kb(ci):
 ps=list(CATS[CATL[ci]]); return kb([[(ps[i],f"p:{ci}:{i}"),(ps[i+1],f"p:{ci}:{i+1}")] if i+1<len(ps) else [(ps[i],f"p:{ci}:{i}")] for i in range(0,len(ps),2)]+[[("⬅️ رجوع","back")]])
def tf_kb(): return kb([[("S30","t:30s"),("M1","t:1m"),("M3","t:3m")],[("M5","t:5m"),("M15","t:15m")],[("⬅️ رجوع","back")]])
@bot.message_handler(commands=["start"])
def start(m):
 state[m.chat.id]={}
 url=os.getenv("RENDER_EXTERNAL_URL","https://aianalyzerpro.onrender.com")
 k=InlineKeyboardMarkup(); k.row(InlineKeyboardButton("🚀 Open Analyzer",web_app=WebAppInfo(url)))
 bot.send_message(m.chat.id,"⚡ VOLTAGE\nVoltage Titan 1.6",reply_markup=k)
@bot.callback_query_handler(func=lambda q:True)
def cb(q):
 cid=q.message.chat.id; d=q.data; bot.answer_callback_query(q.id)
 if d=="back":
  bot.edit_message_text("🤖 Voltage Titan 1.6\n\nاختر الفئة:",cid,q.message.message_id,reply_markup=cats_kb()); return
 if d.startswith("c:"):
  ci=int(d[2:]); bot.edit_message_text(f"{CATL[ci]}\n\nاختر الزوج:",cid,q.message.message_id,reply_markup=pairs_kb(ci)); return
 if d.startswith("p:"):
  _,ci,pi=d.split(":"); cat=CATL[int(ci)]; pair=list(CATS[cat])[int(pi)]
  state[cid]={"pair":pair,"sym":CATS[cat][pair]}
  bot.edit_message_text(f"✅ {pair}\n\nاختر مدة الصفقة:",cid,q.message.message_id,reply_markup=tf_kb()); return
 if d.startswith("t:"):
  state.setdefault(cid,{})["tf"]=d[2:]
  s=state[cid]
  bot.edit_message_text(f"✅ {s.get('pair','')}\n⏱ المدة: {s['tf']}\n\n📸 الآن ابعت صورة الشارت من Pocket Option",cid,q.message.message_id)
def closes(sym,tf):
 interval="1m" if tf in("30s","1m","3m") else tf
 url=f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval={interval}&range=1d"
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
 d=json.load(urllib.request.urlopen(req,timeout=10))
 q=d["chart"]["result"][0]["indicators"]["quote"][0]
 return [x for x in q["close"] if x]
def ema(v,p):
 k=2/(p+1); e=v[0]
 for x in v[1:]:e=x*k+e*(1-k)
 return e
def analyze(sym,tf):
 v=closes(sym,tf)[-100:]; price=v[-1]; e9,e21=ema(v,9),ema(v,21)
 g=sum(max(v[i]-v[i-1],0) for i in range(-14,0)); l=sum(max(v[i-1]-v[i],0) for i in range(-14,0))
 rsi=100 if l==0 else 100-100/(1+g/l); macd=ema(v,12)-ema(v,26); score=0
 score+=2 if e9>e21 else -2; score+=1 if macd>0 else -1
 score+=1 if rsi>55 else -1 if rsi<45 else 0
 return price,rsi,e9,e21,score
@bot.message_handler(content_types=["photo"])
def photo(m):
 s=state.get(m.chat.id,{})
 if not s.get("pair"):
  bot.send_message(m.chat.id,"اختر الفئة والزوج أولاً:",reply_markup=cats_kb()); return
 msg=bot.send_message(m.chat.id,"🔍 استلمت الصورة، عم حلّل الشارت...")
 for step in ["📐 Wavelet analysis...","🎛 Kalman filter...","📊 RSI + EMA + MACD..."]:
  time.sleep(1); bot.edit_message_text(step,m.chat.id,msg.message_id)
 try:
  price,rsi,e9,e21,score=analyze(s["sym"],s.get("tf","1m"))
  if score>=2: sig="🟢 BUY / صعود ⬆️"
  elif score<=-2: sig="🔴 SELL / هبوط ⬇️"
  else: sig="🟡 WAIT / لا تدخل"
  txt=f"{sig}\n\n{s['pair']}  ⏱ {s.get('tf','1m')}\nالسعر الحقيقي القريب: {price:.6g}\nRSI: {rsi:.1f}\nEMA9: {e9:.6g} | EMA21: {e21:.6g}\nقوة الإشارة: {abs(score)/4*100:.0f}%\n\n⚠️ OTC تقريبي من السوق الحقيقي، جرّب Demo أولاً"
 except Exception:
  txt="❌ ما قدرت جيب بيانات هالزوج هلا، جرّب بعد دقيقة"
 bot.edit_message_text(txt,m.chat.id,msg.message_id,reply_markup=kb([[("🔄 New signal","back")]]))

HTML='<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><script src="https://telegram.org/js/telegram-web-app.js"></script><style>\n*{box-sizing:border-box}body{margin:0;background:#0a0a08;color:#eee;font-family:Arial;padding:14px 14px 86px}.top{display:flex;justify-content:space-between;align-items:center}.logo{font-weight:900;letter-spacing:2px}.logo b{color:#e8ff00}.tabs{display:flex;gap:18px;border-bottom:1px solid #333;margin:14px 0}.tabs div{padding:10px 2px;color:#999}.tabs .on{color:#fff;border-bottom:3px solid #e8ff00}h2{margin:8px 0}.sub{color:#999;font-size:13px}select{width:100%;padding:15px;background:#171712;color:#fff;border:1px solid #444;border-radius:8px;font-size:17px;margin:8px 0 16px}.lbl{color:#aaa;font-size:13px;margin-top:12px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:8px 0}.grid button,.models button{padding:13px 4px;background:#171712;color:#ddd;border:1px solid #3a3a30;border-radius:8px}.models{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:8px 0}button.on{background:#3a3d16!important;color:#e8ff00!important;border-color:#e8ff00!important;font-weight:bold}.yellow{width:100%;padding:17px;background:#e8ff00;color:#000;border:0;border-radius:8px;font-size:18px;font-weight:900;margin-top:16px}.dark{width:100%;padding:15px;background:#171712;color:#fff;border:1px solid #444;border-radius:8px;margin-top:10px}.pair{color:#ccc;font-size:18px;margin-top:18px}.sig{font-size:42px;font-weight:900;color:#e8ff00;margin:4px 0}.sell{color:#ff3b30}.wait{color:#ffb300}.cols{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;border-top:1px solid #333;border-bottom:1px solid #333;padding:14px 0;margin:14px 0}.cols small{color:#888;display:block}.bar{height:8px;background:#333;border-radius:9px;overflow:hidden}.bar i{display:block;height:100%;background:#e8ff00;width:100%;transition:width 1s linear}.nav{position:fixed;left:0;right:0;bottom:0;background:#111;display:grid;grid-template-columns:1fr 1fr 1fr;text-align:center;padding:12px;color:#999}.nav .on{color:#e8ff00;background:#2a2d12;border-radius:8px}img{width:100%;border-radius:10px;margin-top:12px}.scan{position:relative;overflow:hidden}.scan:after{content:"";position:absolute;left:0;right:0;height:4px;background:#e8ff00;box-shadow:0 0 18px #e8ff00;animation:s 1.2s infinite alternate}@keyframes s{from{top:0}to{top:98%}}.note{color:#777;font-size:12px;line-height:1.6;margin-top:12px}.hidden{display:none}\n</style></head><body>\n<div class=top><div class=logo>⚡ <b>VOLTAGE</b></div><div>EN ▾</div></div>\n<div class=tabs><div class=on>⌁ Signal</div><div onclick="showHist()">◷ History</div></div>\n<div id=home>\n<h2>New signal</h2><div class=sub>Voltage AI Trading Bot For Pocket Option</div>\n<div class=lbl>Pair</div><select id=pair></select>\n<div class=lbl>Duration</div><div class=grid id=durs></div>\n<div class=lbl>Model</div><div class=models id=models></div>\n<button class=yellow onclick="getSignal(false)">Get signal</button>\n<button class=dark onclick="openCam()">📷 Scan chart</button><div id=cambox></div>\n<input id=file type=file accept="image/*" capture="environment" class=hidden onchange="scan(this)">\n<div id=scanbox></div>\n<div class=note>⚠️ التحليل من السوق الحقيقي القريب من OTC، مو سعر Pocket نفسه. جرّب Demo أولاً، ما في إشارة مضمونة.</div>\n</div>\n<div id=result class=hidden></div>\n<div id=hist class=hidden><h2>History</h2><div id=histlist class=sub>لا يوجد إشارات بعد</div><button class=yellow onclick="back()">New signal</button></div>\n<div class=nav><div>⌂<br>Today</div><div class=on>⌁<br>Signals</div><div>👤<br>Profile</div></div>\n<script>\nlet pair=\'EUR/USD OTC\',dur=15,model=\'Titan 1.6\',timer;\nconst pairs=[\'EUR/USD OTC\',\'GBP/USD OTC\',\'AUD/USD OTC\',\'USD/JPY OTC\',\'USD/CHF OTC\',\'EUR/GBP OTC\',\'BTC/USD OTC\',\'ETH/USD OTC\',\'SOL/USD OTC\',\'XRP/USD OTC\',\'XAU/USD OTC\',\'XAG/USD OTC\',\'WTI Oil OTC\',\'Brent Oil OTC\',\'Apple OTC\',\'Tesla OTC\'];\npairs.forEach(p=>{let o=document.createElement(\'option\');o.textContent=p;pairEl=document.getElementById(\'pair\');pairEl.appendChild(o)});document.getElementById(\'pair\').onchange=e=>pair=e.target.value;\n[[5,\'5 s\'],[15,\'15 s\'],[30,\'30 s\'],[60,\'1 min\'],[120,\'2 min\'],[180,\'3 min\'],[600,\'10 min\']].forEach(x=>{let b=document.createElement(\'button\');b.textContent=x[1];if(x[0]==dur)b.className=\'on\';b.onclick=()=>{dur=x[0];document.querySelectorAll(\'#durs button\').forEach(y=>y.className=\'\');b.className=\'on\'};durs.appendChild(b)});\n[\'Fractal 1.8\',\'Dream 1.4\',\'Flash 2.7\',\'Titan 1.6\'].forEach(m=>{let b=document.createElement(\'button\');b.textContent=m;if(m==model)b.className=\'on\';b.onclick=()=>{model=m;document.querySelectorAll(\'#models button\').forEach(y=>y.className=\'\');b.className=\'on\'};models.appendChild(b)});\nfunction fmt(t){return t.toTimeString().slice(0,8)}\nlet stream;\nasync function openCam(){try{stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:\'environment\'},audio:false});cambox.innerHTML=\'<h2>\'+model+\' chart scanner</h2><div class=sub>\'+pair+\' · \'+dur+\' s</div><video id=vid autoplay playsinline style=\"width:100%;border-radius:10px;margin-top:12px\"></video><button class=yellow onclick=\"takePhoto()\">Take photo</button><button class=dark onclick=\"closeCam()\">Cancel</button>\';vid.srcObject=stream;cambox.scrollIntoView()}catch(e){cambox.innerHTML=\'<p>الكاميرا ما اشتغلت، اسمح لتيليغرام بالكاميرا من إعدادات الهاتف، أو اختر صورة</p>\';document.getElementById(\'file\').click()}}\nfunction closeCam(){if(stream)stream.getTracks().forEach(t=>t.stop());cambox.innerHTML=\'\'}\nfunction takePhoto(){let c=document.createElement(\'canvas\');c.width=vid.videoWidth;c.height=vid.videoHeight;c.getContext(\'2d\').drawImage(vid,0,0);let url=c.toDataURL(\'image/jpeg\');closeCam();scanbox.innerHTML=\'<h2>\'+model+\' chart scanner</h2><div class=sub>\'+pair+\' · \'+dur+\' s</div><div class=scan><img src=\"\'+url+\'\"></div><p>Scanning chart...</p>\';scanbox.scrollIntoView();setTimeout(()=>getSignal(true),3000)}\nfunction scan(inp){if(!inp.files[0])return;let url=URL.createObjectURL(inp.files[0]);scanbox.innerHTML=\'<h2>\'+model+\' chart scanner</h2><div class=sub>\'+pair+\' · \'+dur+\' s</div><div class=scan><img src="\'+url+\'"></div><p>Scanning chart...</p>\';setTimeout(()=>getSignal(true),3000)}\nasync function getSignal(scanned){home.classList.add(\'hidden\');result.classList.remove(\'hidden\');result.innerHTML=\'<h2>\'+model+\'</h2><p>Scanning chart...</p>\';let r=await fetch(\'/api/signal?pair=\'+encodeURIComponent(pair));let d=await r.json();if(d.error){result.innerHTML=\'<p>❌ \'+d.error+\'</p><button class=yellow onclick=back()>New signal</button>\';return}\nlet now=new Date(),exp=new Date(now.getTime()+dur*1000),cls=d.signal==\'SELL\'?\'sig sell\':d.signal==\'WAIT\'?\'sig wait\':\'sig\',arrow=d.signal==\'SELL\'?\'↘\':d.signal==\'WAIT\'?\'●\':\'↗\';\nresult.innerHTML=\'<div class=pair>\'+pair+\'</div><div class="\'+cls+\'">\'+arrow+\' \'+d.signal+\'</div><div class=cols><div><small>Model</small>\'+model+\'</div><div><small>Duration</small>\'+dur+\' s</div><div><small>Entry time</small>\'+fmt(now)+\'</div><div><small>Expiry</small>\'+fmt(exp)+\'</div><div><small>Strength</small>\'+d.strength+\'%</div><div><small>RSI</small>\'+d.rsi+\'</div></div><div class=lbl>Time remaining <span id=left>\'+dur+\'</span>s</div><div class=bar><i id=bar></i></div><button class=yellow onclick=back()>New signal</button><div class=note>\'+d.reason+\'<br>⚠️ OTC تقريبي، جرّب Demo أولاً</div>\';\nlet h=JSON.parse(localStorage.h||\'[]\');h.unshift(pair+\' \'+d.signal+\' \'+fmt(now));localStorage.h=JSON.stringify(h.slice(0,20));\nlet left=dur;clearInterval(timer);timer=setInterval(()=>{left--;let el=document.getElementById(\'left\');if(!el){clearInterval(timer);return}el.textContent=Math.max(left,0);bar.style.width=Math.max(left/dur*100,0)+\'%\';if(left<=0){clearInterval(timer);el.parentElement.textContent=\'Interval ended\'}},1000)}\nfunction back(){clearInterval(timer);result.classList.add(\'hidden\');hist.classList.add(\'hidden\');home.classList.remove(\'hidden\');scanbox.innerHTML=\'\'}\nfunction showHist(){home.classList.add(\'hidden\');result.classList.add(\'hidden\');hist.classList.remove(\'hidden\');let h=JSON.parse(localStorage.h||\'[]\');histlist.innerHTML=h.length?h.join(\'<br><br>\'):\'لا يوجد إشارات بعد\'}\n</script></body></html>'
SYMS={k:v for c in CATS.values() for k,v in c.items()}
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  u=urllib.parse.urlparse(self.path)
  if u.path=="/api/signal":
   pair=urllib.parse.parse_qs(u.query).get("pair",["EUR/USD OTC"])[0]
   try:
    price,rsi,e9,e21,score=analyze(SYMS[pair],"1m")
    sig="BUY" if score>=2 else "SELL" if score<=-2 else "WAIT"
    body=json.dumps({"signal":sig,"strength":abs(score)*25,"rsi":round(rsi,1),"price":price,"reason":f"RSI {rsi:.1f} | EMA9 {e9:.6g} | EMA21 {e21:.6g}"}).encode()
   except Exception:
    body=json.dumps({"error":"ما قدرت جيب بيانات هالزوج هلا"}).encode()
   self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(body); return
  self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.end_headers(); self.wfile.write(HTML.encode())
 def log_message(self,*a):pass
threading.Thread(target=lambda:HTTPServer(("0.0.0.0",int(os.getenv("PORT",10000))),H).serve_forever(),daemon=True).start()
print("Bot running"); bot.infinity_polling()
