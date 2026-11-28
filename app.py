import os,sqlite3,json,csv,io,time,secrets
from datetime import datetime,timezone
from flask import Flask,request,session,redirect,render_template_string,abort
from werkzeug.security import generate_password_hash,check_password_hash
from core import validate,quota,drift,FIELDS
app=Flask(__name__); app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
DB=os.environ.get('DB','/data/app.db'); model=None; meta=None

def db():
 c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row; return c

def init():
 with db() as c: c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,plan TEXT); CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY,user_id INTEGER,stamp TEXT,inputs TEXT,output REAL,version TEXT,actual REAL,latency REAL);')

def load():
 global model,meta
 import mlflow,mlflow.pyfunc
 mlflow.set_tracking_uri(os.environ['MLFLOW_TRACKING_URI']); client=mlflow.tracking.MlflowClient(); v=client.get_model_version_by_alias('Cynelle','champion').version
 model=mlflow.pyfunc.load_model('models:/Cynelle/'+v); meta=json.load(open('/data/model.json')); meta['version']=v

def page(body,**kw):
 return render_template_string('''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Cynelle Insight</title><style>*{box-sizing:border-box}body{margin:0;background:#f5f5fc;color:#22243c;font:15px system-ui,sans-serif}header{background:#22243c;color:white;padding:25px;position:fixed;inset:0 auto 0 0;width:230px;display:flex;flex-direction:column;gap:24px}header b{font-size:20px;letter-spacing:1px}header a{color:#e4e3ff;text-decoration:none;padding:12px;border-radius:10px;background:#ffffff0d}header a:hover{background:#ffffff22}main{margin:40px 35px 40px 265px;max-width:1200px;background:white;border:1px solid #e7e7f2;border-radius:22px;padding:32px;box-shadow:0 8px 30px #24244008}h1{font-size:32px;margin:0 0 18px}h2{margin-top:30px}p{line-height:1.6;color:#62647c}form{margin:18px 0}input,select,button{font:inherit;padding:12px;border:1px solid #dcddeb;border-radius:10px;min-width:0}input,select{background:#fafaff;color:#22243c}button{background:#6263b7;color:white;border:0;cursor:pointer;font-weight:650}button:hover{background:#494a9b}a{color:#5556a6}label{display:flex;flex-direction:column;gap:8px;font-weight:600}table{width:100%;text-align:left;border-collapse:collapse}td,th{padding:14px 8px;border-bottom:1px solid #eeeef6}td form{display:flex;gap:8px;margin:0}td input{width:100px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f5fc;padding:20px;border-radius:12px}.fields,.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:16px}.metric,.result{background:#f0efff;border:1px solid #dedcff;border-radius:15px;padding:20px}.metric strong,.result strong{display:block;font-size:30px;color:#5556a6}.metric small{display:block;color:#62647c}.quota{height:9px;background:#e6e5f4;border-radius:9px;overflow:hidden}.quota span{display:block;height:100%;background:#8586d7}.muted{font-size:13px}.auth{max-width:440px;margin:15px auto}.auth form{display:grid;gap:12px}.error{color:#a32840}.tablewrap{overflow-x:auto}@media(max-width:760px){header{position:static;width:auto;gap:12px}main{margin:16px;padding:20px}h1{font-size:25px}}</style><header><b>CYNELLE<br>INSIGHT</b><small>Predict before you publish.</small>{% if session.uid %}<a href="/">Overview / Analyze</a><a href="/monitor">Monitoring</a><a href="/logout">Log out</a>{% else %}<a href="/login">Sign in</a><a href="/register">Create account</a>{% endif %}</header><main>'''+body+'</main>',**kw)
