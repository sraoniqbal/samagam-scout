import json
from playwright.sync_api import sync_playwright
out=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page()
    def r(x):
        ct=x.headers.get("content-type","")
        if "json" in ct or "text/plain" in ct:
            try: out.append(f"NET {x.status} {x.request.method} {x.url}\n{x.text()[:3000]}")
            except Exception as e: out.append(f"NET {x.url} {e}")
    pg.on("response",r)
    for u in ["https://samagams.org/"]:
        pg.goto(u,wait_until="networkidle",timeout=60000); pg.wait_for_timeout(4000)
        out.append("URL "+pg.url+"\nTEXT\n"+pg.inner_text("body")[:15000])
        out.append("LINKS "+json.dumps(pg.eval_on_selector_all("a","e=>e.map(a=>[a.innerText.trim().slice(0,60),a.href])"))[:6000])
    b.close()
print("\n\n".join(out))
