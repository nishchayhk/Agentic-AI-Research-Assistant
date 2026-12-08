import logging, secrets, sqlite3, re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from .config import Settings
from .store import Store
from .providers import Providers, DemoProviders, ProviderError
from .pipeline import research

log=logging.getLogger(__name__)
ph=PasswordHasher()
DUMMY_HASH=ph.hash('not-a-real-password')
security=HTTPBearer(auto_error=False)

class Credentials(BaseModel):
    email: str=Field(min_length=5,max_length=254)
    password: str=Field(min_length=10,max_length=128)

class ResearchRequest(BaseModel):
    topic: str=Field(min_length=3,max_length=500)
    depth: int=Field(default=3,ge=1,le=5)


def markdown(result):
    lines=[f'# {result["topic"]}', '', result['summary'], '']
    if result['demo']: lines+=['**DEMO: synthetic data only.**','']
    for sec in result['sections']:
        lines += ['## '+sec['title'],'',sec['text']+' '+ ' '.join(f'[{i}]' for i in sec['source_ids']),'']
    lines+=['## Limitations','']+['- '+x for x in result['limitations']]+['','## Sources','']
    lines += [f'- [{s["id"]}] {s["title"]}: {s["url"]}' for s in result['sources']]
    return '\n'.join(lines)+'\n'


def create_app(settings=None,provider=None):
    cfg=settings or Settings(); secret=cfg.secret or secrets.token_urlsafe(48)
    if cfg.secret and len(cfg.secret)<32: raise RuntimeError('JWT_SECRET must be at least 32 characters')
    @asynccontextmanager
    async def lifespan(app):
        app.state.store=Store(cfg.db)
        yield
    app=FastAPI(title='Research Agent API',version='1.0.0',lifespan=lifespan)
    app.add_middleware(CORSMiddleware,allow_origins=cfg.origins.split(','),allow_methods=['GET','POST','DELETE'],allow_headers=['Authorization','Content-Type'])
    provider=provider or (DemoProviders() if cfg.demo else Providers(cfg))
    def db(): return app.state.store
    def token(uid): return jwt.encode({'sub':uid,'exp':datetime.now(timezone.utc)+timedelta(hours=8),'iat':datetime.now(timezone.utc),'iss':'research-agent'},secret,algorithm='HS256')
    def current(auth: HTTPAuthorizationCredentials|None=Depends(security)):
        if not auth: raise HTTPException(401,'Authentication required')
        try:
            uid=jwt.decode(auth.credentials,secret,algorithms=['HS256'],issuer='research-agent',options={'require':['exp','sub','iat','iss']})['sub']
            user=db().user_id(uid)
            if user is None: raise ValueError('unknown user')
        except (jwt.PyJWTError,ValueError): raise HTTPException(401,'Invalid or expired session')
        return user
    def normalize(email):
        email=email.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise HTTPException(422,'Enter a valid email address')
        return email
    @app.get('/api/health')
    def health(): return {'status':'ok','demo':cfg.demo,'model':cfg.model}
    @app.post('/api/auth/register',status_code=201)
    def register(body:Credentials):
        email=normalize(body.email)
        try: uid=db().create_user(email,ph.hash(body.password))
        except sqlite3.IntegrityError: raise HTTPException(409,'Account already exists')
        return {'token':token(uid),'email':email}
    @app.post('/api/auth/login')
    def login(body:Credentials):
        user=db().user(normalize(body.email))
        try: valid=ph.verify(user['password'] if user else DUMMY_HASH,body.password)
        except VerificationError: valid=False
        if not user or not valid: raise HTTPException(401,'Invalid credentials')
        return {'token':token(user['id']),'email':user['email']}
    async def run(jid,topic,depth):
        try:
            db().update(jid,'running','Starting research')
            result=await research(topic,depth,provider,lambda stage: db().update(jid,'running',stage),cfg.demo)
            db().update(jid,'completed','Report ready',result=result)
        except ProviderError as e: db().update(jid,'failed','Research failed',error=str(e))
        except Exception:
            log.exception('Research failed: %s',jid)
            db().update(jid,'failed','Research failed',error='Unexpected failure; inspect server logs.')
    @app.post('/api/research',status_code=202)
    def start(body:ResearchRequest,bg:BackgroundTasks,user=Depends(current)):
        topic=body.topic.strip()
        if len(topic)<3: raise HTTPException(422,'Topic is too short')
        jid=db().create_job(user['id'],topic,body.depth,cfg.max_jobs)
        if not jid: raise HTTPException(429,'Research queue is full. Try again later.')
        bg.add_task(run,jid,topic,body.depth)
        return {'id':jid,'status':'queued'}
    @app.get('/api/research')
    def history(user=Depends(current)): return db().list(user['id'])
    @app.get('/api/research/{jid}')
    def detail(jid:str,user=Depends(current)):
        job=db().get(user['id'],jid)
        if not job: raise HTTPException(404,'Research not found')
        return job
    @app.get('/api/research/{jid}/export')
    def export(jid:str,user=Depends(current)):
        job=db().get(user['id'],jid)
        if not job: raise HTTPException(404,'Research not found')
        if job['status']!='completed': raise HTTPException(409,'Report not ready')
        return Response(markdown(job['result']),media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="research-report.md"'})
    @app.delete('/api/research/{jid}',status_code=204)
    def delete(jid:str,user=Depends(current)):
        if not db().get(user['id'],jid): raise HTTPException(404,'Research not found')
        if not db().delete(user['id'],jid): raise HTTPException(409,'Cannot delete active research')
        return Response(status_code=204)
    return app

app=create_app()