@app.before_request
def csrf():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']: abort(400)
TOKEN='<input type=hidden name=csrf value="{{session.csrf}}">'
@app.route('/register',methods=['GET','POST'])
@app.route('/login',methods=['GET','POST'])
def auth():
 reg=request.path=='/register'; error=''
 if request.method=='POST':
  email=request.form.get('email','').strip().lower(); pw=request.form.get('password',''); plan=request.form.get('plan','Starter')
  with db() as c:
   if reg:
    if '@' not in email or len(pw)<8 or plan not in ('Starter','Studio'): error='Invalid registration'
    else:
     try: c.execute('INSERT INTO users(email,password,plan) VALUES(?,?,?)',(email,generate_password_hash(pw),plan))
     except sqlite3.IntegrityError: error='Email already registered'
   u=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
   if not error and u and check_password_hash(u['password'],pw): session.clear(); session['uid']=u['id']; return redirect('/')
   if not error: error='Invalid credentials'
 return page('<section class=auth><h1>{{title}}</h1><p>Welcome to your creative analytics workspace.</p><p class=error>{{error}}</p><form method=post>'+TOKEN+'<input name=email type=email required placeholder=Email><input name=password type=password required placeholder=Password>{% if reg %}<select name=plan><option>Starter</option><option>Studio</option></select>{% endif %}<button>Continue</button></form><a href=/register>Create account</a> · <a href=/login>Sign in</a></section>',title='Create account' if reg else 'Sign in',reg=reg,error=error)
@app.route('/logout')
def logout(): session.clear(); return redirect('/login')
def uid():
 if not session.get('uid'): abort(401)
 return session['uid']
@app.route('/',methods=['GET','POST'])
def dashboard():
 if not session.get('uid'): return redirect('/login')
 user=uid(); error=''; result=[]; month=datetime.now(timezone.utc).strftime('%Y-%m')
 with db() as c:
  if request.method=='POST':
   try:
    start=time.perf_counter(); f=request.files.get('csv'); rows=list(csv.DictReader(io.StringIO(f.read(100001).decode('utf-8-sig')))) if f and f.filename else [request.form]; values=[validate(r) for r in rows]
    if not 1<=len(values)<=500: raise ValueError('Use 1–500 rows')
    c.execute('BEGIN IMMEDIATE'); plan=c.execute('SELECT plan FROM users WHERE id=?',(user,)).fetchone()[0]; used=c.execute('SELECT count(*) FROM predictions WHERE user_id=? AND stamp LIKE ?',(user,month+'%')).fetchone()[0]
    if used+len(values)>quota(plan): raise ValueError('Monthly limit reached')
    import pandas as pd
    result=[float(max(0,min(100,p))) for p in model.predict(pd.DataFrame(values,columns=FIELDS))]; latency=(time.perf_counter()-start)/len(values)
    c.executemany('INSERT INTO predictions(user_id,stamp,inputs,output,version,latency) VALUES(?,?,?,?,?,?)',[(user,datetime.now(timezone.utc).isoformat(),json.dumps(v),p,str(meta['version']),latency) for v,p in zip(values,result)]); c.commit()
   except (ValueError,UnicodeError) as e: c.rollback(); error=str(e)
  plan=c.execute('SELECT plan FROM users WHERE id=?',(user,)).fetchone()[0]; used=c.execute('SELECT count(*) FROM predictions WHERE user_id=? AND stamp LIKE ?',(user,month+'%')).fetchone()[0]; history=c.execute('SELECT * FROM predictions WHERE user_id=? ORDER BY id DESC LIMIT 50',(user,)).fetchall()
 return page('''<h1>Analyze your next Short</h1><div class=metrics><div class=metric><small>Current plan</small><strong>{{plan}}</strong></div><div class=metric><small>Monthly predictions</small><strong>{{used}} / {{limit}}</strong><div class=quota><span style="width:{{used / limit * 100}}%"></span></div></div><div class=metric><small>Remaining predictions</small><strong>{{limit-used}}</strong></div></div><p>Experimental estimates trained on synthetic data, not a guarantee of performance.</p><p class=error>{{error}}</p><form method=post enctype=multipart/form-data>'''+TOKEN+'''<div class=fields><label>Duration (seconds)<input name=duration type=number value=30></label><label>Cuts/min<input name=cuts type=number value=40></label><label>Subtitles<select name=subtitles><option value=1>Yes</option><option value=0>No</option></select></label><label>Hook<select name=hook><option value=0>Other</option><option value=1>Visual</option><option value=2>Question</option></select></label><label>Historical stayed to watch %<input name=historical type=number step=any value=55></label></div><p>Or upload CSV (duration,cuts,subtitles,hook,historical): <input type=file name=csv accept=.csv></p><button>Analyze</button></form>{% for p in result %}<div class=result><small>Estimated stayed to watch</small><strong>{{'%.1f'|format(p)}}%</strong><div class=quota><span style="width:{{p}}%"></span></div></div>{% endfor %}<h2>History</h2><div class=tablewrap><table><tr><th>Date</th><th>Estimate</th><th>Model</th><th>Actual %</th></tr>{% for r in history %}<tr><td>{{r.stamp[:10]}}</td><td>{{'%.1f'|format(r.output)}}%</td><td>{{r.version}}</td><td><form method=post action="/actual/{{r.id}}">'''+TOKEN+'''<input name=actual type=number min=0 max=100 step=any value="{{r.actual if r.actual is not none else ''}}" required><button>Save</button></form></td></tr>{% endfor %}</table></div><a href=/monitor>My monitoring report</a>''',plan=plan,used=used,limit=quota(plan),history=history,result=result,error=error)
