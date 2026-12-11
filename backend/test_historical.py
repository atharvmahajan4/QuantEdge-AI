from historical import parse,calculate
from datetime import date,timedelta
import pytest
def fixture():
    return 'Date,Open,High,Low,Close,Volume\n'+'\n'.join(f'{date(2024,1,1)+timedelta(days=i)},{100+i},{102+i},{99+i},{101+i},1000' for i in range(80))
def test_history_calculation():
    r=calculate(parse(fixture()),10,30,10)
    assert r['metrics']['bars']==80
    assert r['metrics']['lastClose']==180
    assert r['metrics']['trades']==1
    assert len(r['curve'])==50
    assert r['metrics']['returnPct']>0
def test_invalid_bars():
    with pytest.raises(ValueError): parse('Date,Open,High,Low,Close,Volume\n2024-01-01,10,5,9,10,10')
def test_duplicate_dates():
    with pytest.raises(ValueError): parse('Date,Open,High,Low,Close,Volume\n2024-01-01,10,12,9,10,10\n2024-01-01,10,12,9,10,10')
