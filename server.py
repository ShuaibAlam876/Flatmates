"""Small SQLite-backed API and static server for Flatmate House."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import json, sqlite3, os, uuid, datetime, hashlib, hmac, secrets, http.cookies

ROOT = Path(__file__).parent
DB = Path(os.environ.get('FLATMATE_DB_PATH', str(ROOT / 'flatmates.db')))
TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
SESSIONS = set()

def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=connect(); c.executescript('''
    CREATE TABLE IF NOT EXISTS members(id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT DEFAULT '',phone TEXT DEFAULT '',active INTEGER DEFAULT 1,color TEXT DEFAULT '#7357d8',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS categories(id TEXT PRIMARY KEY,name TEXT NOT NULL UNIQUE,color TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,title TEXT NOT NULL,category_id TEXT REFERENCES categories(id),day TEXT NOT NULL,member_id TEXT REFERENCES members(id) ON DELETE SET NULL,weight REAL DEFAULT 1,priority TEXT DEFAULT 'Normal',completed INTEGER DEFAULT 0,completed_at TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS email_log(id TEXT PRIMARY KEY,day TEXT,member_id TEXT,status TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(day,member_id));
    ''')
    if c.execute('select count(*) from members').fetchone()[0]==0:
        people=[('Alam','#7155d9'),('Monu','#e48c46'),('Ankit','#3c9b82')]
        ids=[]
        for n,col in people:
            mid=str(uuid.uuid4());ids.append(mid);c.execute('insert into members(id,name,color) values(?,?,?)',(mid,n,col))
        cats=[('Breakfast','#f1a448'),('Lunch','#39a88b'),('Dinner','#6a5bd0'),('Cleaning','#4793cb'),('Utensils','#e47472'),('Helping hand','#9a76d2'),('Other','#9299a5')]
        catids={}
        for n,col in cats:
            cid=str(uuid.uuid4());catids[n]=cid;c.execute('insert into categories values(?,?,?)',(cid,n,col))
        # Reference Friday-Sunday assignments; lunch is added for every day.
        base={4:[('Dinner',0),('Cleaning',1),('Cleaning',2),('Breakfast',0)],5:[('Dinner',2),('Cleaning',1),('Cleaning',0),('Breakfast',2)],6:[('Breakfast',1),('Dinner',1),('Cleaning',0),('Cleaning',2)]}
        today=datetime.datetime.now(TZ).date()
        monday=today-datetime.timedelta(days=today.weekday())
        start=monday-datetime.timedelta(days=7)
        for offset in range(42):
            d=start+datetime.timedelta(days=offset); wd=d.weekday()
            if wd in base:
                entries=base[wd]
                if d>=monday+datetime.timedelta(days=7): entries=[(cat, (who+((d-monday).days//7))%3) for cat,who in entries]
            else: entries=[]
            # Lunch rotates independently; meal duties have equal member rotation.
            entries=entries+[("Lunch",(offset+1)%3)]
            for j,(cat,who) in enumerate(entries):
                c.execute('insert into tasks(id,title,category_id,day,member_id,weight) values(?,?,?,?,?,?)',(str(uuid.uuid4()),{'Breakfast':'Tea + Breakfast','Cleaning':('Desk cleaning + Washing utensils' if j%2 else 'Hall cleaning + Helping hand'),'Lunch':'Lunch','Dinner':'Dinner'}[cat],catids[cat],d.isoformat(),ids[who],1.0 if cat in ('Breakfast','Lunch','Dinner') else 1.4))
    c.execute("insert or ignore into settings values('flat_name','Our Flat')")
    c.execute("insert or ignore into settings values('reminder_time','07:00')")
    c.execute("insert or ignore into settings values('timezone','Asia/Kolkata')")
    c.commit();c.close()

def rows(sql,args=()):
    c=connect(); out=[dict(r) for r in c.execute(sql,args).fetchall()];c.close();return out
def body(handler): return json.loads(handler.rfile.read(int(handler.headers.get('Content-Length',0)) or 0) or b'{}')
def send(handler,data,status=200):
    raw=json.dumps(data).encode();handler.send_response(status);handler.send_header('Content-Type','application/json');handler.send_header('Content-Length',str(len(raw)));handler.send_header('Access-Control-Allow-Origin','*');handler.end_headers();handler.wfile.write(raw)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def authorized(self):
        if not os.environ.get('FLATMATE_ADMIN_PASSWORD'): return True
        cookie=http.cookies.SimpleCookie(self.headers.get('Cookie',''))
        return bool(cookie.get('flatmate_session') and cookie['flatmate_session'].value in SESSIONS)
    def require_auth(self):
        if self.authorized(): return True
        send(self,{'error':'Please sign in to continue'},401);return False
    def do_OPTIONS(self): self.send_response(204);self.send_header('Access-Control-Allow-Origin','*');self.send_header('Access-Control-Allow-Headers','Content-Type, Authorization');self.send_header('Access-Control-Allow-Methods','GET,POST,PATCH,DELETE,OPTIONS');self.end_headers()
    def do_GET(self):
        p=urlparse(self.path);q=parse_qs(p.query)
        if p.path.startswith('/api/') and p.path not in ('/api/health',):
            if not self.require_auth(): return
        if p.path=='/api/summary':
            day=q.get('day',[datetime.datetime.now(TZ).date().isoformat()])[0];week=(datetime.date.fromisoformat(day)-datetime.timedelta(days=datetime.date.fromisoformat(day).weekday())).isoformat()
            members=rows('select * from members order by created_at,name');tasks=rows('select t.*,c.name category,c.color category_color,m.name member_name,m.color member_color from tasks t left join categories c on c.id=t.category_id left join members m on m.id=t.member_id where day>=? and day<=?',(week,(datetime.date.fromisoformat(week)+datetime.timedelta(days=41)).isoformat()))
            settings={r['key']:r['value'] for r in rows('select * from settings')}
            send(self,{'members':members,'tasks':tasks,'categories':rows('select * from categories'),'settings':settings,'today':day});return
        if p.path=='/api/tasks': send(self,rows('select t.*,c.name category,m.name member_name from tasks t left join categories c on c.id=t.category_id left join members m on m.id=t.member_id order by day'));return
        if p.path=='/api/members':send(self,rows('select * from members order by name'));return
        if p.path=='/api/health':send(self,{'ok':True});return
        return super().do_GET()
    def do_POST(self):
        p=urlparse(self.path)
        if p.path=='/api/login':
            b=body(self);expected=os.environ.get('FLATMATE_ADMIN_PASSWORD','')
            if not expected or not secrets.compare_digest(str(b.get('password','')),expected):return send(self,{'error':'Incorrect password'},401)
            sid=secrets.token_urlsafe(32);SESSIONS.add(sid);raw=json.dumps({'ok':True}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Set-Cookie',f'flatmate_session={sid}; HttpOnly; SameSite=Strict; Path=/; Secure' if os.environ.get('RENDER') else f'flatmate_session={sid}; HttpOnly; SameSite=Strict; Path=/');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
        if p.path.startswith('/api/') and not self.require_auth():return
        b=body(self);c=connect()
        if p.path=='/api/members':
            if not b.get('name'):return send(self,{'error':'Name is required'},400)
            mid=str(uuid.uuid4());c.execute('insert into members(id,name,email,phone,color) values(?,?,?,?,?)',(mid,b['name'],b.get('email',''),b.get('phone',''),'#7357d8'));c.commit();return send(self,{'id':mid})
        if p.path=='/api/tasks':
            tid=str(uuid.uuid4());c.execute('insert into tasks(id,title,category_id,day,member_id,weight,priority) values(?,?,?,?,?,?,?)',(tid,b.get('title','New task'),b.get('category_id'),b.get('day'),b.get('member_id'),float(b.get('weight',1)),b.get('priority','Normal')));c.commit();return send(self,{'id':tid})
        if p.path=='/api/rotate':
            # Preserve completed work. Balance task weight + recent category exposure over future slots.
            from datetime import date
            start=date.fromisoformat(b.get('from',datetime.datetime.now(TZ).date().isoformat()));members=[dict(r) for r in c.execute('select * from members where active=1').fetchall()];
            if not members:return send(self,{'error':'Add an active flatmate first'},400)
            cats={r['name']:r['id'] for r in c.execute('select * from categories').fetchall()}; future=c.execute('select id,day,category_id,weight from tasks where day>=? and completed=0 order by day',(start.isoformat(),)).fetchall()
            totals={m['id']:sum(r['weight'] for r in c.execute('select weight from tasks where member_id=? and day>=?',(m['id'],(start-datetime.timedelta(days=30)).isoformat()))) for m in members}; bycat={m['id']:{} for m in members}
            for t in future:
                m=min(members,key=lambda x:(totals[x['id']],bycat[x['id']].get(t['category_id'],0),x['name']))
                c.execute('update tasks set member_id=? where id=?',(m['id'],t['id']));totals[m['id']]+=t['weight'];bycat[m['id']][t['category_id']]=bycat[m['id']].get(t['category_id'],0)+1
            c.commit();return send(self,{'updated':len(future)})
        if p.path=='/api/settings':
            for k,v in b.items():c.execute('insert into settings(key,value) values(?,?) on conflict(key) do update set value=excluded.value',(k,str(v)))
            c.commit();return send(self,{'ok':True})
        return send(self,{'error':'Not found'},404)
    def do_PATCH(self):
        if not self.require_auth():return
        p=urlparse(self.path);b=body(self);c=connect()
        if p.path.startswith('/api/tasks/'):
            tid=p.path.split('/')[-1];allowed={'title','day','member_id','category_id','weight','priority','completed'}; data={k:v for k,v in b.items() if k in allowed}
            if 'completed' in data:data['completed']=int(bool(data['completed']));data['completed_at']=datetime.datetime.now(TZ).isoformat() if data['completed'] else None
            if data:c.execute('update tasks set '+','.join(k+'=?' for k in data)+' where id=?',(*data.values(),tid));c.commit()
            return send(self,{'ok':True})
        if p.path.startswith('/api/members/'):
            mid=p.path.split('/')[-1]; allowed={'name','email','phone','active'};data={k:v for k,v in b.items() if k in allowed}
            if data:c.execute('update members set '+','.join(k+'=?' for k in data)+' where id=?',(*data.values(),mid));c.commit()
            return send(self,{'ok':True})
        return send(self,{'error':'Not found'},404)
    def do_DELETE(self):
        if not self.require_auth():return
        p=urlparse(self.path);c=connect();table,ident=p.path.split('/')[-2:]
        if table not in ('tasks','members'):return send(self,{'error':'Not found'},404)
        c.execute('delete from '+table+' where id=?',(ident,));c.commit();return send(self,{'ok':True})

if __name__=='__main__':
    init();port=int(os.environ.get('PORT','8000'));print(f'Flatmate House running at http://localhost:{port}');ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
