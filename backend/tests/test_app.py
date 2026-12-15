from fastapi.testclient import TestClient
from app.main import create_app
from app.config import Settings
from app.pipeline import cited_items
from app.providers import safe_url


def client(tmp_path):
    return TestClient(create_app(Settings(db=str(tmp_path/'test.db'),secret='test-secret-'*5,demo=True)))


def register(c,email='one@example.com'):
    r=c.post('/api/auth/register',json={'email':email,'password':'long-password-123'})
    assert r.status_code==201
    return {'Authorization':'Bearer '+r.json()['token']}


def test_full_research_flow(tmp_path):
    with client(tmp_path) as c:
        auth=register(c)
        assert c.get('/api/health').json()['demo'] is True
        r=c.post('/api/research',headers=auth,json={'topic':'Battery research','depth':3})
        assert r.status_code==202
        jid=r.json()['id']; detail=c.get('/api/research/'+jid,headers=auth).json()
        assert detail['status']=='completed'
        assert detail['result']['demo'] is True
        assert len(detail['result']['sources'])==3
        assert detail['result']['sections'][0]['source_ids']==['S1','S2']
        report=c.get('/api/research/'+jid+'/export',headers=auth)
        assert report.status_code==200
        assert 'DEMO' in report.text
        assert '[S1]' in report.text
        assert len(c.get('/api/research',headers=auth).json())==1
        assert c.delete('/api/research/'+jid,headers=auth).status_code==204
        assert c.get('/api/research/'+jid,headers=auth).status_code==404


def test_auth_and_isolation(tmp_path):
    with client(tmp_path) as c:
        a=register(c); b=register(c,'two@example.com')
        assert c.get('/api/research').status_code==401
        assert c.get('/api/research',headers={'Authorization':'Bearer invalid'}).status_code==401
        assert c.post('/api/auth/login',json={'email':'one@example.com','password':'wrong-password'}).status_code==401
        assert c.post('/api/auth/login',json={'email':'one@example.com','password':'long-password-123'}).status_code==200
        assert c.post('/api/auth/register',json={'email':'one@example.com','password':'long-password-123'}).status_code==409
        jid=c.post('/api/research',headers=a,json={'topic':'Private topic'}).json()['id']
        assert c.get('/api/research/'+jid,headers=b).status_code==404
        assert c.get('/api/research/'+jid+'/export',headers=b).status_code==404
        assert c.delete('/api/research/'+jid,headers=b).status_code==404
        assert c.get('/api/research',headers=b).json()==[]
        assert c.post('/api/research',headers=a,json={'topic':'test','depth':99}).status_code==422


def test_citations_and_urls():
    assert safe_url('javascript:alert(1)') is None
    assert safe_url('https://user:pass@example.com') is None
    assert safe_url('https://example.com/a#b')=='https://example.com/a'
    assert cited_items([{'text':'bad','source_ids':['S99']},{'text':'good','source_ids':['S1','S99','S1']}],{'S1'})==[{'text':'good','source_ids':['S1']}]
    assert cited_items([{'text':'no ids','source_ids':[]}],{'S1'})==[]


def test_provider_failure(tmp_path):
    from app.providers import DemoProviders, ProviderError
    class Broken(DemoProviders):
        async def search(self,query): raise ProviderError('search failed')
    with TestClient(create_app(Settings(db=str(tmp_path/'broken.db'),demo=True),Broken())) as c:
        auth=register(c)
        jid=c.post('/api/research',headers=auth,json={'topic':'Broken search'}).json()['id']
        detail=c.get('/api/research/'+jid,headers=auth).json()
        assert detail['status']=='failed' and detail['result'] is None
        assert c.get('/api/research/'+jid+'/export',headers=auth).status_code==409
