import os
import tempfile
os.environ['SQLITE_PATH']=tempfile.mktemp(suffix='.db')
os.environ.pop('DATABASE_URL',None)
from fastapi.testclient import TestClient
from main import app
def test_workflow():
    with TestClient(app) as c:
        assert c.get('/').status_code==200
        assert len(c.get('/stocks').json()['records'])==5500
        assert c.get('/stocks/DEMO0001/history').status_code==200
        a=c.post('/auth/register',json={'email':'test@example.com','password':'long-test-password'})
        assert a.status_code==200
        h={'Authorization':'Bearer '+a.json()['token']}
        assert c.post('/paper/order',json={'symbol':'DEMO0001','side':'buy','qty':1},headers=h).status_code==200
        assert len(c.get('/paper/portfolio',headers=h).json()['holdings'])==1
        assert c.get('/backtest/DEMO0001').status_code==200
        assert c.get('/ml/DEMO0001').status_code==200
