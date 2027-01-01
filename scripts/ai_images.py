"""Replace template SVGs with AI illustrations (Cloudflare Workers AI, FLUX.1 schnell)."""
import base64, hashlib, io, json, os, urllib.request
from pathlib import Path

SITE = 'https://revenueinfotech.com'
MODEL = '@cf/black-forest-labs/flux-1-schnell'

def generate(prompt):
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODEL}"
    req = urllib.request.Request(url, data=json.dumps({'prompt': prompt[:2000], 'steps': 4}).encode(),
        headers={'Authorization': f"Bearer {os.environ['CF_API_TOKEN']}", 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as res:
        return base64.b64decode(json.load(res)['result']['image'])

def widescreen(data):
    """Crop to 16:9 and compress; return the original if Pillow is missing."""
    try:
        from PIL import Image
    except ImportError:
        return data
    image = Image.open(io.BytesIO(data)).convert('RGB').crop((0, 224, 1024, 800))
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=78, optimize=True)
    return out.getvalue()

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
        prompt = ('Modern flat vector illustration, dark navy background with cyan accents. '
                  'One large central subject that clearly symbolizes this news, simple uncluttered '
                  'composition, blank screens and plain surfaces. Keep the subject in the middle. '
                  f"News: {item.get('title', '')}. {item.get('summary', '')[:300]}")
        try:
            data = widescreen(generate(prompt))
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
