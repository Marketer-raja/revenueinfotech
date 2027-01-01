"""Replace template SVGs with AI illustrations (Cloudflare Workers AI, FLUX.1 schnell)."""
import base64, hashlib, json, os, urllib.request
from pathlib import Path

SITE = 'https://revenueinfotech.com'
MODEL = '@cf/black-forest-labs/flux-1-schnell'

def generate(prompt):
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODEL}"
    req = urllib.request.Request(url, data=json.dumps({'prompt': prompt[:2000], 'steps': 4}).encode(),
        headers={'Authorization': f"Bearer {os.environ['CF_API_TOKEN']}", 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as res:
        return base64.b64decode(json.load(res)['result']['image'])

def add_ai_images(items, root, limit=5):
    if not (os.getenv('CF_ACCOUNT_ID') and os.getenv('CF_API_TOKEN')):
        return 0
    done = 0
    for item in items:
        if done >= limit:
            break
        old = str(item.get('image') or '')
        if not (old.startswith(SITE + '/articles/illustrations/') and old.endswith('.svg')):
            continue
        prompt = ('Editorial illustration for a technology news story, wide centered composition, '
                  'showing the specific subject through concrete objects and a scene. '
                  'No text, no letters, no logos, no real people. '
                  f"Story: {item.get('title', '')}. {item.get('summary', '')[:500]}")
        try:
            data = generate(prompt)
        except Exception as error:
            print('AI image failed, keeping SVG:', error)
            break
        name = hashlib.sha256(old.encode()).hexdigest()[:24] + '.jpg'
        folder = Path(root) / 'articles' / 'illustrations'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
        item['image'] = f'{SITE}/articles/illustrations/{name}'
        done += 1
    return done
