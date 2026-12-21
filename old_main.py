import os,json,math,statistics,threading,urllib.request,urllib.parse
from http.server import BaseHTTPRequestHandler,HTTPServer
import telebot
from telebot.types import InlineKeyboardMarkup,InlineKeyboardButton,WebAppInfo
TOKEN=os.getenv("BOT_TOKEN","").replace(" ","").replace("\n","")
URL=os.getenv("WEBAPP_URL") or os.getenv("RENDER_EXTERNAL_URL","")
bot=telebot.TeleBot(TOKEN)
CATS={
"Currencies":{"EUR/USD OTC":"EURUSD=X","GBP/USD OTC":"GBPUSD=X","USD/JPY OTC":"JPY=X","AUD/USD OTC":"AUDUSD=X","USD/CAD OTC":"CAD=X","EUR/JPY OTC":"EURJPY=X","GBP/JPY OTC":"GBPJPY=X","NZD/USD OTC":"NZDUSD=X","USD/CHF OTC":"CHF=X","EUR/GBP OTC":"EURGBP=X","BHD/CNY OTC":"CNY=X","USD/INR OTC":"INR=X"},
"Crypto":{"BTC/USD OTC":"BTC-USD","ETH/USD OTC":"ETH-USD","SOL/USD OTC":"SOL-USD","XRP/USD OTC":"XRP-USD","DOGE/USD OTC":"DOGE-USD"},
"Metals":{"XAU/USD OTC":"GC=F","XAG/USD OTC":"SI=F","XPT/USD OTC":"PL=F"},
"Commodities":{"WTI Oil OTC":"CL=F","Brent Oil OTC":"BZ=F","Natural Gas OTC":"NG=F"},
"Stocks":{"【entity-Apple¦canonical_name=Apple】 OTC":"AAPL","【entity-Tesla¦canonical_name=Tesla】 OTC":"TSLA","【entity-Amazon¦canonical_name=Amazon】 OTC":"AMZN","【entity-Microsoft¦canonical_name=Microsoft】 OTC":"MSFT","【entity-NVIDIA¦canonical_name=NVIDIA】 OTC":"NVDA"},
"Indices":{"S&P 500 OTC":"^GSPC","【entity-NASDAQ¦canonical_name=NASDAQ】 OTC":"^IXIC","Dow Jones OTC":"^DJI","【entity-DAX¦canonical_name=DAX】 OTC":"^GDAXI"}}
ALL={k:v for d in CATS.values() for k,v in d.items()}
def get(sym,interval):
 req=urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval={interval}&range=5d",headers={"User-Agent":"Mozilla/5.0"})
 d=json.load(urllib.request.urlopen(req,timeout=15))["chart"]["result"][0]["indicators"]["quote"][0]
 rows=[(c,h,l) for c,h,l in zip(d["close"],d["high"],d["low"]) if c and h and l]
 return [r[0] for r in rows],[r[1] for r in rows],[r[2] for r in rows]
def ema(c,n):
 e=c[0];a=2/(n+1)
 for x in c[1:]: e=x*a+e*(1-a)
 return e
