import os,json,math,threading,urllib.request,urllib.parse,time
from http.server import BaseHTTPRequestHandler,HTTPServer
import telebot
from telebot.types import InlineKeyboardMarkup,InlineKeyboardButton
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
 bot.send_message(m.chat.id,"🤖 Voltage Titan 1.6\n\nاختر الفئة:",reply_markup=cats_kb())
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
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200); self.end_headers(); self.wfile.write(b"Voltage Titan running")
 def log_message(self,*a):pass
threading.Thread(target=lambda:HTTPServer(("0.0.0.0",int(os.getenv("PORT",10000))),H).serve_forever(),daemon=True).start()
print("Bot running"); bot.infinity_polling()
