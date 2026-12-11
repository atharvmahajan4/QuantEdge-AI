import os,httpx
from fastapi import APIRouter,HTTPException,Query
router=APIRouter()
@router.get('/market/quotes')
def quotes(instrument_key:str=Query(min_length=3,max_length=1000)):
    token=os.getenv('UPSTOX_ACCESS_TOKEN')
    if not token or os.getenv('MARKET_PUBLIC_DISPLAY_ALLOWED')!='true': raise HTTPException(503,'Market provider not configured or public display not authorized; no real quotes available')
    try:
        r=httpx.get('https://api.upstox.com/v2/market-quote/quotes',params={'instrument_key':instrument_key},headers={'Authorization':f'Bearer {token}','Accept':'application/json'},timeout=10)
        r.raise_for_status()
        return {'source':'Upstox','data':r.json().get('data',{}),'note':'Provider quote timestamps retained; verify entitlement and freshness.'}
    except (httpx.HTTPError,ValueError): raise HTTPException(502,'Market provider unavailable')

# Independently implemented quote normalization. No synthetic fallback.
UNIVERSE = [
 ('RELIANCE','Reliance Industries','Energy','NSE_EQ|INE002A01018'),
 ('TCS','Tata Consultancy Services','Technology','NSE_EQ|INE467B01029'),
 ('INFY','Infosys','Technology','NSE_EQ|INE009A01021'),
 ('HDFCBANK','HDFC Bank','Banking','NSE_EQ|INE040A01034'),
 ('ICICIBANK','ICICI Bank','Banking','NSE_EQ|INE090A01021'),
 ('SBIN','State Bank of India','Banking','NSE_EQ|INE062A01020'),
 ('ITC','ITC','Consumer','NSE_EQ|INE154A01025'),
 ('LT','Larsen & Toubro','Industrial','NSE_EQ|INE018A01030'),
]
@router.get('/market/universe')
def universe():
    from datetime import datetime,timezone
    rows=[dict(symbol=s,name=n,sector=sec,instrument_key=k,price=None,change=None,volume=None,timestamp=None) for s,n,sec,k in UNIVERSE]
    result=dict(records=rows,source='Instrument reference list',status='unconfigured',asOf=None)
    if not os.getenv('UPSTOX_ACCESS_TOKEN') or os.getenv('MARKET_PUBLIC_DISPLAY_ALLOWED')!='true':
        return result
    try:
        d=quotes(','.join(r['instrument_key'] for r in rows))['data']
        by_key={v.get('instrument_token'):v for v in d.values() if isinstance(v,dict)}
        for row in rows:
            q=by_key.get(row['instrument_key'],{})
            p=q.get('last_price'); delta=q.get('net_change')
            row.update(price=p,change=100*delta/(p-delta) if isinstance(p,(int,float)) and isinstance(delta,(int,float)) and p-delta>0 else None,volume=q.get('volume'),timestamp=q.get('timestamp'))
        result.update(source='Upstox',status='available' if any(r['price'] is not None for r in rows) else 'unavailable',asOf=datetime.now(timezone.utc).isoformat())
    except HTTPException:
        result.update(status='unavailable')
    return result
