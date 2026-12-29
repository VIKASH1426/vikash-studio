"""Single loopback static preview. No directory listings, CGI or project scripts on the host."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import unquote,urlsplit
from pathlib import Path
import mimetypes,threading
current={}
class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):return self.send_error(403)
        path=unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
        try:
            f=asset(self.server.root,path)
            data=f.read_bytes()
        except (OSError,ValueError):return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mimetypes.guess_type(f.name)[0] or 'application/octet-stream')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; form-action 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)
    def log_message(self,*args):pass

def asset(root,path):
    f=(root/path).resolve()
    if (not f.is_relative_to(root) or any(part.startswith('.') for part in f.relative_to(root).parts)
        or ':' in path or f.suffix.lower() not in '.html .css .js .mjs .svg .png .jpg .jpeg .webp .ico .woff .woff2'.split()
        or not f.is_file() or f.stat().st_size>10000000):raise ValueError('Static preview needs index.html in the workspace root')
    return f

def serve(project,root,stop=False):
    if current:
        if current['id']!=project:raise ValueError('Stop the other project preview first')
        if 'stop' in current:
            if not stop:
                if current['done'].is_set():raise ValueError('Preview exited. '+' '.join(current['tail']))
                return current['url']
            current['stop'].set()
            if not current['done'].wait(8):raise ValueError('Preview stop pending. Inspect the process.')
            current.clear()
            return 'Preview stopped'
        if not stop:return current['url']
        server=current['server']
        server.shutdown();server.server_close();current.clear()
        return 'Preview stopped'
    if stop:return 'No active preview'
    asset(root,'index.html')
    server=ThreadingHTTPServer(('127.0.0.1',0),Preview)
    server.root=root
    current.update(id=project,server=server,url='http://127.0.0.1:'+str(server.server_port)+'/')
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return current['url']

def dynamic(project,root,name,stamp,command,redact):
    """One explicitly authorized foreground dev server, with no package installation."""
    import harness as h
    import socket,sys,time
    if current:raise ValueError('Stop the active preview first')
    files=h.fingerprint(root)
    if stamp!=h.digest(files) or name not in h.discover(root,files) or name not in ('fastapi','vite'):
        raise ValueError('Inspect the current preview revision first')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=str(sock.getsockname()[1])
    argv=h.preview_args(name,port)
    stop=threading.Event()
    done=threading.Event()
    tail=[]
    def collect(line):
        tail.append(redact(line)[:300]);del tail[:-6]
    def worker():
        try:
            code=command(argv,root,3600,stop,collect)
            collect('Exited '+str(code))
        except Exception as error:collect(str(error))
        finally:done.set()
    url='http://127.0.0.1:'+port+'/'
    thread=threading.Thread(target=worker,daemon=True)
    current.update(id=project,url=url,stop=stop,done=done,tail=tail)
    thread.start()
    if done.wait(.6):
        current.clear()
        raise ValueError('Preview failed. '+' '.join(tail))
    return url

