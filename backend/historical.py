import csv, io, math
from datetime import date
from statistics import mean, pstdev
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
router=APIRouter()

class Request(BaseModel):
    symbol:str=Field(min_length=1,max_length=30,pattern=r'^[A-Za-z0-9_.:-]+$')
    csv_text:str=Field(min_length=20,max_length=1000000)
    fast:int=Field(default=10,ge=2,le=60)
    slow:int=Field(default=30,ge=3,le=120)
    fee_bps:int=Field(default=10,ge=0,le=100)
    source:str=Field(min_length=1,max_length=200)

def parse(text):
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    if not reader.fieldnames: raise ValueError('Missing CSV header')
    keys={k.strip().lower():k for k in reader.fieldnames}
    if 'date' not in keys and 'time' in keys: keys['date']=keys['time']
    required=('date','open','high','low','close','volume')
    if not all(k in keys for k in required): raise ValueError('Required columns: Date, Open, High, Low, Close, Volume')
    rows=[]
    for raw in reader:
        if len(rows)>=5000: raise ValueError('Maximum 5000 daily bars')
        d=date.fromisoformat(raw[keys['date']].strip())
        o,h,l,c,v=[float(raw[keys[k]]) for k in required[1:]]
        if not all(math.isfinite(x) and abs(x)<=1e15 for x in (o,h,l,c,v)) or min(o,h,l,c)<=0 or v<0 or l>min(o,c) or h<max(o,c): raise ValueError('Invalid OHLCV values')
        rows.append(dict(time=d.isoformat(),open=o,high=h,low=l,close=c,volume=v))
    rows.sort(key=lambda r:r['time'])
    if len({r['time'] for r in rows})!=len(rows): raise ValueError('Duplicate dates')
    return rows

def calculate(rows,fast,slow,fee_bps):
    if fast>=slow or len(rows)<max(51,slow+1): raise ValueError('Need fast < slow and at least max(51, slow+1) daily bars')
    prices=[r['close'] for r in rows]; ret=[b/a-1 for a,b in zip(prices,prices[1:])]
    sigma=pstdev(ret); peak=prices[0]; dd=0
    ema=prices[0]; ema12=ema26=prices[0]; signal=0; indicators=[]
    cash=100000.; shares=0; fee=fee_bps/10000; curve=[]; trades=0
    for i,p in enumerate(prices):
        peak=max(peak,p); dd=min(dd,p/peak-1)
        ema+=2/21*(p-ema); ema12+=2/13*(p-ema12); ema26+=2/27*(p-ema26)
        macd=ema12-ema26; signal+=2/10*(macd-signal)
        a=prices[max(0,i-19):i+1]; m=mean(a); sd=pstdev(a)
        changes=[prices[j]-prices[j-1] for j in range(max(1,i-13),i+1)]
        gains=sum(max(0,x) for x in changes); losses=sum(max(0,-x) for x in changes)
        rsi=100*gains/(gains+losses) if gains+losses else 50
        indicators.append(dict(sma20=m if i>=19 else None,sma50=mean(prices[i-49:i+1]) if i>=49 else None,ema20=ema,upper=m+2*sd if i>=19 else None,lower=m-2*sd if i>=19 else None,rsi=rsi if i>=14 else None,macd=macd,signal=signal))
        if i>=slow:
            long=mean(prices[i-fast:i])>mean(prices[i-slow:i]); op=rows[i]['open']
            if long and shares==0: shares=cash/(op*(1+fee)); cash=0; trades+=1
            elif not long and shares: cash=shares*op*(1-fee); shares=0; trades+=1
            curve.append(dict(time=rows[i]['time'],equity=round(cash+shares*p,2),benchmark=round(100000*p/rows[slow]['open'],2)))
    return dict(candles=rows,indicators=indicators,curve=curve,metrics=dict(bars=len(rows),lastClose=prices[-1],annualizedVolatility=sigma*math.sqrt(252)*100,maxDrawdown=dd*100,returnPct=(curve[-1]['equity']/100000-1)*100,benchmarkPct=(curve[-1]['benchmark']/100000-1)*100,trades=trades,latestReturnZ=(ret[-1]-mean(ret))/sigma if sigma else 0),method='Daily observations; 252-session volatility assumption; simple 14-period RSI; prior-close SMA signals executed next open; fractional shares; fees per trade; no slippage, taxes or dividends; unadjusted corporate actions can distort results.')

@router.post('/historical/analyze')
def analyze(req:Request):
    try:
        result=calculate(parse(req.csv_text),req.fast,req.slow,req.fee_bps)
        return dict(symbol=req.symbol.upper(),source=req.source,provenance='User-supplied historical dataset, authenticity not independently verified',**result)
    except (ValueError,TypeError,KeyError,OverflowError,csv.Error) as e:
        raise HTTPException(422,str(e))
