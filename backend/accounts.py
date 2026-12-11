import os, sqlite3, hashlib, secrets, time
from contextlib import contextmanager
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
router=APIRouter(); DATABASE=os.getenv('DATABASE_URL',''); PG=DATABASE.startswith('postgres')
@contextmanager
def db():
    if PG:
        import psycopg
        c=psycopg.connect(DATABASE)
    else: c=sqlite3.connect(os.getenv('SQLITE_PATH','quantedge.db'),timeout=15); c.execute('BEGIN IMMEDIATE')
    try: yield c; c.commit()
    except: c.rollback(); raise
    finally: c.close()
def run(c,q,p=()): return c.execute(q.replace('?','%s') if PG else q,p)
def init():
    with db() as c:
        for q in ['CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, password TEXT NOT NULL, cash BIGINT NOT NULL)','CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users(email), expires BIGINT NOT NULL)','CREATE TABLE IF NOT EXISTS holdings (email TEXT NOT NULL REFERENCES users(email), symbol TEXT NOT NULL, qty INTEGER NOT NULL, cost BIGINT NOT NULL, PRIMARY KEY(email,symbol))','CREATE TABLE IF NOT EXISTS trades (id TEXT PRIMARY KEY,email TEXT NOT NULL REFERENCES users(email),symbol TEXT NOT NULL,side TEXT NOT NULL,qty INTEGER NOT NULL,price BIGINT NOT NULL,created BIGINT NOT NULL)','CREATE TABLE IF NOT EXISTS watchlist (email TEXT NOT NULL REFERENCES users(email),symbol TEXT NOT NULL,PRIMARY KEY(email,symbol))','CREATE INDEX IF NOT EXISTS trades_email_created ON trades(email,created)']: run(c,q)
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def password(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
class Credentials(BaseModel):
    email:str=Field(min_length=5,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$'); password:str=Field(min_length=10,max_length=128)
class Order(BaseModel):
    symbol:str=Field(pattern=r'^DEMO\d{4}$'); side:str=Field(pattern='^(buy|sell)$'); qty:int=Field(gt=0,le=10000)
def session(c,email):
    token=secrets.token_urlsafe(32); run(c,'DELETE FROM sessions WHERE expires<=?',(int(time.time()),)); run(c,'INSERT INTO sessions VALUES (?,?,?)',(digest(token),email,int(time.time())+86400)); return {'token':token,'email':email}
def user(c,auth):
    if not auth or not auth.startswith('Bearer '): raise HTTPException(401,'Sign in required')
    r=run(c,'SELECT email FROM sessions WHERE token=? AND expires>?',(digest(auth[7:]),int(time.time()))).fetchone()
    if not r: raise HTTPException(401,'Session expired')
    return r[0]
@router.post('/auth/register')
def register(a:Credentials):
    email=a.email.lower(); salt=secrets.token_hex(16); value=salt+':'+password(a.password,salt)
    with db() as c:
        if run(c,'SELECT email FROM users WHERE email=?',(email,)).fetchone(): raise HTTPException(409,'Account exists')
        run(c,'INSERT INTO users VALUES (?,?,?)',(email,value,10000000)); return session(c,email)
@router.post('/auth/login')
def login(a:Credentials):
    with db() as c:
        r=run(c,'SELECT password FROM users WHERE email=?',(a.email.lower(),)).fetchone(); salt,expected=r[0].split(':') if r else ('0'*32,'0'*128)
        if not secrets.compare_digest(password(a.password,salt),expected) or not r: raise HTTPException(401,'Invalid credentials')
        return session(c,a.email.lower())
@router.post('/auth/logout')
def logout(authorization:str|None=Header(None)):
    with db() as c:
        user(c,authorization); run(c,'DELETE FROM sessions WHERE token=?',(digest(authorization[7:]),)); return {'ok':True}
def quote(symbol):
    from main import STOCKS
    for s in STOCKS:
        if s['symbol']==symbol: return round(s['price']*100)
    raise HTTPException(404,'Unknown instrument')
@router.post('/paper/order')
def order(o:Order,authorization:str|None=Header(None)):
    price=quote(o.symbol); total=price*o.qty
    with db() as c:
        email=user(c,authorization); cash=run(c,'SELECT cash FROM users WHERE email=?'+(' FOR UPDATE' if PG else ''),(email,)).fetchone()[0]; h=run(c,'SELECT qty,cost FROM holdings WHERE email=? AND symbol=?',(email,o.symbol)).fetchone(); qty,cost=h or (0,0)
        if o.side=='buy':
            if cash<total: raise HTTPException(400,'Insufficient virtual funds')
            cash-=total; qty+=o.qty; cost+=total
        else:
            if qty<o.qty: raise HTTPException(400,'Insufficient holdings')
            cash+=total; cost=round(cost*(qty-o.qty)/qty); qty-=o.qty
        run(c,'UPDATE users SET cash=? WHERE email=?',(cash,email)); run(c,'DELETE FROM holdings WHERE email=? AND symbol=?',(email,o.symbol))
        if qty: run(c,'INSERT INTO holdings VALUES (?,?,?,?)',(email,o.symbol,qty,cost))
        run(c,'INSERT INTO trades VALUES (?,?,?,?,?,?,?)',(secrets.token_hex(16),email,o.symbol,o.side,o.qty,price,int(time.time())))
        return {'executionPrice':price/100,'cash':cash/100,'source':'synthetic reference quote, not streaming tick'}
@router.get('/paper/portfolio')
def portfolio(authorization:str|None=Header(None)):
    with db() as c:
        e=user(c,authorization); cash=run(c,'SELECT cash FROM users WHERE email=?',(e,)).fetchone()[0]/100
        holdings=[dict(symbol=s,qty=q,cost=k/100,value=quote(s)*q/100,pnl=(quote(s)*q-k)/100) for s,q,k in run(c,'SELECT symbol,qty,cost FROM holdings WHERE email=?',(e,)).fetchall()]; trades=[dict(symbol=s,side=a,qty=q,price=p/100,created=t) for s,a,q,p,t in run(c,'SELECT symbol,side,qty,price,created FROM trades WHERE email=? ORDER BY created DESC LIMIT 100',(e,)).fetchall()]; equity=cash+sum(h['value'] for h in holdings)
        return dict(cash=cash,equity=equity,pnl=equity-100000,holdings=holdings,trades=trades,source='synthetic reference quotes')
@router.get('/account/watchlist')
def watchlist(authorization:str|None=Header(None)):
    with db() as c: return [x[0] for x in run(c,'SELECT symbol FROM watchlist WHERE email=?',(user(c,authorization),)).fetchall()]
@router.post('/account/watchlist/{symbol}')
def toggle(symbol:str,authorization:str|None=Header(None)):
    quote(symbol)
    with db() as c:
        e=user(c,authorization); r=run(c,'SELECT symbol FROM watchlist WHERE email=? AND symbol=?',(e,symbol)).fetchone(); run(c,'DELETE FROM watchlist WHERE email=? AND symbol=?' if r else 'INSERT INTO watchlist VALUES (?,?)',(e,symbol)); return {'saved':not bool(r)}
