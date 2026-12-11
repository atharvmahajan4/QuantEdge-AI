import json, time, secrets
from fastapi import APIRouter, Header
from pydantic import BaseModel, Field
from accounts import db,run,user,quote
router=APIRouter()
def initialize():
    with db() as c:
        run(c,'CREATE TABLE IF NOT EXISTS screeners (id TEXT PRIMARY KEY,email TEXT NOT NULL REFERENCES users(email),name TEXT NOT NULL,criteria TEXT NOT NULL)')
        run(c,'CREATE TABLE IF NOT EXISTS alerts (id TEXT PRIMARY KEY,email TEXT NOT NULL REFERENCES users(email),symbol TEXT NOT NULL,direction TEXT NOT NULL,target BIGINT NOT NULL,triggered BIGINT)')
        run(c,'CREATE INDEX IF NOT EXISTS screeners_email ON screeners(email)')
        run(c,'CREATE INDEX IF NOT EXISTS alerts_email ON alerts(email)')
class Screen(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    query:str=Field(default='',max_length=100)
    sector:str=Field(default='All',max_length=80)
    maxPe:float=Field(default=65,ge=0,le=1000)
class Alert(BaseModel):
    symbol:str=Field(pattern=r'^DEMO\d{4}$')
    direction:str=Field(pattern='^(above|below)$')
    target:float=Field(gt=0,le=10000000)
@router.get('/account/screeners')
def screens(authorization:str|None=Header(None)):
    with db() as c:
        return [dict(id=i,name=n,**json.loads(v)) for i,n,v in run(c,'SELECT id,name,criteria FROM screeners WHERE email=?',(user(c,authorization),)).fetchall()]
@router.post('/account/screeners')
def save(s:Screen,authorization:str|None=Header(None)):
    with db() as c:
        e=user(c,authorization); i=secrets.token_hex(16)
        run(c,'INSERT INTO screeners VALUES (?,?,?,?)',(i,e,s.name,json.dumps(s.model_dump(exclude={'name'}))))
        return {'id':i}
@router.delete('/account/screeners/{i}')
def delete_screen(i:str,authorization:str|None=Header(None)):
    with db() as c: run(c,'DELETE FROM screeners WHERE id=? AND email=?',(i,user(c,authorization)))
    return {'ok':True}
@router.post('/account/alerts')
def add_alert(a:Alert,authorization:str|None=Header(None)):
    quote(a.symbol)
    with db() as c:
        i=secrets.token_hex(16);run(c,'INSERT INTO alerts VALUES (?,?,?,?,?,?)',(i,user(c,authorization),a.symbol,a.direction,round(a.target*100),None));return {'id':i}
@router.get('/account/alerts')
def alerts(authorization:str|None=Header(None)):
    with db() as c:
        e=user(c,authorization); result=[]
        for i,s,d,t,h in run(c,'SELECT id,symbol,direction,target,triggered FROM alerts WHERE email=?',(e,)).fetchall():
            p=quote(s)
            if h is None and (p>=t if d=='above' else p<=t):
                h=int(time.time());run(c,'UPDATE alerts SET triggered=? WHERE id=?',(h,i))
            result.append(dict(id=i,symbol=s,direction=d,target=t/100,triggered=h,referencePrice=p/100))
        return result
@router.delete('/account/alerts/{i}')
def delete_alert(i:str,authorization:str|None=Header(None)):
    with db() as c: run(c,'DELETE FROM alerts WHERE id=? AND email=?',(i,user(c,authorization)))
    return {'ok':True}
