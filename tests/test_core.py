import pytest
from core import validate,quota,drift,FIELDS
base=dict(duration=30,cuts=40,subtitles=1,hook=1,historical=55)
def test_valid(): assert validate(base)==[30,40,1,1,55]
@pytest.mark.parametrize('key,value',[('duration',0),('duration',181),('cuts',-1),('subtitles',2),('hook',3),('historical',101),('historical','nan'),('cuts','bad')])
def test_invalid(key,value):
 with pytest.raises(ValueError): validate(dict(base,**{key:value}))
def test_missing():
 with pytest.raises(ValueError): validate({})
def test_quota(): assert quota('Starter')==100 and quota('Studio')==500
def test_drift(): assert drift([[1]*5],{k:{'mean':1,'std':1} for k in FIELDS})==dict.fromkeys(FIELDS,0)
