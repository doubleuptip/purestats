import urllib.request, urllib.parse, json, os, re
UA={"User-Agent":"Mozilla/5.0 (compatible; PureStats/1.0; https://purestats.it)"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r: return r.read()
def slug(t): return re.sub(r"[^A-Za-z0-9]+","_",t).strip("_")
os.makedirs("bozze/wiki",exist_ok=True)
for v in ["Brady–Belichick era","Tom Brady","Bill Belichick","2001 New England Patriots season","Super Bowl XXXVI","2007 New England Patriots season","Tuck Rule Game","Super Bowl XLIX","Super Bowl LIII"]:
    try:
        q=urllib.parse.urlencode({"action":"parse","page":v,"prop":"wikitext","format":"json","redirects":1})
        d=json.loads(get("https://en.wikipedia.org/w/api.php?"+q))
        json.dump({"voce":v,"titolo":d["parse"]["title"],"wikitext":d["parse"]["wikitext"]["*"],
                   "url":"https://en.wikipedia.org/wiki/"+urllib.parse.quote(d["parse"]["title"].replace(" ","_"))},
                  open("bozze/wiki/"+slug(v)+".json","w"),ensure_ascii=False)
        print("ok",v)
    except Exception as e: print("no",v,e)
