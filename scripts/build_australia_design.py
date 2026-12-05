
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent

base = ROOT / "country/australia"
base.mkdir(parents=True, exist_ok=True)

html = (ROOT / "index.html").read_text(
    encoding="utf-8"
)

match = re.search(
    r'<script type="module" crossorigin src="(/assets/[^\"]+\.js)"></script>',
    html
)

if not match:
    raise RuntimeError(
        "Original React bundle not found"
    )

js = (
    ROOT / match.group(1).lstrip("/")
).read_text(encoding="utf-8")


def patch(old, new, expected=1):

    global js

    count = js.count(old)

    if count != expected:
        raise RuntimeError(
            f"Unexpected source version: "
            f"{old[:100]}: {count} matches"
        )

    js = js.replace(old, new)


patch(
    'fetch("/home-news.json",{cache:"no-cache"})',
    'fetch("/country/australia/home-news.json",{cache:"no-cache"})'
)

patch(
    'window.__hn=__j.items',
    'window.__hn=__j.items.filter(a=>a&&a.countryCode==="AU"&&a.status==="published"&&a.editorApproved===true).map((a,i)=>({...a,author:a.author||"RevenueInfoTech Newsdesk",section:i===0?"hero":i<=3?"brief":i<=9?"featured":"latest"}))'
)

patch(
    '__hnA=window.__hnMap(Tn)',
    '__hnA=(Il.length=0,window.__hnMap(Tn))'
)

patch(
    'U=[...B,...__hnA,...Il]',
    'U=[...__hnA]'
)

patch(
    'revenue_infotech_custom_articles',
    'revenue_infotech_australia_custom_articles',
    2
)

patch(
    'revenue_infotech_saved',
    'revenue_infotech_australia_saved',
    2
)

patch(
    '!z.__hn&&z.id!==Y.id',
    'z.id!==Y?.id'
)

patch(
    'z.id!==Y.id',
    'z.id!==Y?.id',
    2
)

patch(
    'window.__hnBase(U,Y).slice(3)',
    'window.__hnBase(U,Y).filter(z=>!window.__hnSec(U,"featured").includes(z)).slice(3)'
)

patch(
    '...window.__hnBase(U,Y)].slice(0,3)',
    '...window.__hnBase(U,Y).filter(z=>!window.__hnSec(U,"brief").includes(z))].slice(0,3)'
)

patch(
    'const b=U.filter(z=>!z.__hn).slice(1,6),a=window.__hnSec(U,"latest")',
    'const a=window.__hnSec(U,"latest"),b=U.filter(z=>!a.includes(z)).slice(1,6)'
)

patch(
    'l.jsx(uv,{heroArticle:Y',
    'Y?l.jsx(uv,{heroArticle:Y'
)

patch(
    'savedIds:q}),l.jsx(dv,{articles:N',
    'savedIds:q}):l.jsx("section",{className:"max-w-7xl mx-auto px-6 py-16 text-center",children:"Australia technology news will appear here after editorial approval."}),l.jsx(dv,{articles:N'
)

patch(
    '(c==="article"||c==="article-detail")&&l.jsx(hv',
    '(c==="article"||c==="article-detail")&&C&&l.jsx(hv'
)

patch(
    'const J=window.location.pathname.toLowerCase();',
    'const J=(window.location.hash.slice(1)||"/").toLowerCase();'
)

patch(
    'window.history.pushState({},"",z)',
    'window.history.pushState({},"","/country/australia/#"+z)'
)

patch(
    'Z=z=>{s(z),r("article-detail"),ue(`/article/${z}`),window.scrollTo({top:0,behavior:"smooth"})}',
    'Z=z=>{const a=U.find(v=>v.id===z);if(a&&/^[a-z0-9-]+$/.test(a.slug)){window.location.assign("/country/australia/articles/"+a.slug+"/");return}if(a){s(z);r("article-detail");ue(`/article/${z}`);window.scrollTo({top:0,behavior:"smooth"})}}'
)

patch(
    'U.filter(z=>z.type===m).length>0?U.filter(z=>z.type===m):U.slice(0,6)',
    'U.filter(z=>z.type===m)'
)

patch(
    'Latest Technical Tutorials & Reports',
    'Latest Australia Technology News'
)

patch(
    'siteTitle:"RevenueInfoTech",siteSubtitle:"Editorial Tech Publication",tickerText:"Latest technology news and editorial updates"',
    'siteTitle:"RevenueInfoTech Australia",siteSubtitle:"Australia Edition",tickerText:"Latest Australian technology news and editorial updates"'
)

patch(
    'A({...rx,...J})',
    'A({...rx,...J,siteTitle:rx.siteTitle,siteSubtitle:rx.siteSubtitle,tickerText:rx.tickerText})'
)

patch(
    'adsEnabled:!0,headerAdEnabled:!0',
    'adsEnabled:!1,headerAdEnabled:!0'
)

patch(
    'tickerText:rx.tickerText})',
    'tickerText:rx.tickerText,adsEnabled:false})'
)

patch(
    'getSettings:()=>jn("/api/settings")',
    'getSettings:()=>Promise.resolve({settings:{}})'
)

patch(
    '["art-1","art-3"]',
    '[]',
    2
)


html = html.replace(
    match.group(1),
    "/country/australia/app.js"
)

html = re.sub(
    r"<title>.*?</title>",
    "<title>Australia Technology News | RevenueInfoTech</title>",
    html,
    count=1,
    flags=re.S
)

html = re.sub(
    r'(<meta name="description" content=")[^"]*',
    r'\g<1>Australian technology news, artificial intelligence, cybersecurity, startups and digital innovation.',
    html,
    count=1
)

html = html.replace(
    '<link rel="canonical" href="https://revenueinfotech.com/" />',
    '<link rel="canonical" href="https://revenueinfotech.com/country/australia/" />'
)

html = html.replace(
    'property="og:url" content="https://revenueinfotech.com/"',
    'property="og:url" content="https://revenueinfotech.com/country/australia/"'
)

html = html.replace(
    'property="og:title" content="RevenueInfoTech | Technology News"',
    'property="og:title" content="Australia Technology News | RevenueInfoTech"'
)

html = html.replace(
    "Technology News, Explained Clearly",
    "Australia Technology News, Explained Clearly"
)

html = html.replace(
    'href="/articles/">published technology articles',
    'href="/country/australia/">published Australian technology articles'
)

html = html.replace(
    '<div id="root"></div>',
    '<nav aria-label="Edition navigation" style="max-width:1200px;margin:12px auto;padding:0 20px;font:600 14px Inter,Arial,sans-serif"><a href="/">Global edition</a> · <a href="/country/germany/">Germany edition</a> · <a href="/country/australia/" aria-current="page">Australia edition</a></nav>\n<div id="root"></div>'
)

(base / "app.js").write_text(
    js,
    encoding="utf-8"
)

(base / "index.html").write_text(
    html,
    encoding="utf-8"
)

print(
    "Created country/australia/index.html "
    "and country/australia/app.js"
)
