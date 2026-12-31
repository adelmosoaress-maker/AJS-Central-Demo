import os,json,hmac,base64,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
KEY=os.getenv("OPENAI_API_KEY","")
MODEL=os.getenv("AJS_MODEL","")
PASSWORD=os.getenv("AJS_PASSWORD","")
class Handler(BaseHTTPRequestHandler):
    def auth(self):
        expected="Basic "+base64.b64encode(("ajs:"+PASSWORD).encode()).decode()
        if hmac.compare_digest(self.headers.get("Authorization",""),expected): return True
        self.send_response(401)
        self.send_header("WWW-Authenticate",'Basic realm="AJS"')
        self.end_headers()
        return False
    def reply(self,status,data,kind="application/json"):
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if not self.auth(): return
        if self.path.split("?")[0] in ("/","/index.html"):
            self.reply(200,Path(__file__).with_name("index.html").read_bytes(),"text/html; charset=utf-8")
        else: self.reply(404,b'{}')
    def do_POST(self):
        if not self.auth(): return
        if self.path!="/api/chat": return self.reply(404,b'{}')
        if self.headers.get("Origin") not in ("http://"+self.headers.get("Host",""),"https://"+self.headers.get("Host","")): return self.reply(403,b'{}')
        if self.headers.get_content_type()!="application/json": return self.reply(415,b'{}')
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=16000: return self.reply(400,b'{}')
            m=json.loads(self.rfile.read(n))["message"]
            if not isinstance(m,str) or not 0<len(m.strip())<=2000: return self.reply(400,b'{}')
        except (ValueError,KeyError,TypeError): return self.reply(400,b'{}')
        if not KEY or not MODEL: return self.reply(503,b'{}')
        try:
            req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps({"model":MODEL,"input":m,"max_output_tokens":400,"store":False}).encode(),headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=35) as res: result=json.load(res)
            answer=" ".join(c["text"] for o in result.get("output",[]) for c in o.get("content",[]) if c.get("type")=="output_text")
            if not answer: return self.reply(502,b'{}')
            self.reply(200,json.dumps({"answer":answer},ensure_ascii=False).encode())
        except (OSError,ValueError,KeyError,TypeError): self.reply(502,b'{}')
if __name__=="__main__":
    if len(PASSWORD)<20: raise SystemExit("Configure AJS_PASSWORD (20+ caracteres).")
    ThreadingHTTPServer(("127.0.0.1",8794),Handler).serve_forever()
