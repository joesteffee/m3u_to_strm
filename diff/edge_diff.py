"""Edge-case comparison of the Rust and Rattle binaries (reviewer's harness).

Run on Tower:  python3 edge_diff.py [scenario ...]   (no arguments = all; "big" takes long)
Needs /mnt/cache/rattle/review/bin/{rust,rattle}. Only talks to a mock server on 127.0.0.1.
"N.out:order" means same lines in another order, which is fine for parallel Emby calls.
"""
import http.server,threading,random,os,subprocess,hashlib,re,shutil,json,time,sys,zlib,gzip
from urllib.parse import urlparse,parse_qs
R='/mnt/cache/rattle/review';P=8793
B=f'http://127.0.0.1:{P}'
pl={};reqs=[];lock=threading.Lock();hits={}
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(s,*a):pass
    def out(s,c,b,h={}):
        s.send_response(c)
        for k,v in h.items():s.send_header(k,v)
        if 'Transfer-Encoding' not in h and 'Content-Length' not in h:s.send_header('Content-Length',str(len(b)))
        s.end_headers();s.wfile.write(b)
    def go(s):
        u=urlparse(s.path);p=u.path
        if p.startswith('/emby') or p.startswith('/sub/emby'):
            with lock:reqs.append((s.command,s.path,s.headers.get('X-Emby-Token')))
            q=parse_qs(u.query).get('Path',[''])[0];h=zlib.crc32(q.encode())%7
            if p.endswith('/Items') and s.command=='GET':
                if h==0:return s.out(200,b'{"Items":[],"TotalRecordCount":0}')
                if h==1:return s.out(500,b'boom')
                if h==2:return s.out(200,b'<html>not json')
                if h==3:return s.out(200,('{ "TotalRecordCount":1, "Items" : [ {"Name":"a\\"b","Id" : "%d","X":{"Id":"9"}} ] }'%zlib.crc32(q.encode())).encode())
                return s.out(200,('{"Items":[{"Id":"%d"}]}'%zlib.crc32(q.encode())).encode())
            if zlib.crc32(s.path.encode())%5==0:return s.out(404,b'')
            return s.out(204,b'')
        with lock:hits[p]=hits.get(p,0)+1
        n=p[1:]
        if n in('s403','s404','s500','s429'):return s.out(int(n[1:]),b'no')
        if n=='redir':return s.out(302,b'',{'Location':'/base'})
        if n=='redirabs':return s.out(301,b'moved',{'Location':B+'/base'})
        if n=='tohttps':return s.out(302,b'',{'Location':'https://127.0.0.1:1/x'})
        if n=='stall':
            b=pl['base'];s.out(200,b[:999],{'Content-Length':str(len(b))});s.wfile.flush();time.sleep(8);s.close_connection=True;return
        if n=='silent':time.sleep(8);s.close_connection=True;return
        if n=='loop':return s.out(302,b'',{'Location':'/loop'})
        if n=='trunc':
            b=pl['base'];s.out(200,b[:len(b)//2],{'Content-Length':str(len(b)),'Connection':'close'});s.close_connection=True;return
        if n=='chunk':
            b=pl['base'];s.out(200,b'',{'Transfer-Encoding':'chunked'})
            for i in range(0,len(b),777):
                c=b[i:i+777];s.wfile.write(b'%x\r\n'%len(c)+c+b'\r\n')
            s.wfile.write(b'0\r\n\r\n');return
        if n=='chunksplit':
            import socket
            s.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            b=pl['base'];s.out(200,b'',{'Transfer-Encoding':'chunked'});cs=[b[i:i+9000] for i in range(0,len(b),9000)];tail=b''
            for c in cs:
                s.wfile.write(tail+b'%x\r\n'%len(c)+c);s.wfile.flush();time.sleep(.03);tail=b'\r\n'
            s.wfile.write(tail+b'0\r\n\r\n');return
        if n=='chunktrunc':
            b=pl['base'];s.out(200,b'',{'Transfer-Encoding':'chunked'});s.wfile.write(b'%x\r\n'%len(b)+b[:500]);s.close_connection=True;return
        if n=='noclen':
            s.wfile.write(b'HTTP/1.0 200 OK\r\n\r\n'+pl['base']);s.close_connection=True;return
        s.out(200,pl[n])
    do_GET=do_POST=do_DELETE=go
class S(http.server.ThreadingHTTPServer):
    request_queue_size=128
    def handle_error(s,*a):pass
srv=S(('127.0.0.1',P),H);threading.Thread(target=srv.serve_forever,daemon=True).start()
def ent(name,url,g='X',extra=''):return f'#EXTINF:-1 {extra}tvg-name="{name}" group-title="{g}",{name}\n{url}\n'
def base(n,ver=0,drop=0,seed=1):
    r=random.Random(seed);o='#EXTM3U\n'
    for i in range(n):
        if drop and i%drop==0:continue
        v=f'?v={ver}' if ver and i%9==0 else ''
        k=i%4
        if k<2:o+=ent(f'EN - Movie {i//3} ({1990+i%30})',f'{B}/movie/u/p/{i}.mkv{v}')
        elif k==2:o+=ent(f'Show {i//40} S{i//7%4+1:02}E{i%30:02}',f'{B}/series/u/p/{i}.mp4{v}')
        else:o+=ent(f'{r.choice(["US|","UK| ","CA|","FR|","usa|",""])} Chan {i}',f'{B}/live/u/p/{i}.ts')
    return o.encode()
FR=['A','é','中','🎬','/','\\',':','*','?','"','<','>','|','.','..',' ','  ','\t','S01E02','s1e3','S01 E05','(2020)','[2021]','2019','(','-','US|','EN -','4K','\u00a0','\u200b','\u2028','\x0b','\x1c','&','%20','İ','ß','ǅ','CON','_','e\u0301',"'",',','=','x'*30,'Season 1','S1000E1','1x02','\r']
def fuzz(seed,n):
    r=random.Random(seed);o=[b'\xef\xbb\xbf#EXTM3U' if seed%3==0 else b'#EXTM3U']
    for i in range(n):
        nm=''.join(r.choice(FR) for _ in range(r.randint(0,6)))
        if not nm.strip('. \t'):nm+='z'      # '..'/empty titles handled apart
        nm='T'+nm if r.random()<.8 else nm+'q'
        url=B+r.choice(['/movie/','/series/','/live/','/x/','/MOVIE/'])+r.choice(['u/p/','',f'é/'])+str(r.randint(1,n))+r.choice(['.mkv','.mp4','.ts','','.avi?x=/9/',' ','.MKV','#f'])
        ln=r.choice(['#EXTINF:-1 ','#EXTINF:0,','#extinf:-1 ','#EXTINF:-1  tvg-id="" '])+r.choice(['tvg-name="','tvg-name="','tvg-name="','TVG-NAME="','tvg-name=','tvg-name = "'])+nm+r.choice(['"','"','"',''])+' group-title="G",'+nm
        b=ln.encode()
        if seed in(5,9) and r.random()<.05:
            k=r.randrange(len(b));b=b[:k]+bytes([r.choice([0xff,0xc3,0xe2,0xf0,0x80,0xed])])+b[k:]
        o.append(b)
        if r.random()<.05:o.append(b'')
        if r.random()<.93:o.append(url.encode())
    return r.choice([b'\n',b'\r\n']).join(o)+r.choice([b'',b'\n'])
pl['base']=base(2000);pl['v2']=base(2000,ver=2);pl['drop3']=base(2000,drop=3);pl['drop40']=base(2000,drop=40);pl['junk']=b'<html>x</html>';pl['zero']=b''
pl['small']=base(60);pl['small2']=base(30);pl['one']=ent('Solo (2001)',B+'/movie/u/p/1.mkv').encode()
pl['dots']=(ent('..',B+'/movie/u/p/1.mkv')+ent('.',B+'/movie/u/p/2.mkv')+ent('...',B+'/movie/u/p/3.mkv')+ent(' ',B+'/movie/u/p/4.mkv')+ent('.. S01E01',B+'/series/u/p/5.mkv')+ent('/',B+'/movie/u/p/6.mkv')+ent('S01E01',B+'/series/u/p/7.mkv')).encode()
EM=dict(EMBY_SERVER_URL=B,EMBY_API_KEY='k y&1',EMBY_MOVIES_PATH='/mnt/m é/movies',EMBY_SERIES_PATH='/mnt/s/',EMBY_LIVETV_PATH='/l')
def st(u,args='--once',**e):
    d={'LOG_LEVEL':'DEBUG','M3U_CACHE_HOURS':'0'}
    if u is not None:d['M3U_URL']=B+'/'+u
    d.update({k:v for k,v in e.items() if v is not None});return(args,d)
RO=dict(REMOVE_ORPHANED='true')
sc={
'repeat':[st('base'),st('base'),st('v2'),st('base')],
'emby':[st('base',**EM),st('v2',**EM),st('drop3',MAX_ORPHAN_PERCENT='100',**RO,**EM),st('one',MAX_ORPHAN_PERCENT='100',**RO,**EM)],
'embysub':[st('small',**{**EM,'EMBY_SERVER_URL':B+'/sub/'}),st('small2',**RO,**{**EM,'EMBY_SERVER_URL':B+'/sub/'})],
'embydead':[st('small',**{**EM,'EMBY_SERVER_URL':'http://127.0.0.1:1'})],
'orphans':[st('base'),st('drop3',**RO),st('drop40',**RO),st('drop40',MAX_ORPHAN_PERCENT='100',**RO),st('small',**RO),st('small',MAX_ORPHAN_PERCENT='0',**RO),st('small',MAX_ORPHAN_PERCENT='100',**RO),st('small2',**RO)],
'removefiles':[st('small'),('MKDIRS',{}),st('small',REMOVE_FILES='true'),st('small2',REMOVE_FILES='TRUE',**RO)],
'limit':[st('base',MAX_ITEMS_PER_RUN='100')]*3+[st('base',MAX_ITEMS_PER_RUN='900'),st('base',MAX_ITEMS_PER_RUN='-4')],
'country':[st('base',INCLUDE_COUNTRY_CODES='US, uk',LIVE_TV_INCLUDE_COUNTRY_CODES='US',FILTER_COUNTRY_CODES='CA'),st('base',FILTER_COUNTRY_CODES='CA, fr,,'),st('base',INCLUDE_COUNTRY_CODES='',FILTER_COUNTRY_CODES='')],
'mediabase':[st('small',MEDIA_URL_BASE='http://pub.example:99/'),st('small',MEDIA_URL_BASE='https://pub.example/x'),st('small',MEDIA_URL_BASE='pub'),st('small',MEDIA_URL_BASE='')],
'http':[st(x) for x in('s403','s404','s500','s429','redir','redirabs','loop','trunc','chunktrunc','chunk','noclen','zero','junk')]+[st(None,M3U_URL='http://127.0.0.1:1/x'),st(None,M3U_URL='http://nohost.invalid/x')],
'keepold':[st('base'),st('s403',**RO),st('junk',**RO,MAX_ORPHAN_PERCENT='100'),st('trunc',**RO)],
'cache':[st('small'),st('small2',M3U_CACHE_HOURS='8'),st('s403',M3U_CACHE_HOURS='8'),st('small',args='',INTERVAL_SECONDS='0')],
'config':[st('small',args='--explain',**EM,INCLUDE_COUNTRY_CODES='us,CA',MEDIA_URL_BASE='http://a/'),st(None,args='--explain'),st(None),st('small',args='--bogus'),st('small',args='--help'),st('small',args='-V'),st('small',args='--once --explain'),st('small',INTERVAL_SECONDS='abc'),st('small',MAX_ORPHAN_PERCENT='101'),st('small',INTERVAL_SECONDS=' 7 ',args='--explain'),st('small',PLAYLIST_READ_TIMEOUT_SECONDS='-1'),st('small',PLAYLIST_READ_TIMEOUT_SECONDS='1_0',args='--explain'),st('small',M3U_CACHE_HOURS='99999999999999999999'),st('small',LOG_LEVEL='warning'),st('small',LOG_LEVEL='nonsense'),st('small',LOG_LEVEL='ERROR',args=''),st(None,M3U_URL='nourl'),st('small',EMBY_SERVER_URL='host:8096',EMBY_API_KEY='x')],
'loop':[('LOOP',st('small',args='',INTERVAL_SECONDS='1')[1]),('LOOP',st('s403',args='',INTERVAL_SECONDS='1')[1])],
'readonly':[st('small'),('RO',{}),st('base')],
'edge':[st('tohttps'),st('stall',PLAYLIST_READ_TIMEOUT_SECONDS='2'),st('silent',PLAYLIST_READ_TIMEOUT_SECONDS='2'),st('small',**{**EM,'EMBY_SERVER_URL':'https://127.0.0.1:1'}),st(None,M3U_URL='HTTP://127.0.0.1:%d/small?a=b c'%P),st(None,M3U_URL='http://u:p@127.0.0.1:%d/small'%P)],
'chunksplit':[st('chunksplit')],'dots':[st('dots'),st('dots')],
}
for i in range(12):
    pl[f'f{i}']=fuzz(i,400);sc[f'fuzz{i}']=[st(f'f{i}',**EM),st(f'f{i}',MEDIA_URL_BASE='http://z:1'),st(f'f{(i+1)%12}',MAX_ORPHAN_PERCENT='100',**RO,REMOVE_FILES='true')]
big=base(225000)
def pad(b):return b.replace(b'group-title="X"',b'tvg-id="" tvg-logo="http://img.example/'+b'a'*220+b'.png" group-title="X"')
pl['big']=pad(big);pl['bigv']=pad(base(225000,ver=2,drop=40))
sc['big']=[st('big',LOG_LEVEL='INFO'),st('big',LOG_LEVEL='INFO'),st('bigv',LOG_LEVEL='INFO',**RO)]
import shlex
def run(impl,s):
    out=f'{R}/out/{impl}/{s}';log=f'{R}/log/{impl}/{s}'
    for d in(out,log):shutil.rmtree(d,ignore_errors=True);os.makedirs(d)
    sh='';T=[]
    for i,(a,e) in enumerate(sc[s]):
        env='env '+' '.join(f'{k}={shlex.quote(v)}' for k,v in e.items())
        if a=='MKDIRS':sh+='mkdir -p /usr/src/app/movies/Emp/ty /usr/src/app/series/Z; touch /usr/src/app/movies/Emp/a.nfo\n';continue
        if a=='RO':sh+='chmod 555 /usr/src/app/movies /usr/src/app/series; chattr +i /usr/src/app/movies 2>/dev/null; rm -rf /usr/src/app/livetv; touch /usr/src/app/livetv\n';continue
        pre='timeout 6 ' if a=='LOOP' else '';a='' if a=='LOOP' else a
        sh+=f'cd /tmp; S=$(date +%s%N); {env} python3 -c 1 2>/dev/null; {env} {pre}/r/bin/{impl} {a} >/l/{i}.out 2>/l/{i}.err & p=$!; pk=0; while kill -0 $p 2>/dev/null; do c=$(pgrep -x {impl}|head -1); v=$(awk "/VmHWM/{{print \\$2}}" /proc/${{c:-0}}/status 2>/dev/null); [ "${{v:-0}}" -gt $pk ] && pk=$v; sleep .05; done; wait $p; echo $? >/l/{i}.code; echo "$(( ($(date +%s%N)-S)/1000000 ))ms ${{pk}}KB" >/l/{i}.perf; (cd /usr/src/app; find . -type f -print0|sort -z|xargs -0r sha256sum; find . -type d|sort)|sha256sum >/l/{i}.tree; ls -la /tmp|grep -c playlist >/l/{i}.tmp\n'
    reqs.clear();hits.clear()
    p=subprocess.run(['docker','run','--rm','--net=host','-v',R+':/r:ro','-v',out+':/usr/src/app','-v',log+':/l','rust:1-bookworm','bash','-c',sh],capture_output=True,text=True,timeout=3000)
    return log,sorted(reqs),dict(hits),p.stderr[-300:]
def norm(t,impl):
    t=re.sub(r'(?m)^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(,\d+)?','TS',t);return t
only=sys.argv[1:];D={}
for s in sc:
    if only and s not in only:continue
    a=run('rust',s);b=run('rattle',s);d=[]
    for i in range(len(sc[s])):
        for x in('out','err','code','tree','tmp'):
            fa,fb=f'{a[0]}/{i}.{x}',f'{b[0]}/{i}.{x}'
            if not os.path.exists(fa):continue
            ta,tb=[norm(open(f,encoding='utf8',errors='replace').read(),0) for f in(fa,fb)]
            if x in('out','err'):
                for nm,t in(('rust',ta),('rattle',tb)):
                    for l in t.split('\n'):
                        if ' DEBUG ' in l:
                            k=' '.join(l.split()[3:6]);D.setdefault(k,{}).setdefault(nm,0);D[k][nm]+=1
                ta,tb=['\n'.join(l for l in t.split('\n') if ' DEBUG ' not in l) for t in(ta,tb)]
            if ta!=tb:
                if x in('out','err') and sorted(ta.split('\n'))==sorted(tb.split('\n')):d.append(f'{i}.{x}:order');continue
                la,lb=ta.split('\n'),tb.split('\n');k=[(p,q) for p,q in zip(la,lb) if p!=q][:2] or [(len(la),len(lb))]
                d.append(f'{i}.{x} {str(k)[:700]}')
    if a[1]!=b[1]:d.append(f'EMBYREQ {len(a[1])}/{len(b[1])} {[r for r in b[1] if r not in a[1]][:3]} vs {[r for r in a[1] if r not in b[1]][:3]}')
    if a[2]!=b[2]:d.append(f'HITS {a[2]} {b[2]}')
    codes=[open(f'{a[0]}/{i}.code').read().strip() for i in range(len(sc[s])) if os.path.exists(f'{a[0]}/{i}.code')]
    print(s,'OK' if not d else 'DIFF','codes',codes,'emby',len(a[1]),a[3],flush=True)
    for x in d:print('   ',x,flush=True)
    if s=='big':
        print(len(pl['big'])/1e6,'MB')
        for im in('rust','rattle'):print(im,[open(f'{R}/log/{im}/big/{i}.perf').read().strip() for i in range(3)])

print('DEBUG LINE COUNTS THAT DIFFER')
for k,v in sorted(D.items()):
    if v.get('rust')!=v.get('rattle'):print(repr(k),v)
print('END')
