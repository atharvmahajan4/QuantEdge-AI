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