@app.post('/actual/<int:id>')
def actual(id):
 user=uid()
 try: value=float(request.form['actual'])
 except (ValueError,KeyError): abort(400)
 if not 0<=value<=100: abort(400)
 with db() as c:
  if not c.execute('UPDATE predictions SET actual=? WHERE id=? AND user_id=?',(value,id,user)).rowcount: abort(404)
 return redirect('/')
@app.get('/monitor')
def monitor():
 with db() as c: rows=c.execute('SELECT * FROM predictions WHERE user_id=? ORDER BY stamp',(uid(),)).fetchall()
 groups={}
 for r in rows: groups.setdefault(r['stamp'][:10],[]).append(json.loads(r['inputs']))
 errors=[abs(r['actual']-r['output']) for r in rows if r['actual'] is not None]; report={'daily_drift':{day:drift(v,meta['reference']) for day,v in groups.items()},'actual_labels':len(errors),'live_mae':sum(errors)/len(errors) if errors else None,'fraction_under_2s':sum(r['latency']<=2 for r in rows)/len(rows) if rows else None,'synthetic_holdout':meta['metrics']}
 return page('''<h1>Model monitoring</h1><p>Quality, latency and changes in input data.</p><div class=metrics><div class=metric><small>Synthetic holdout MAE</small><strong>{{'%.2f'|format(data.synthetic_holdout.mae)}} pp</strong></div><div class=metric><small>Baseline MAE</small><strong>{{'%.2f'|format(data.synthetic_holdout.baseline_mae)}} pp</strong></div><div class=metric><small>Observed MAE</small><strong>{{'%.2f'|format(data.live_mae) if data.live_mae is not none else 'N/A'}}</strong><small>{{data.actual_labels}} labeled predictions</small></div><div class=metric><small>Predictions within 2s</small><strong>{{'%.0f'|format(data.fraction_under_2s*100) ~ '%' if data.fraction_under_2s is not none else 'N/A'}}</strong></div></div><h2>Daily input drift</h2>{% for day,values in data.daily_drift.items() %}<h3>{{day}}</h3>{% for field,value in values.items() %}<p>{{field}}: {{'%.3f'|format(value)}}</p><div class=quota><span style="width:{{[value*50,100]|min}}%"></span></div>{% endfor %}{% else %}<p>No predictions yet.</p>{% endfor %}<p class=muted>Drift bars are scaled to 2 standardized units. Synthetic metrics do not establish real-world accuracy.</p><details><summary>Raw monitoring report</summary><pre>{{report}}</pre></details>''',data=report,report=json.dumps(report,indent=2))
@app.get('/health')
def health(): return ('ok',200) if model is not None else ('not ready',503)
if __name__=='__main__': init(); load(); app.run(host='0.0.0.0',port=8000)
