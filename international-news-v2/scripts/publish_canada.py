import json, hashlib, html, re, textwrap
from pathlib import Path
from datetime import datetime, timezone, timedelta
from build_articles import article_html, safe_http_url
ROOT=Path(__file__).resolve().parent.parent
BASE=ROOT/'country/canada'
DRAFTS,QUEUE,PUBLISHED,STATE=[BASE/p for p in ('editorial-drafts.json','scheduled-news.json','home-news.json','telegram-state.json')]
SITE='https://revenueinfotech.com'; PREFIX='/country/canada'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p,d): p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def article_id(a):
    source=str(a.get('originalUrl') or a.get('url') or a.get('title')).split('?')[0].split('#')[0].rstrip('/')
    return hashlib.sha256(source.encode()).hexdigest()[:24]
def parse_date(v):
    try:
        d=datetime.fromisoformat(str(v).replace('Z','+00:00')); return d if d.tzinfo else None
    except (ValueError,TypeError): return None

def generate_image(a,aid):
    folder=BASE/'images'; folder.mkdir(parents=True,exist_ok=True)
    category=str(a.get('category','Technology'))
    accent={'AI':'#7c3aed','Artificial Intelligence':'#7c3aed','Cybersecurity':'#0891b2','Cloud Computing':'#2563eb','Startups':'#059669','Software':'#4f46e5','Hardware':'#0284c7','Enterprise Technology':'#0d9488','Telecommunications':'#6366f1'}.get(category,'#dc2626')
    lines=textwrap.wrap(str(a['title']),width=36)
    if len(lines)>5: lines=lines[:5]; lines[-1]+='...'
    title=''.join(f'<text x="65" y="{230+i*65}" font-size="47" font-weight="bold" fill="white">{html.escape(line)}</text>' for i,line in enumerate(lines))
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675"><rect width="1200" height="675" fill="#111827"/><circle cx="1040" cy="310" r="210" fill="{accent}" opacity="0.15"/><circle cx="1040" cy="310" r="150" fill="none" stroke="{accent}" stroke-width="3"/><rect x="65" y="45" width="55" height="10" fill="#e4002b"/><rect x="120" y="45" width="55" height="10" fill="white"/><rect x="175" y="45" width="55" height="10" fill="#e4002b"/><g font-family="Arial, sans-serif"><text x="65" y="105" fill="white" font-size="25" letter-spacing="3">REVENUEINFOTECH | CANADA</text><text x="65" y="165" fill="{accent}" font-size="24" font-weight="bold">{html.escape(category.upper())}</text>{title}<line x1="65" y1="590" x2="1135" y2="590" stroke="#475569"/><text x="65" y="630" fill="#cbd5e1" font-size="19">EDITORIAL ILLUSTRATION - NOT A NEWS PHOTOGRAPH</text></g></svg>'''
    (folder/f'{aid}.svg').write_text(svg,encoding='utf-8'); return f'{SITE}{PREFIX}/images/{aid}.svg'

def main():
    drafts,queue,published,state=map(read,(DRAFTS,QUEUE,PUBLISHED,STATE))
    now=datetime.now(timezone.utc); last=parse_date(queue.get('lastReleasedAt'))
    if last and now-last<timedelta(minutes=10): print('Canada publication cooldown active'); return
    approved=set(state.get('approvedIds',[])); rejected=set(state.get('rejectedIds',[]))
    pub=published.setdefault('items',[]); existing={article_id(a) for a in pub}; draft_map={article_id(a):a for a in drafts.get('items',[])}
    remaining=[]; released=0
    for a in queue.get('items',[]):
        aid=article_id(a); draft=draft_map.get(aid); due=parse_date(a.get('publishAt'))
        if aid in rejected or aid in existing: continue
        if released>=10 or a.get('countryCode')!='CA' or a.get('status')!='scheduled' or a.get('editorApproved') is not True or aid not in approved or not draft or draft.get('status')!='scheduled' or draft.get('editorApproved') is not True or draft.get('countryCode')!='CA' or not due or due>now:
            remaining.append(a); continue
        body=str(a.get('articleBody','')); url=str(a.get('originalUrl') or a.get('url') or '')
        if len(body)<600 or len(body.split())<150 or not a.get('title') or not a.get('summary') or not safe_http_url(url): remaining.append(a); continue
        slug=(re.sub(r'[^a-z0-9]+','-',a['title'].lower()).strip('-')[:70].rstrip('-') or 'technology-news')+'-'+aid[:12]
        a.update(id=aid,slug=slug,url=url,status='published',editorApproved=True,published=now.isoformat(),section='latest')
        a['image']=generate_image(a,aid)
        folder=BASE/'articles'/slug; folder.mkdir(parents=True,exist_ok=True)
        page=article_html(a,slug).replace(f'{SITE}/articles/{slug}/',f'{SITE}{PREFIX}/articles/{slug}/').replace('href="/articles/"','href="/country/canada/"').replace(f'src="{a["image"]}"',f'src="{PREFIX}/images/{aid}.svg"').replace('index,follow,max-image-preview:large','noindex,follow')
        (folder/'index.html').write_text(page,encoding='utf-8')
        pub.insert(0,a); existing.add(aid); draft.update(status='published',published=now.isoformat(),slug=slug,image=a['image']); released+=1
    queue['items']=remaining
    if released:
        queue['lastReleasedAt']=now.isoformat(); published.update(updated=now.isoformat(),country='Canada',countryCode='CA',editorApproved=True); save(PUBLISHED,published); save(DRAFTS,drafts)
    save(QUEUE,queue); print(f'Released Canada articles: {released}; remaining: {len(remaining)}')
if __name__=='__main__': main()