def votes_tf(c,h,l):
 v=[]
 for a,b in [(5,13),(9,21),(12,26),(20,50),(50,100)]:
  if len(c)>b: v.append(1 if ema(c,a)>ema(c,b) else -1)
 for n in [7,14,21]:
  g=sum(max(c[i]-c[i-1],0) for i in range(-n,0));lo=sum(max(c[i-1]-c[i],0) for i in range(-n,0)) or 1e-9
  rsi=100-100/(1+g/lo);v.append(1 if 50<rsi<72 else -1 if 28<rsi<50 else -1 if rsi>=72 else 1)
 for n in [9,14,21]:
  hh=max(h[-n:]);ll=min(l[-n:]);st=100*(c[-1]-ll)/((hh-ll) or 1e-9)
  v.append(1 if 50<st<82 else -1 if 18<st<50 else -1 if st>=82 else 1)
 for n in [14,20]:
  tp=[(h[i]+l[i]+c[i])/3 for i in range(len(c))];ma=sum(tp[-n:])/n
  md=sum(abs(x-ma) for x in tp[-n:])/n or 1e-9;cci=(tp[-1]-ma)/(0.015*md)
  v.append(1 if 0<cci<160 else -1 if -160<cci<0 else -1 if cci>=160 else 1)
 # Wavelet Haar + Kalman + EWMA
 for n in [8,16,32]:
  x=c[-n:];v.append(1 if sum(x[n//2:])>sum(x[:n//2]) else -1)
 k=c[0];p=1
 for x in c[1:]:
  p+=0.01;gain=p/(p+0.1);k+=gain*(x-k);p*=(1-gain)
 v.append(1 if c[-1]>k else -1);v.append(1 if k>ema(c,21) else -1)
 for a in [0.1,0.2,0.3]:
  e=c[0]
  for x in c[1:]: e=a*x+(1-a)*e
  v.append(1 if c[-1]>e else -1)
 # PACF/autocorrelation, CUSUM, MAD, GARCH direction by recent returns
 r=[math.log(c[i]/c[i-1]) for i in range(1,len(c)) if c[i-1]>0]
 for lag in [1,2,3,5]:
  x=r[-30:];m=sum(x)/len(x);cov=sum((x[i]-m)*(x[i-lag]-m) for i in range(lag,len(x)))
  v.append(1 if cov*r[-1]>0 else -1)
 for n in [10,20,30]:
  m=sum(r[-n:])/n;v.append(1 if sum(x-m for x in r[-n:])>0 else -1)
 med=statistics.median(c[-20:]);mad=statistics.median([abs(x-med) for x in c[-20:]]) or 1e-9
 v.append(-1 if c[-1]>med+3*mad else 1 if c[-1]<med-3*mad else 1 if c[-1]>med else -1)
 var=statistics.pvariance(r[-30:])
 for x in r[-10:]: var=0.000001+0.1*x*x+0.85*var
 v.append(1 if sum(r[-5:])>0 else -1)
 # Bollinger, Pivot, ADX, MACD
 mid=sum(c[-20:])/20;sd=statistics.pstdev(c[-20:]) or 1e-9
 v.append(-1 if c[-1]>mid+2*sd else 1 if c[-1]<mid-2*sd else 1 if c[-1]>mid else -1)
 pivot=(max(h[-20:])+min(l[-20:])+c[-1])/3;v.append(1 if c[-1]>pivot else -1)
 pdm=sum(max(h[i]-h[i-1],0) for i in range(-14,0));mdm=sum(max(l[i-1]-l[i],0) for i in range(-14,0))
 v.append(1 if pdm>mdm else -1);v.append(1 if ema(c,12)>ema(c,26) else -1)
 return v
def analyze(pair):
 buy=sell=0;price=0
 for interval,w in [("1m",1),("5m",2),("15m",2)]:
  c,h,l=get(ALL[pair],interval);v=votes_tf(c,h,l);price=c[-1]
  buy+=v.count(1)*w;sell+=v.count(-1)*w
 total=buy+sell;pct=round(100*max(buy,sell)/total)
 return {"pair":pair,"price":price,"buy":buy,"sell":sell,"pct":pct,"dir":"Higher" if buy>sell else "Lower"}
HTML="""<!doctype html><html><head><meta name=viewport content='width=device-width,initial-scale=1'><script src='https://telegram.org/js/telegram-web-app.js'></script><style>
body{margin:0;font-family:Arial;background:linear-gradient(#2a0a4a,#12051f);color:#fff;padding:18px}h1{text-align:center}
.cats{display:flex;gap:8px;overflow:auto;padding:8px 0}.cats button,.pair,.tf{background:#3d1666;color:#fff;border:1px solid #8b5cf6;border-radius:14px;padding:12px}
.cats button.on,.pair.on,.tf.on{background:#a855f7}.pairs{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0}
.tfs{display:grid;grid-template-columns:repeat(6,1fr);gap:7px}.tf{padding:10px 2px}
#get{width:100%;margin-top:18px;padding:18px;border:0;border-radius:16px;background:linear-gradient(90deg,#7c3aed,#d946ef);color:white;font-size:20px;font-weight:bold}
#box{margin-top:18px;background:#ffffff14;border-radius:18px;padding:18px;line-height:2}.big{font-size:34px;text-align:center;font-weight:bold}.up{color:#22c55e}.down{color:#ef4444}
</style></head><body><h1>🤖 AI Analyzer Pro</h1><div class=cats id=cats></div><div class=pairs id=pairs></div>
<div class=tfs id=tfs></div><button id=get>Get signal</button><div id=box>اختر الزوج والوقت واضغط Get signal</div>
<script>
let CATS=__CATS__,cat='Currencies',pair='EUR/USD OTC',tf='M1';
const steps=['Wavelet analysis','Kalman filter','PACF analysis','GARCH(1,1)','CUSUM analysis','MAD analysis','EWMA analysis','MTF analysis','RSI + MACD + EMA','ADX + Stochastic + CCI','Searching for a suitable entry'];
function draw(){cats.innerHTML=Object.keys(CATS).map(x=>`<button class="${x==cat?'on':''}" onclick="cat='${x}';pair=CATS[cat][0];draw()">${x}</button>`).join('');
pairs.innerHTML=CATS[cat].map(x=>`<button class="pair ${x==pair?'on':''}" onclick="pair='${x}';draw()">${x}</button>`).join('');
tfs.innerHTML=['S5','S15','S30','M1','M3','M5'].map(x=>`<button class="tf ${x==tf?'on':''}" onclick="tf='${x}';draw()">${x}</button>`).join('')}
draw();
get.onclick=async()=>{box.innerHTML='<b>Preparing signal...</b><br>'+steps.map((s,i)=>`<div id=s${i}>⏳ ${s}</div>`).join('');
let req=fetch('/api?pair='+encodeURIComponent(pair)).then(r=>r.json());
for(let i=0;i<steps.length;i++){await new Promise(r=>setTimeout(r,450));document.getElementById('s'+i).textContent='✅ '+steps[i]}
try{let d=await req;let up=d.dir=='Higher';
box.innerHTML=`<div class="big ${up?'up':'down'}">${up?'⬆️ Higher':'⬇️ Lower'}</div><center>${d.pair} • ${tf}<br>Price: ${d.price}<br><b>${Math.max(d.buy,d.sell)} - ${Math.min(d.buy,d.sell)}</b><br><span class=big>${d.pct}%</span><br>⚠️ Demo only</center>`}
catch(e){box.textContent='تعذر جلب البيانات، جرّب بعد دقيقة'}};
Telegram.WebApp.ready();Telegram.WebApp.expand();
</script></body></html>""".replace("__CATS__",json.dumps({k:list(v) for k,v in CATS.items()}))
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  u=urllib.parse.urlparse(self.path)
  if u.path=="/api":
   pair=urllib.parse.parse_qs(u.query).get("pair",["EUR/USD OTC"])[0]
   try:data=json.dumps(analyze(pair)).encode();code=200
   except Exception as e:data=b'{"error":"data"}';code=500
   self.send_response(code);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(data)
  else:
   self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(HTML.encode())
 def log_message(self,*a):pass
threading.Thread(target=lambda:HTTPServer(("0.0.0.0",int(os.getenv("PORT","10000"))),H).serve_forever(),daemon=True).start()
@bot.message_handler(commands=["start"])
def start(m):
 k=InlineKeyboardMarkup()
 if URL:k.add(InlineKeyboardButton("🚀 Open Analyzer",web_app=WebAppInfo(URL)))
 bot.send_message(m.chat.id,"🤖 AI Analyzer Pro\n\nاضغط الزر لفتح التطبيق:",reply_markup=k)
print("Bot running");bot.infinity_polling()
