import app as a
import pytest
@pytest.fixture
def client(tmp_path,monkeypatch):
 monkeypatch.setattr(a,'DB',str(tmp_path/'test.db')); a.init(); a.app.config['TESTING']=True
 return a.app.test_client()
def test_isolation(client):
 with a.db() as c:
  c.execute("INSERT INTO users VALUES(1,'a@x','x','Starter')"); c.execute("INSERT INTO users VALUES(2,'b@x','x','Starter')"); c.execute("INSERT INTO predictions(user_id,stamp,inputs,output,version) VALUES(1,'2026-11-27','[]',99,'PRIVATE')")
 with client.session_transaction() as s: s['uid']=2; s['csrf']='token'
 assert b'PRIVATE' not in client.get('/').data
 assert client.post('/actual/1',data={'csrf':'token','actual':50}).status_code==404
