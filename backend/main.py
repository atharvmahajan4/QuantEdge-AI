import asyncio, random, os
from datetime import datetime, timezone
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from engine import generate_universe, history, risk
from collections import OrderedDict
from time import monotonic
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

app=FastAPI(title='QuantEdge AI API',version='0.2.0')
app.add_middleware(CORSMiddleware,allow_origins=os.getenv('CORS_ORIGINS','http://localhost:3000').split(','),allow_methods=['GET','POST','DELETE'],allow_headers=['*'])
STOCKS=generate_universe(); SYMBOLS={s['symbol'] for s in STOCKS}
def timestamp(): return datetime.now(timezone.utc).isoformat()
@app.get('/health')
def health(): return {'status':'ok','mode':'simulation'}
@app.get('/stocks')
def stocks(): return {'source':'synthetic dataset — not market data','asOf':timestamp(),'records':STOCKS}
@app.get('/stocks/{symbol}/history')
def get_history(symbol:str):
    if symbol not in SYMBOLS: raise HTTPException(404,'Unknown synthetic symbol')
    candles=history(symbol); return {'source':'synthetic history','candles':candles,'risk':risk(candles)}
@app.websocket('/stream')
async def stream(ws:WebSocket):
    allowed=os.getenv('CORS_ORIGINS','http://localhost:3000').split(',')
    if ws.headers.get('origin') not in allowed and ws.headers.get('origin') not in ('http://'+ws.headers.get('host',''),'https://'+ws.headers.get('host','')): await ws.close(code=1008); return
    await ws.accept(); prices={s['symbol']:s['price'] for s in STOCKS}; rng=random.Random()
    try:
        while True:
            updates=[]
            for s in rng.sample(STOCKS,60):
                sym=s['symbol']; prices[sym]=round(max(.01,prices[sym]*(1+rng.uniform(-.003,.003))),2)
                updates.append({'symbol':sym,'price':prices[sym],'change':round((prices[sym]/s['price']-1)*100+s['change'],2)})
            await ws.send_json({'source':'simulation','asOf':timestamp(),'updates':updates}); await asyncio.sleep(1)
    except (WebSocketDisconnect, RuntimeError): return

from historical import router as historical_router
app.include_router(historical_router)
from accounts import router as accounts_router, init
from research import router as research_router
from market import router as market_router
from features import router as features_router, initialize as initialize_features
app.include_router(accounts_router); app.include_router(research_router); app.include_router(market_router); app.include_router(features_router)
@app.on_event('startup')
def initialize_accounts():
    init(); initialize_features()

WEB=Path(__file__).parent/'web'
app.mount('/ui',StaticFiles(directory=WEB),name='browser-ui')
@app.get('/',include_in_schema=False)
def browser(): return FileResponse(WEB/'market.html',headers={'Cache-Control':'no-store'})
@app.get('/market-dashboard',include_in_schema=False)
def market_dashboard(): return browser()
@app.get('/lab',include_in_schema=False)
def lab(): return FileResponse(WEB/'index.html',headers={'Cache-Control':'no-store'})
@app.get('/engineering-test',include_in_schema=False)
def engineering_test():
    if os.getenv('ENABLE_SYNTHETIC_LAB','false').lower()!='true': raise HTTPException(404,'Synthetic test workspace disabled')
    return FileResponse(WEB/'index.html',headers={'Cache-Control':'no-store'})

# Bounded single-instance rate limiter for expensive endpoints.
buckets=OrderedDict()
@app.middleware('http')
async def secure_response(request,call_next):
    path=request.url.path
    if path.startswith(('/auth/','/ml/','/market/','/historical/')):
        key=(request.client.host if request.client else 'unknown',path.split('/')[1])
        now=monotonic(); start,count=buckets.get(key,(now,0))
        if now-start>=60: start,count=now,0
        buckets[key]=(start,count+1); buckets.move_to_end(key)
        if len(buckets)>4096: buckets.popitem(last=False)
        if count>=15: return JSONResponse({'detail':'Rate limit exceeded'},status_code=429,headers={'Retry-After':'60'})
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    if path.startswith(('/auth/','/account/','/paper/','/market/','/historical/')): response.headers['Cache-Control']='no-store'
    if path in ('/','/lab','/market-dashboard','/engineering-test') or path.startswith('/ui/'):
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' ws: wss:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    if path in ('/','/market-dashboard','/ui/market.html'):
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' https://s3.tradingview.com; style-src 'self' 'unsafe-inline'; frame-src https://*.tradingview.com https://*.tradingview-widget.com; connect-src 'self' https://*.tradingview.com https://*.tradingview-widget.com; img-src 'self' data: https://*.tradingview.com; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    return response
