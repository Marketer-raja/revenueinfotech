"""Release approved stories and maintain original article illustrations."""
import json, re, os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from generate_news_images import ensure_image
from ai_images import add_ai_images
ROOT = Path(__file__).resolve().parent.parent

def parse(value):
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d if d.tzinfo else None
    except (AttributeError, ValueError, TypeError):
        return None

def approved(item):
    return item.get('status') == 'published' and item.get('editorApproved') is True

def main():
    path = ROOT/'home-news.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    now = datetime.now(timezone.utc)
    queue = ROOT/'scheduled-news.json'
    pending = json.loads(queue.read_text(encoding='utf-8')) if queue.exists() else {'items': []}
    last = parse(pending.get('lastReleasedAt'))
    released = 0
    if last and now-last < timedelta(minutes=10):
        print('Publication cooldown active; approved items remain queued.')
    else:
        for i in sorted(pending['items'], key=lambda x: parse(x.get('publishAt')) or datetime.max.replace(tzinfo=timezone.utc)):
            due = parse(i.get('publishAt'))
            if i.get('status') != 'scheduled' or not due or due > now:
                continue
            if i.get('editorApproved') is not True or len(i.get('articleBody','').strip()) < 600 or not all(i.get(k) for k in ('author','title','summary','url','source')):
                continue
            if any(x.get('id') == i.get('id') or x.get('url') == i.get('url') for x in data['items']):
                pending['items'].remove(i)
                continue
            i['status'] = 'published'
            i['published'] = now.isoformat()
            base = re.sub(r'[^a-z0-9]+','-',i['title'].lower()).strip('-')[:80].strip('-') or 'news'
            i['slug'] = base
            if any(x.get('slug') == base for x in data['items']):
                i['slug'] = base+'-'+i['id']
            i['section'] = 'latest'
            data['items'].insert(0,i)
            pending['items'].remove(i)
            pending['lastReleasedAt'] = now.isoformat()
            released += 1
            if released >= 10:
                break
    published = sorted((i for i in data['items'] if approved(i)), key=lambda i: parse(i.get('published')) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    images = sum(ensure_image(i, ROOT) for i in published)
        images += add_ai_images(published, ROOT)
    # Keep older legacy articles, but remove competing hero/brief assignments.
    sections_changed = False
    if published:
        chosen = {id(i): ('hero' if n == 0 else 'brief') for n,i in enumerate(published[:4])}
        for i in data['items']:
            section = chosen.get(id(i))
            if section is None and i.get('section') in ('hero','brief'):
                section = 'latest'
            if section is not None and i.get('section') != section:
                i['section'] = section
                sections_changed = True
    if released or images or sections_changed:
        data['updated'] = now.isoformat()
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')
    print(f'Released {released} approved articles; {len(pending["items"])} queued. Generated {images} illustrations.')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as out:
            out.write(f'released={released}\n')
    new = json.dumps(pending,ensure_ascii=False,indent=2)+'\n'
    if not queue.exists() or queue.read_text(encoding='utf-8') != new:
        queue.write_text(new,encoding='utf-8')

if __name__ == '__main__':
    main()
