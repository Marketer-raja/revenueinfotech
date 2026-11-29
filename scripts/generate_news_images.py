"""Create original, deterministic editorial illustrations without external APIs."""
import hashlib
import html
import re
import textwrap
from pathlib import Path

SITE = 'https://revenueinfotech.com'
ROOT = Path(__file__).resolve().parent.parent

THEMES = [
    ('CYBERSECURITY', r'cyber|breach|ransomware|malware|password|vulnerability|security|hack', '#06b6d4', '<path d="M920 150 1070 205V340Q1070 465 920 525Q770 465 770 340V205Z"/><rect x="865" y="285" width="110" height="90" rx="15"/><path d="M885 285V255a35 35 0 0 1 70 0v30M920 320v25"/>'),
    ('ARTIFICIAL INTELLIGENCE', r'\bai\b|artificial intelligence|openai|chatgpt|gemini|llm|machine learning|agentic', '#a78bfa', '<rect x="805" y="220" width="230" height="230" rx="35"/><path d="M850 220v-60m70 60v-60m70 60v-60M850 450v60m70-60v60m70-60v60M805 270h-60m60 65h-60m60 65h-60m290-130h60m-60 65h60m-60 65h60"/><circle cx="920" cy="335" r="65"/><path d="M880 350l40-70 40 70m-65-23h50"/>'),
    ('CLOUD COMPUTING', r'cloud|aws|azure|server|data center|datacenter', '#60a5fa', '<path d="M800 345a75 75 0 0 1 25-145 100 100 0 0 1 190 20 65 65 0 0 1 15 130H800Z"/><path d="M920 350v60m-120 0h240m-240 0v65m120-65v65m120-65v65"/><rect x="765" y="475" width="70" height="45" rx="8"/><rect x="885" y="475" width="70" height="45" rx="8"/><rect x="1005" y="475" width="70" height="45" rx="8"/>'),
    ('DATA & ANALYTICS', r'analytics|database|data lineage|data science|big data', '#34d399', '<path d="M770 180v310h310M810 450v-90h55v90m35 0V280h55v170m35 0V200h55v250M810 305l110-100 90-55"/>'),
    ('SEMICONDUCTORS', r'chip|semiconductor|processor|gpu|nvidia|\bamd\b|intel', '#fbbf24', '<rect x="800" y="210" width="240" height="240" rx="22"/><rect x="855" y="265" width="130" height="130" rx="12"/><path d="M840 210v-65m80 65v-65m80 65v-65M840 450v65m80-65v65m80-65v65M800 250h-65m65 80h-65m65 80h-65m305-160h65m-65 80h65m-65 80h65"/>'),
    ('SOFTWARE & TECHNOLOGY', r'.*', '#38bdf8', '<rect x="750" y="190" width="340" height="250" rx="20"/><path d="M750 245h340M850 300l-50 40 50 40m140-80 50 40-50 40m-50-100-40 120M820 505h200m-100-65v65"/>'),
]

def ensure_image(item, root=ROOT):
    """Replace missing/branding images only; preserve other editor-selected images."""
    image = str(item.get('image') or '').strip()
    if image and image.rstrip('/').split('?')[0] not in (SITE+'/logo/logo.png', '/logo/logo.png', 'logo/logo.png'):
        return False
    title = str(item.get('title') or 'Technology news')
    category = str(item.get('category') or '')
    label, _, accent, shape = next(t for t in THEMES if re.search(t[1], category+' '+title, re.I))
    ident = hashlib.sha256((str(item.get('id') or item.get('url') or '')+'\n'+title).encode()).hexdigest()[:24]
    lines = textwrap.wrap(title, width=29, break_long_words=True, break_on_hyphens=False)
    if len(lines)>4:
        lines = lines[:4]; lines[-1] = lines[-1][:26].rstrip()+'…'
    headline = ''.join(f'<text x="64" y="{235+i*62}" font-size="46" font-weight="700" fill="#f8fafc">{html.escape(line)}</text>' for i,line in enumerate(lines))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675" role="img" aria-label="{html.escape(title, quote=True)} editorial illustration">
<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#071426"/><stop offset="1" stop-color="#172b49"/></linearGradient><pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="#93c5fd" stroke-opacity=".12"/></pattern></defs>
<rect width="1200" height="675" fill="url(#bg)"/><rect width="1200" height="675" fill="url(#grid)"/><circle cx="930" cy="335" r="235" fill="{accent}" opacity=".08"/><circle cx="930" cy="335" r="205" stroke="{accent}" stroke-opacity=".25" fill="none" stroke-width="2"/><g fill="none" stroke="{accent}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round">{shape}</g>
<g font-family="Arial, sans-serif"><rect x="64" y="68" width="44" height="5" rx="2" fill="{accent}"/><text x="64" y="110" font-size="23" letter-spacing="3" fill="#e2e8f0">REVENUEINFOTECH</text><text x="64" y="165" font-size="24" font-weight="700" fill="{accent}">{label}</text>{headline}<path d="M64 565H1136" stroke="#94a3b8" stroke-opacity=".4"/><text x="64" y="615" font-size="21" fill="#cbd5e1">EDITORIAL ILLUSTRATION · NOT A NEWS PHOTOGRAPH</text></g></svg>'''
    folder = root/'articles'/'illustrations'; folder.mkdir(parents=True, exist_ok=True)
    (folder/f'{ident}.svg').write_text(svg, encoding='utf-8')
    item['image'] = f'{SITE}/articles/illustrations/{ident}.svg'
    return True
