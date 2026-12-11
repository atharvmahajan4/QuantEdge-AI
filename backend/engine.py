import random, math
from datetime import datetime, timezone, timedelta
from statistics import mean, pstdev

def generate_universe(n=5500):
    rng=random.Random(42)
    sectors=['Technology','Banking','Energy','Healthcare','Consumer','Industrial','Materials','Utilities']
    return [dict(symbol=f'DEMO{i+1:04}',name=f'Synthetic Company {i+1}',sector=sectors[i%len(sectors)],price=round(rng.uniform(25,5000),2),change=round(rng.uniform(-5,5),2),volume=rng.randint(1000,9000000),pe=round(rng.uniform(4,65),2),roe=round(rng.uniform(-5,30),2),marketCap=round(rng.uniform(100,200000),2)) for i in range(n)]

def history(symbol, n=180):
    rng=random.Random(symbol); price=rng.uniform(80,500); out=[]
    today=datetime.now(timezone.utc).date()
    for i in range(n):
        o=price; price=max(1,o*(1+rng.gauss(0,.018))); h=max(o,price)*(1+rng.random()*.012); l=min(o,price)*(1-rng.random()*.012)
        out.append(dict(time=(today-timedelta(days=n-i)).isoformat(),open=round(o,2),high=round(h,2),low=round(l,2),close=round(price,2),volume=rng.randint(10000,1000000)))
    return out

def risk(candles):
    returns=[b['close']/a['close']-1 for a,b in zip(candles,candles[1:])]
    sigma=pstdev(returns); avg=mean(returns); z=(returns[-1]-avg)/sigma if sigma else 0
    peak=0; drawdown=0
    for c in candles:
        peak=max(peak,c['close']); drawdown=min(drawdown,c['close']/peak-1)
    return dict(annualizedVolatility=round(sigma*math.sqrt(252)*100,2),maxDrawdown=round(drawdown*100,2),latestReturnZ=round(z,2),anomaly=abs(z)>=3,method='Daily return population standard deviation × sqrt(252); peak-to-trough drawdown; absolute z-score ≥ 3. Synthetic calendar-day series; annualization is illustrative.')
