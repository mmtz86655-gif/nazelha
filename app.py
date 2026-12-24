import os,re,uuid,threading,time
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask,request,jsonify,send_file,after_this_request
import yt_dlp
ROOT=Path(__file__).resolve().parent
DL=ROOT/"downloads"; DL.mkdir(exist_ok=True)
app=Flask(__name__,static_folder=".",static_url_path="")
ALLOWED=("tiktok.com","instagram.com","facebook.com","fb.watch")
def allowed(url):
 p=urlparse(url); host=(p.hostname or "").lower().removeprefix("www.")
 return p.scheme in ("http","https") and any(host==d or host.endswith("."+d) for d in ALLOWED)
def opts(extra=None):
 x={"quiet":True,"no_warnings":True,"noplaylist":True,"socket_timeout":25,"retries":2,"format":"best[ext=mp4]/best","merge_output_format":"mp4","outtmpl":str(DL/"%(id)s-%(title).50s.%(ext)s")}
 if extra:x.update(extra)
 return x
@app.get("/")
def home(): return app.send_static_file("index.html")
@app.get("/api/health")
def health(): return jsonify(ok=True,service="nazelha")
@app.post("/api/info")
def info():
 url=((request.get_json(silent=True) or {}).get("url") or "").strip()
 if not allowed(url):return jsonify(error="الرابط غير مدعوم. استخدم رابطاً عاماً من TikTok أو Instagram أو Facebook."),400
 try:
  with yt_dlp.YoutubeDL(opts({"skip_download":True})) as y: d=y.extract_info(url,download=False)
  if d.get("_type")=="playlist":return jsonify(error="أرسل رابط فيديو واحداً وليس قائمة."),400
  formats=[]
  for f in d.get("formats",[]):
   if f.get("url") and (f.get("ext") in ("mp4","m4v") or f.get("vcodec")!="none"):
    label=(str(f["height"])+"p") if f.get("height") else "أفضل جودة"
    if not any(q["label"]==label for q in formats):formats.append({"label":label,"format_id":f.get("format_id")})
  return jsonify(ok=True,title=d.get("title") or "فيديو",thumbnail=d.get("thumbnail"),formats=formats[:8])
 except Exception:return jsonify(error="تعذّر قراءة الفيديو؛ قد يكون خاصاً أو محذوفاً أو أن المنصة قيّدت الوصول. جرّب رابطاً عاماً آخر."),422
@app.post("/api/download")
def download():
 data=request.get_json(silent=True) or {};url=(data.get("url") or "").strip();fmt=(data.get("format_id") or "").strip()
 if not allowed(url):return jsonify(error="الرابط غير مدعوم."),400
 if fmt and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}",fmt):return jsonify(error="خيار الجودة غير صالح."),400
 token=uuid.uuid4().hex; output=str(DL/(token+".%(ext)s")); cfg=opts({"outtmpl":output})
 if fmt:cfg["format"]=fmt
 try:
  with yt_dlp.YoutubeDL(cfg) as y:
   d=y.extract_info(url,download=True); path=Path(y.prepare_filename(d))
   if not path.exists():
    found=list(DL.glob(token+".*"))
    if not found:raise RuntimeError()
    path=found[0]
   if path.stat().st_size>200*1024*1024:
    path.unlink(missing_ok=True);return jsonify(error="حجم الفيديو يتجاوز الحد التجريبي 200 ميغابايت."),413
  @after_this_request
  def cleanup(resp):
   def later():
    time.sleep(90);path.unlink(missing_ok=True)
   threading.Thread(target=later,daemon=True).start();return resp
  return send_file(path,as_attachment=True,download_name="nazelha-video"+path.suffix)
 except Exception:return jsonify(error="فشل التنزيل. قد تمنع المنصة الوصول أو يتطلب الفيديو تسجيل دخول. لا ندعم الفيديوهات الخاصة أو المحمية."),422
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT","5000")),debug=False)
