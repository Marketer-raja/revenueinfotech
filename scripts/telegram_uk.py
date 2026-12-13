import re
import os, json, hashlib, urllib.request, urllib.error, subprocess, time
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / 'country/uk'
DRAFTS, STATE, QUEUE = [BASE / p for p in ('editorial-drafts.json','telegram-state.json','scheduled-news.json')]
TOKEN = os.environ['TELEGRAM_UK_BOT_TOKEN']
CHAT_ID = int(os.environ['TELEGRAM_UK_CHAT_ID'])

def now(): return datetime.now(timezone.utc).isoformat()
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def article_id(a):
    source = str(a.get('originalUrl') or a.get('url') or a.get('title')).split('?')[0].split('#')[0].rstrip('/')
    return hashlib.sha256(source.encode()).hexdigest()[:24]
def fingerprint(a): return hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def telegram(method, payload):
    for attempt in range(5):
        delay = 5 * 2**attempt
        try:
            req = urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method='POST')
            with urllib.request.urlopen(req, timeout=60) as response: result=json.load(response)
            if not result.get('ok'): raise RuntimeError(f'Telegram {method} rejected request')
            return result['result']
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                try: delay=max(delay,int(json.loads(exc.read()).get('parameters',{}).get('retry_after',10)))
                except Exception: pass
            elif exc.code not in (500,502,503,504): raise RuntimeError(f'Telegram {method}: HTTP {exc.code}') from None
            error=f'HTTP {exc.code}'
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc: error=type(exc).__name__
        if attempt==4: raise RuntimeError(f'Telegram {method} failed: {error}') from None
        time.sleep(delay)

def send(text, keyboard=None):
    p={'chat_id':CHAT_ID,'text':text,'link_preview_options':{'is_disabled':True}}
    if keyboard: p['reply_markup']={'inline_keyboard':keyboard}
    return telegram('sendMessage',p)
def git(*args): subprocess.run(['git',*args],cwd=ROOT,check=True)
def persist(drafts,state,queue):
    for p,d in ((DRAFTS,drafts),(STATE,state),(QUEUE,queue)):
        p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    git('add',str(DRAFTS),str(STATE),str(QUEUE))
    code=subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT).returncode
    if code==1:
        git('commit','-m','Update UK bulk editorial review')
        git('fetch','origin','international-news-v2')
        git('rebase','origin/international-news-v2')
        git('push','origin','HEAD:international-news-v2')
    elif code: raise RuntimeError('Git state check failed')
def eligible(a,state):
    aid=article_id(a); body=str(a.get('articleBody',''))
    title = str(a.get('title','')) + ' ' + str(a.get('originalTitle',''))
    url = str(a.get('originalUrl') or a.get('sourceUrl') or '')
    if re.search(r"\b(cricket|football|soccer|basketball|tennis|rugby|IPL|ODI|T20|FIFA|how to watch|live stream|free streams|TV channels|celebrity|entertainment|gaming|shopping deals|discount|coupon|horoscope|lottery)\b", title, re.I) or re.search(r"/(entertainment|sports|sport|cricket|football|gaming|deals|movies|television|streaming)/", url, re.I):
        return False
    return (a.get('countryCode')=='GB' and a.get('status')=='draft' and not a.get('editorApproved') and aid not in state['approvedIds'] and aid not in state['rejectedIds'] and bool(a.get('title')) and bool(a.get('summary')) and len(body.split())>=150 and len(body)>=600 and str(a.get('originalUrl') or a.get('url') or '').startswith('https://'))
def chunks(text):
    while len(text)>1800:
        pos=text.rfind('\n',0,1800)
        if pos<900: pos=text.rfind(' ',0,1800)
        if pos<900: pos=1800
        yield text[:pos]; text=text[pos:].lstrip()
    if text: yield text

def acknowledge(cb,text):
    try: telegram('answerCallbackQuery',{'callback_query_id':cb['id'],'text':text})
    except Exception: print('Callback acknowledgement unavailable')

