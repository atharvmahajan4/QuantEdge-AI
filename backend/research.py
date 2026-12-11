from fastapi import APIRouter,HTTPException,Query
from engine import history,risk
router=APIRouter()
def candles(symbol):
    from main import SYMBOLS
    if symbol not in SYMBOLS: raise HTTPException(404,'Unknown synthetic instrument')
    return history(symbol)
@router.get('/research/{symbol}')
def research(symbol:str):
    c=candles(symbol); r=risk(c); prices=[x['close'] for x in c]; sma=sum(prices[-20:])/20
    return {'source':'synthetic historical data','summary':f'Latest close {prices[-1]:.2f} is {100*(prices[-1]/sma-1):.2f}% relative to its 20-period average. Annualized volatility is {r["annualizedVolatility"]}%.','risk':r,'method':'Deterministic statistical research, not generative AI or investment advice'}
@router.get('/backtest/{symbol}')
def backtest(symbol:str,fast:int=Query(10,ge=2,le=60),slow:int=Query(30,ge=3,le=120),fee_bps:int=Query(10,ge=0,le=100)):
    if fast>=slow: raise HTTPException(400,'Fast window must be shorter')
    c=candles(symbol); closes=[x['close'] for x in c]; cash=100000.; shares=0.; fee=fee_bps/10000; points=[]; trades=0
    for i in range(slow,len(c)):
        signal=sum(closes[i-fast:i])/fast>sum(closes[i-slow:i])/slow; p=c[i]['open']
        if signal and not shares: shares=cash/(p*(1+fee)); cash=0; trades+=1
        elif not signal and shares: cash=shares*p*(1-fee); shares=0; trades+=1
        points.append({'time':c[i]['time'],'equity':round(cash+shares*c[i]['close'],2)})
    return {'source':'synthetic historical data','returnPct':round((points[-1]['equity']/100000-1)*100,2),'trades':trades,'feeBps':fee_bps,'equity':points,'method':'Prior closes generate signal; next open executes; marked to last close; no slippage beyond fees.'}
@router.get('/ml/{symbol}')
def ml(symbol:str):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score,balanced_accuracy_score
    c=candles(symbol); p=[x['close'] for x in c]; ret=[b/a-1 for a,b in zip(p,p[1:])]; x=[ret[i-5:i] for i in range(5,len(ret))]; y=[int(ret[i]>0) for i in range(5,len(ret))]; split=int(len(y)*.75)
    if len(set(y[:split]))<2: raise HTTPException(422,'Insufficient class variation')
    model=LogisticRegression(max_iter=500).fit(x[:split],y[:split]); pred=model.predict(x[split:])
    return {'source':'synthetic history only','model':'Logistic regression, five lagged returns','accuracy':accuracy_score(y[split:],pred),'balancedAccuracy':balanced_accuracy_score(y[split:],pred),'testSamples':len(pred),'baselineAccuracy':max(sum(y[split:]),len(pred)-sum(y[split:]))/len(pred),'upProbability':float(model.predict_proba([ret[-5:]])[0][1]),'warning':'Uncalibrated model probability; chronological holdout; not validated on actual market data.'}