def main():
    drafts,state,queue=map(read,(DRAFTS,STATE,QUEUE))
    for k,v in [('offset',0),('notifiedIds',[]),('approvedIds',[]),('rejectedIds',[]),('activeBatch',None)]: state.setdefault(k,v)
    queue.setdefault('items',[])
    articles=drafts['items']; lookup={article_id(a):a for a in articles}
    def selected_for(batch):
        selected=[lookup.get(aid) for aid in batch['ids']]
        if any(a is None or not eligible(a,state) or fingerprint(a)!=batch['fingerprints'][article_id(a)] for a in selected): return None
        return selected
    updates=telegram('getUpdates',{'offset':state['offset'],'timeout':0,'allowed_updates':['callback_query']})
    for update in updates:
        cb=update.get('callback_query',{}); state['offset']=update['update_id']+1
        if cb.get('from',{}).get('id')!=CHAT_ID or cb.get('message',{}).get('chat',{}).get('id')!=CHAT_ID:
            persist(drafts,state,queue); continue
        action,_,bid=cb.get('data','').partition(':'); batch=state['activeBatch']
        if action not in ('batchapprove','batchreject') or not batch or batch['id']!=bid or not batch.get('ready'):
            persist(drafts,state,queue); acknowledge(cb,'Old or inactive review'); continue
        selected=selected_for(batch)
        if selected is None:
            state['activeBatch']=None; persist(drafts,state,queue); acknowledge(cb,'Drafts changed. Review again.'); continue
        stamp=now()
        for a in selected:
            aid=article_id(a)
            if action=='batchapprove':
                a.update(status='scheduled',editorApproved=True,approvedAt=stamp,publishAt=stamp)
                if not any(article_id(q)==aid for q in queue['items']): queue['items'].append(dict(a))
                state['approvedIds'].append(aid)
            else:
                a.update(status='rejected',editorApproved=False,rejectedAt=stamp); state['rejectedIds'].append(aid)
        state['notifiedIds']=list(dict.fromkeys(state['notifiedIds']+batch['ids'])); state['activeBatch']=None
        persist(drafts,state,queue); acknowledge(cb,'Decision saved')
        send(f'🇬🇧 {len(selected)} UK articles '+('approved and added to the publication queue.' if action=='batchapprove' else 'rejected.')); return
    persist(drafts,state,queue)
    batch=state['activeBatch']
    if batch and batch.get('ready'):
        if selected_for(batch) is not None: print('Existing UK batch awaiting decision'); return
        state['activeBatch']=None; batch=None; persist(drafts,state,queue)
    if not batch:
        candidates=[]; seen=set()
        for a in articles:
            aid=article_id(a)
            if eligible(a,state) and aid not in seen: candidates.append(a); seen.add(aid)
        candidates=candidates[:10]
        if not candidates: print('No eligible UK drafts'); return
        batch={'id':os.urandom(12).hex(),'ids':[article_id(a) for a in candidates],'fingerprints':{article_id(a):fingerprint(a) for a in candidates},'sent':0,'ready':False}
        state['activeBatch']=batch; persist(drafts,state,queue)
    selected=selected_for(batch)
    if selected is None:
        state['activeBatch']=None; persist(drafts,state,queue); return
    for i in range(batch['sent'],len(selected)):
        a=selected[i]
        text=f"🇬🇧 UK article {i+1}/{len(selected)}\n\n{a['title']}\n\n{a['summary']}\n\n{a['articleBody']}\n\nCategory: {a.get('category','Technology')}\nSource: {a.get('originalUrl') or a.get('url')}"
        for part in chunks(text): send(part)
        batch['sent']=i+1; persist(drafts,state,queue)
    count=len(selected)
    summary=f'🇬🇧 UK — Bulk editorial review\n\n{count} articles ready for review.\n\n'+'\n'.join(f'{i+1}. {a["title"][:180]}' for i,a in enumerate(selected))+'\n\nVerify every article and source before approving.'
    send(summary,[[{'text':f'✅ Approve all {count}','callback_data':'batchapprove:'+batch['id']},{'text':'❌ Reject batch','callback_data':'batchreject:'+batch['id']}]])
    batch['ready']=True; state['notifiedIds']=list(dict.fromkeys(state['notifiedIds']+batch['ids'])); persist(drafts,state,queue)
    print(f'UK bulk review sent: {count} articles')

if __name__=='__main__': main()
