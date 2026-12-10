#!/usr/bin/env python3
"""Builds the blog for ashmandhyan.com.

Write posts as Markdown in _blog/posts/ (folders starting with _ are not served by GitHub Pages):

    ---
    title: What CPG brands get wrong about social commerce
    date: 2026-12-15
    topics: marketing, startups
    summary: One or two sentences for the list, search results and link previews.
    ---
    Post body in Markdown...

Optional front matter: slug, draft: true, image (path to a cover image inside the repo).

Run:  python3 _blog/build.py            (publishes posts, skips drafts)
      python3 _blog/build.py --preview  (also builds drafts and samples, for checking only)

Outputs blog/ (index, one page per post, one page per topic, feed.xml, share images),
updates sitemap.xml and the "From the blog" strip on the homepage.
"""
import html, json, math, os, re, sys, datetime
import markdown, yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, '_blog', 'site.json')))  # {"ga4": "G-...", "disqus": "shortname"}
GA = CFG.get('ga4', '').strip()
if GA.startswith('GTM-'):  # Google tag container, as Google Analytics now hands it out
    GA_TAG = f'<script async src="https://www.googletagmanager.com/gtm.js?id={GA}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());</script>'
elif GA:  # classic G- measurement ID
    GA_TAG = f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{GA}");</script>'
else:
    GA_TAG = ''
DISQUS = CFG.get('disqus', '').strip()
SUBSTACK = re.sub(r'^https?://|\.substack\.com.*$', '', CFG.get('substack', '').strip())  # e.g. "ashmandhyan" for ashmandhyan.substack.com
SUBSCRIBE = (f'<aside class="subscribe" id="subscribe"><p class="px">SAVE YOUR PROGRESS</p><h2>Get the next post by email</h2>'
             f'<p>Marketing, AI, motorbikes, startups and life. No spam, unsubscribe anytime.</p>'
             f'<iframe src="https://{SUBSTACK}.substack.com/embed" title="Subscribe to Ash Mandhyan on Substack" loading="lazy" frameborder="0" scrolling="no"></iframe></aside>') if SUBSTACK else ''
SRC = os.path.join(ROOT, '_blog', 'posts')
OUT = os.path.join(ROOT, 'blog')
SITE = 'https://ashmandhyan.com'
PREVIEW = '--preview' in sys.argv

TOPICS = [  # id, label, colour, one-line description used on the topic page
    ('marketing', 'Marketing', '#ff5a36', 'Brands, creators, social commerce and what actually moves the needle.'),
    ('ai', 'AI', '#9b7bff', 'AI tools I use, break and occasionally trust.'),
    ('motorbikes', 'Motorbikes', '#33d6a6', 'Rides, routes and gear, from Manila traffic to the Himalayas.'),
    ('life', 'Life', '#5aa9ff', 'Family, travel, learning and everything between quests.'),
    ('money', 'Business & Money', '#ffcf3f', 'Running a business, managing money and making the numbers work.'),
    ('startups', 'Startups', '#ff9ecb', 'Starting things: what worked, what broke and what I would do again.'),
]
TOPIC = {t[0]: t for t in TOPICS}

def esc(s): return html.escape(s, quote=True)

def parse(path):
    raw = open(path, encoding='utf-8').read()
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', raw, re.S)
    if not m: raise SystemExit(f'{path}: missing front matter')
    meta = {str(k).lower(): v for k, v in (yaml.safe_load(m.group(1)) or {}).items()}
    for k in ('title', 'date', 'topics', 'summary'):
        if not meta.get(k): raise SystemExit(f'{path}: front matter needs "{k}"')
    t = meta['topics']
    topics = [str(x).strip().lower() for x in (t if isinstance(t, list) else str(t).split(',')) if str(x).strip()]
    d = meta['date']
    date = d.date() if isinstance(d, datetime.datetime) else d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d)[:10])
    bad = [t for t in topics if t not in TOPIC]
    if bad: raise SystemExit(f'{path}: unknown topic(s) {bad}; use {list(TOPIC)}')
    base = os.path.basename(path)[:-3]
    slug = str(meta.get('slug') or re.sub(r'^\d{4}-\d{2}-\d{2}-', '', base))
    body_md = m.group(2)
    words = len(re.findall(r'\w+', body_md))
    body = markdown.markdown(body_md, extensions=['extra', 'sane_lists', 'smarty'])
    body = re.sub(r'<a href="(https?://)', r'<a rel="noopener" target="_blank" href="\1', body)
    body = re.sub(r'<script async src="https://www\.tiktok\.com/embed\.js"></script>', '', body)  # loaded lazily by TRACK_JS
    return dict(title=str(meta['title']), date=date, topics=topics,
                summary=str(meta['summary']), slug=slug, body=body, words=words,
                mins=max(1, math.ceil(words / 220)), draft=meta.get('draft') in (True, 'true', 'True'),
                sample=base.startswith('sample-'), image=meta.get('image') or None, image_alt=str(meta.get('image_alt') or ''), caption=str(meta.get('image_caption') or ''), card_title=meta.get('card_title'))

def fmt(d): return f'{d.day} {d.strftime("%b %Y")}'

# ---------- shared chrome ----------
LOGO = open(os.path.join(ROOT, '_blog', 'logo.svg'), encoding='utf-8').read().strip()
LOGO_REUSE = re.sub(r'<defs>.*?</defs>', '', LOGO, flags=re.S)  # second copy on a page reuses the first one's glyph
FAVICON = re.search(r'<link rel="icon"[^>]*>', open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()).group(0)

def chip(t, current=None, count=None, link=True):
    tid, label, col, _ = TOPIC[t]
    cnt = f'<span class="n">{count}</span>' if count is not None else ''
    cur = ' aria-current="page"' if current == tid else ''
    inner = f'<i style="background:{col}"></i>{esc(label)}{cnt}'
    return f'<a class="chip" href="/blog/topic/{tid}/"{cur}>{inner}</a>' if link else f'<span class="chip">{inner}</span>'

def page(title, desc, path, body, og_image=None, og_type='website', jsonld=None, noindex=False, share_title=None, article=None):
    url = SITE + path
    img = og_image or SITE + '/og.png'
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ''
    robots = 'noindex, follow' if noindex else 'index, follow, max-image-preview:large'
    st = share_title or title
    art = ''
    if article:  # tells LinkedIn, Google and others this is a dated article by Ash
        art = (f'<meta name="author" content="Ash Mandhyan">\n<meta property="article:published_time" content="{article["date"].isoformat()}T09:00:00+08:00">\n'
               f'<meta property="article:author" content="https://www.linkedin.com/in/ashmandhyan/">\n<meta property="article:section" content="{esc(TOPIC[article["topics"][0]][1])}">\n'
               + ''.join(f'<meta property="article:tag" content="{esc(TOPIC[t][1])}">\n' for t in article['topics']))
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#191530">
{FAVICON}
<link rel="alternate" type="application/rss+xml" title="Ash Mandhyan's blog" href="/blog/feed.xml">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Ash Mandhyan">
<meta property="og:title" content="{esc(st)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(st)}">
{art}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(st)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{img}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Press+Start+2P&family=Rubik:ital,wght@0,400;0,500;0,700;0,800;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/blog/blog.css">
{ld}
{GA_TAG}
</head>
<body>
<header class="top">
  <div class="wrap">
    <a class="logo" href="/" aria-label="Ash Mandhyan, home">{LOGO}</a>
    <nav aria-label="Main">
      <a href="/#quests"><span class="full">Quest log</span><span class="short" aria-hidden="true">Quests</span></a>
      <a href="/#side"><span class="full">Side quests</span><span class="short" aria-hidden="true">Side</span></a>
      <a href="/#start"><span class="full">Press start</span><span class="short" aria-hidden="true">Start</span></a>
      <a href="/blog/" aria-current="page"><span class="full">Blog</span><span class="short" aria-hidden="true">Blog</span></a>
    </nav>
  </div>
</header>
<main>
{body}
</main>
<footer class="foot">
  <div class="wrap">
    <span>© {datetime.date.today().year} Ash Mandhyan · No continues were harmed.</span>
    <span class="links"><a href="/blog/feed.xml">RSS</a><a href="/">Back to title screen</a></span>
  </div>
</footer>
{TRACK_JS}
</body>
</html>
'''

def card(p):
    chips = ''.join(chip(t, link=False) for t in p['topics'])
    flag = ' <span class="draft px">DRAFT</span>' if (p['draft'] or p['sample']) else ''
    return f'''<li class="post-card" data-topics="{' '.join(p['topics'])}">
  <a class="stretch" href="/blog/{p['slug']}/"><h2>{esc(p['title'])}{flag}</h2></a>
  <p>{esc(p['summary'])}</p>
  <div class="meta"><time datetime="{p['date'].isoformat()}">{fmt(p['date'])}</time><span>{p['mins']} min read</span><span class="chips">{chips}</span></div>
</li>'''

def filters(posts, current=None):
    counts = {t[0]: sum(t[0] in p['topics'] for p in posts) for t in TOPICS}
    allcur = ' aria-current="page"' if current is None else ''
    out = [f'<a class="chip all" href="/blog/"{allcur}>All<span class="n">{len(posts)}</span></a>']
    out += [chip(t[0], current, counts[t[0]]) for t in TOPICS]
    return '<nav class="filters" aria-label="Filter by topic">' + ''.join(out) + '</nav>'

def listing(posts, shown, heading, intro, current=None):
    items = ''.join(card(p) for p in shown) or '<li class="empty"><p class="px">NO POSTS YET</p><p>First one is loading. Check back soon, or see <a href="/blog/">everything else</a>.</p></li>'
    return f'''<section class="band blog-head"><div class="wrap">
  <p class="kicker px">PATCH NOTES</p>
  <h1>{esc(heading)}</h1>
  <p class="lede">{esc(intro)}</p>
  {filters(posts, current)}
</div></section>
<section class="band list"><div class="wrap"><ul class="posts">{items}</ul></div></section>'''

# Sends contact and share clicks to Google Analytics as events (contact_email_click,
# contact_email_copy, share_click; parameters click_location, share_network), and loads TikTok embeds only when they scroll near view, so phones open the page faster.
TRACK_JS = """<script>(function(){var dl=window.dataLayer=window.dataLayer||[];var ev=function(n,p){if(window.gtag)gtag('event',n,p);else dl.push(['event',n,p]);};
document.addEventListener('click',function(e){var a=e.target.closest('a,button');if(!a)return;var h=a.getAttribute('href')||'';
if(h.indexOf('mailto:')===0)ev('contact_email_click',{click_location:location.pathname});
else if(a.classList.contains('copy')&&a.dataset.email)ev('contact_email_copy',{click_location:location.pathname});
else if(a.classList.contains('sh'))ev('share_click',{share_network:(a.querySelector('span')||a).textContent.trim(),click_location:location.pathname});});
var t=document.querySelector('.tiktok-embed');if(t){var go=function(){if(go.d)return;go.d=1;var s=document.createElement('script');s.src='https://www.tiktok.com/embed.js';s.async=true;document.body.appendChild(s);};
if('IntersectionObserver' in window){var o=new IntersectionObserver(function(es){if(es.some(function(x){return x.isIntersecting})){o.disconnect();go();}},{rootMargin:'600px'});o.observe(t);}else go();}})();</script>"""

SHARE_ICONS = {
    'linkedin': '<path d="M4 3h3v3H4zM4 8h3v9H4zM9 8h3v1.3c.6-.9 1.7-1.6 3-1.6 2.3 0 3 1.4 3 3.8V17h-3v-5c0-1-.3-1.7-1.3-1.7S12 11 12 12v5H9z"/>',
    'x': '<path d="M3 3h4.2l3.4 4.7L14.6 3H17l-5.3 6.1L17.5 17h-4.2l-3.7-5.1L5.1 17H2.7l5.7-6.5z"/>',
    'whatsapp': '<path d="M10 2.5a7.5 7.5 0 0 0-6.4 11.4L2.5 17.5l3.7-1a7.5 7.5 0 1 0 3.8-14zm4.2 10.4c-.2.5-1 1-1.5 1-.4.1-.9.1-1.5-.1-.3-.1-.8-.3-1.4-.5-2.4-1.1-4-3.5-4.1-3.7-.1-.2-1-1.3-1-2.5s.6-1.8.9-2c.2-.3.5-.3.6-.3h.5c.2 0 .4 0 .5.4l.7 1.8c.1.1.1.3 0 .5l-.3.4-.3.4c-.1.1-.2.3-.1.5.2.3.7 1.2 1.6 1.9 1 .9 1.9 1.2 2.2 1.3.2.1.4.1.5-.1l.7-.8c.2-.2.3-.2.5-.1l1.7.8c.2.1.4.2.4.3.1.1.1.6-.1 1.1z"/>',
    'copy': '<path d="M6 2h9v11h-2V4H6zM3 6h9v12H3z"/>',
}
def icon(k): return f'<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" fill="currentColor">{SHARE_ICONS[k]}</svg>'

def hero(p):
    if not p['image']: return ''
    cap = f'<figcaption>{esc(p["caption"])}</figcaption>' if p['caption'] else ''
    return f'<figure class="hero-img"><img src="{esc(p["image"])}" alt="{esc(p["image_alt"])}" width="1600" height="1200" loading="eager">{cap}</figure>'

def prevnext(p, posts):
    i = posts.index(p)
    older = posts[i + 1] if i + 1 < len(posts) else None   # posts are newest first
    newer = posts[i - 1] if i > 0 else None
    if not (older or newer): return ''
    cell = lambda o, cls, label: (f'<a class="pn {cls}" href="/blog/{o["slug"]}/"><span class="px">{label}</span><b>{esc(o["title"])}</b></a>'
                                  if o else '<span class="pn empty"></span>')
    return f'<nav class="prevnext" aria-label="More posts">{cell(older, "prev", "◀ PREVIOUS")}{cell(newer, "next", "NEXT ▶")}</nav>'

def comments(p, url):
    if not DISQUS: return ''
    return (f'<section class="comments" id="comments"><h2 class="px">COMMENTS</h2><p class="c-note">Sign in with Google, Facebook or X to join the conversation.</p>'
            f'<div id="disqus_thread"></div>'
            f'<script>var disqus_config=function(){{this.page.url="{url}";this.page.identifier="{p["slug"]}";this.page.title={json.dumps(p["title"])}}};'
            f'(function(){{var d=document,s=d.createElement("script");s.src="https://{DISQUS}.disqus.com/embed.js";s.setAttribute("data-timestamp",+new Date());(d.head||d.body).appendChild(s)}})();</script></section>')

def post_page(p, posts):
    url = f'{SITE}/blog/{p["slug"]}/'
    q = lambda s: re.sub(r'[^A-Za-z0-9_.~-]', lambda m: ''.join(f'%{b:02X}' for b in m.group(0).encode()), s)
    tag = lambda src: q(url + f'?utm_source={src}&utm_medium=social&utm_campaign=share')
    share = (f'<a class="sh" href="https://www.linkedin.com/sharing/share-offsite/?url={tag("linkedin")}" target="_blank" rel="noopener">{icon("linkedin")}<span>LinkedIn</span></a>'
             f'<a class="sh" href="https://x.com/intent/post?url={tag("x")}&amp;text={q(p["title"])}" target="_blank" rel="noopener">{icon("x")}<span>X</span></a>'
             f'<a class="sh" href="https://wa.me/?text={q(p["title"] + " " + url + "?utm_source=whatsapp&utm_medium=social&utm_campaign=share")}" target="_blank" rel="noopener">{icon("whatsapp")}<span>WhatsApp</span></a>'
             f'<button class="sh copy" type="button" data-url="{url}">{icon("copy")}<span>Copy link</span></button>')
    related = [o for o in posts if o is not p and set(o['topics']) & set(p['topics'])][:3]
    rel_html = ''
    if related:
        rel_html = '<aside class="related"><h2 class="px">NEXT QUEST</h2><ul class="posts">' + ''.join(card(o) for o in related) + '</ul></aside>'
    chips = ''.join(chip(t) for t in p['topics'])
    img = f'{SITE}/blog/og/{p["slug"]}.png?v={CARD_V}'  # bump CARD_V when the card design changes, so LinkedIn fetches the new image
    ld = {'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': p['title'], 'description': p['summary'],
          'datePublished': p['date'].isoformat(), 'mainEntityOfPage': url, 'url': url, 'image': img,
          'wordCount': p['words'], 'keywords': [TOPIC[t][1] for t in p['topics']], 'inLanguage': 'en',
          'author': {'@type': 'Person', '@id': f'{SITE}/#ash', 'name': 'Ash Mandhyan', 'url': SITE + '/'},
          'publisher': {'@type': 'Person', '@id': f'{SITE}/#ash', 'name': 'Ash Mandhyan'},
          'isPartOf': {'@type': 'Blog', '@id': f'{SITE}/blog/#blog', 'name': "Ash Mandhyan's blog", 'url': f'{SITE}/blog/'}}
    body = f'''<article class="band post"><div class="wrap narrow">
  <a class="back" href="/blog/">← All posts</a>
  <h1>{esc(p['title'])}</h1>
  <div class="meta"><time datetime="{p['date'].isoformat()}">{fmt(p['date'])}</time><span>{p['mins']} min read</span><span class="chips">{chips}</span></div>
  <div class="share" aria-label="Share this post">{share}</div>
  {hero(p)}
  <div class="prose">{p['body']}</div>
  <div class="share end" aria-label="Share this post"><span class="px">SHARE THE LOOT</span>{share}</div>
  {prevnext(p, posts)}
  <div class="author">
    <a href="/" class="author-logo" aria-hidden="true" tabindex="-1">{LOGO_REUSE}</a>
    <div><p><b>Ash Mandhyan</b> helps big brands grow on TikTok. Before that: Facebook, Lazada and two startups of his own. Off the clock he rides, games and breaks AI tools.</p>
    <p class="links"><a href="/">About me</a><a href="https://www.linkedin.com/in/ashmandhyan/" rel="me noopener" target="_blank">LinkedIn</a><a href="mailto:newquest@ashmandhyan.com">newquest@ashmandhyan.com</a></p></div>
  </div>
  {SUBSCRIBE}
  {comments(p, url)}
  {rel_html}
</div></article>
<script>document.querySelectorAll('.copy').forEach(b=>b.addEventListener('click',async()=>{{const s=b.querySelector('span');try{{await navigator.clipboard.writeText(b.dataset.url);s.textContent='Copied!'}}catch(e){{s.textContent=b.dataset.url}}setTimeout(()=>s.textContent='Copy link',2500)}}));</script>'''
    return page(f'{p["title"]} · Ash Mandhyan', p['summary'], f'/blog/{p["slug"]}/', body, og_image=img, og_type='article', jsonld=ld, share_title=p['title'], article=p)

# ---------- share images ----------
CARD_V = '2'

def og_image(p, path):
    """Share card for LinkedIn, X and WhatsApp: big headline on the site's yellow, Ash's pixel character on the right.
    Optional front matter `card_title` sets a shorter, punchier headline for the card only."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 630
    INK, YEL, TOM = '#191530', '#ffcf3f', '#ff5a36'
    im = Image.new('RGB', (W, H), YEL); d = ImageDraw.Draw(im)
    fdir = next(d for d in ('/usr/share/fonts/opentype/inter/', '/usr/share/fonts/truetype/inter/') if os.path.isdir(d))
    title_font = lambda n: ImageFont.truetype(fdir + 'InterDisplay-Black.otf' if os.path.exists(fdir + 'InterDisplay-Black.otf') else fdir + 'Inter-Black.otf', n)
    small = ImageFont.truetype(fdir + 'Inter-Bold.otf', 28)
    # right-hand panel with the character, like the homepage hero
    px0, py0, px1, py1 = 812, 48, W - 48, H - 48
    d.rounded_rectangle([px0 + 10, py0 + 10, px1 + 10, py1 + 10], 26, fill=INK)          # hard shadow
    d.rounded_rectangle([px0, py0, px1, py1], 26, fill='#2a2450', outline=INK, width=6)
    d.rectangle([px0 + 6, py1 - 120, px1 - 6, py1 - 6], fill='#33d6a6')                   # ground
    d.rectangle([px0 + 6, py1 - 126, px1 - 6, py1 - 120], fill=INK)
    sp = json.load(open(os.path.join(ROOT, '_blog', 'ash_sprite.json')))
    s = 17; sw = len(sp['map'][0]) * s; sh = len(sp['map']) * s
    ox = (px0 + px1) // 2 - sw // 2; oy = py1 - 120 - sh + 6
    for y, row in enumerate(sp['map']):
        for x, c in enumerate(row):
            if c in sp['pal']: d.rectangle([ox + x * s, oy + y * s, ox + (x + 1) * s - 1, oy + (y + 1) * s - 1], fill=sp['pal'][c])
    for cx, cy in ((px0 + 52, py0 + 70), (px1 - 70, py0 + 120), (px0 + 70, py0 + 190)):         # coins
        d.rectangle([cx, cy, cx + 22, cy + 22], fill=YEL); d.rectangle([cx + 8, cy + 4, cx + 13, cy + 17], fill='#d9a91f')
    # kicker
    kick = 'ASH MANDHYAN · BLOG'
    kw = d.textlength(kick, font=small)
    d.rounded_rectangle([64, 64, 64 + kw + 36, 112], 10, fill=INK); d.text((82, 72), kick, font=small, fill=YEL)
    # headline: as big as fits in four lines
    text = str(p.get('card_title') or p['title'])
    maxw = px0 - 64 - 56
    size = 84
    while True:
        f = title_font(size); lines = []; cur = ''
        for w in text.split():
            t = (cur + ' ' + w).strip()
            if d.textlength(t, font=f) <= maxw: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
        if (len(lines) <= 4 and len(lines) * size * 1.08 <= 380) or size <= 44: break
        size -= 4
    y = 140 + (380 - int(len(lines) * size * 1.08)) // 2
    for ln in lines:
        d.text((64, y), ln, font=f, fill=INK); y += int(size * 1.08)
    # footer: byline + topics
    x = 64
    for t in p['topics'][:2]:
        _, label, col, _ = TOPIC[t]
        d.rectangle([x, 548, x + 16, 564], fill=col, outline=INK, width=2); d.text((x + 26, 540), label, font=small, fill='#57526f'); x += d.textlength(label, font=small) + 60
    im.quantize(96).save(path, optimize=True)

# ---------- build ----------
def build():
    files = sorted(f for f in os.listdir(SRC) if f.endswith('.md'))
    posts = [parse(os.path.join(SRC, f)) for f in files]
    posts = [p for p in posts if PREVIEW or not (p['draft'] or p['sample'])]
    posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)
    slugs = [p['slug'] for p in posts]
    if len(set(slugs)) != len(slugs): raise SystemExit('duplicate slugs')
    os.makedirs(os.path.join(OUT, 'og'), exist_ok=True)
    w = lambda rel, s: (os.makedirs(os.path.dirname(os.path.join(OUT, rel)), exist_ok=True), open(os.path.join(OUT, rel), 'w', encoding='utf-8').write(s))
    blog_ld = {'@context': 'https://schema.org', '@type': 'Blog', '@id': f'{SITE}/blog/#blog', 'name': "Ash Mandhyan's blog", 'url': f'{SITE}/blog/',
               'author': {'@type': 'Person', '@id': f'{SITE}/#ash', 'name': 'Ash Mandhyan'}, 'inLanguage': 'en'}
    w('index.html', page("Blog · Ash Mandhyan: marketing, AI, motorbikes, startups and life", 'Notes from Ash Mandhyan on marketing, AI, motorbikes, startups, business and money, and life. Filter by topic.',
                         '/blog/', listing(posts, posts, 'Blog', 'Notes on marketing, AI, motorbikes, startups, money and life. Pick a topic or read them all.'), jsonld=blog_ld, noindex=not posts))
    for tid, label, col, desc in TOPICS:
        shown = [p for p in posts if tid in p['topics']]
        w(f'topic/{tid}/index.html', page(f'{label} · Ash Mandhyan\'s blog', f'{desc} Posts by Ash Mandhyan.', f'/blog/topic/{tid}/',
                                          listing(posts, shown, label, desc, tid), noindex=not shown))
    for p in posts:
        w(f'{p["slug"]}/index.html', post_page(p, posts))
        og_image(p, os.path.join(OUT, 'og', p['slug'] + '.png'))
    # feed
    items = ''.join(f'''<item><title>{esc(p['title'])}</title><link>{SITE}/blog/{p['slug']}/</link><guid>{SITE}/blog/{p['slug']}/</guid><pubDate>{datetime.datetime.combine(p['date'], datetime.time(9)).strftime('%a, %d %b %Y %H:%M:%S +0800')}</pubDate><description>{esc(p['summary'])}</description>{''.join(f'<category>{esc(TOPIC[t][1])}</category>' for t in p['topics'])}</item>''' for p in posts[:20])
    w('feed.xml', f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Ash Mandhyan\'s blog</title><link>{SITE}/blog/</link><description>Marketing, AI, motorbikes, startups, money and life.</description><language>en</language>{items}</channel></rss>\n')
    # sitemap
    urls = [('/', datetime.date.today())]
    if posts:
        urls.append(('/blog/', posts[0]['date']))
        for tid, *_ in TOPICS:
            tp = [p for p in posts if tid in p['topics']]
            if tp: urls.append((f'/blog/topic/{tid}/', tp[0]['date']))
        urls += [(f'/blog/{p["slug"]}/', p['date']) for p in posts]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(
        f'  <url><loc>{SITE}{u}</loc><lastmod>{d.isoformat()}</lastmod></url>\n' for u, d in urls) + '</urlset>\n'
    open(os.path.join(ROOT, 'sitemap.xml'), 'w').write(sm)
    # homepage strip
    hp = os.path.join(ROOT, 'index.html'); s = open(hp, encoding='utf-8').read()
    a, b = '<!--BLOG-LATEST-->', '<!--/BLOG-LATEST-->'
    if a in s:
        strip = ''
        if posts:
            cards = ''.join(f'<li><a href="/blog/{p["slug"]}/"><span class="bl-date">{fmt(p["date"])} · {esc(", ".join(TOPIC[t][1] for t in p["topics"]))}</span><b>{esc(p["title"])}</b></a></li>' for p in posts[:3])
            strip = f'<section class="band blogstrip" id="blog"><div class="wrap"><div class="sec-head"><h2 class="px">Patch notes</h2><p>Fresh from the blog: marketing, AI, motorbikes, startups, money and life.</p></div><ul class="bl">{cards}</ul><a class="btn" href="/blog/">Read the blog</a></div></section>'
        s = s[:s.index(a) + len(a)] + strip + s[s.index(b):]
    a, b = '<!--GA-->', '<!--/GA-->'
    if a in s: s = s[:s.index(a) + len(a)] + GA_TAG + s[s.index(b):]
    a, b = '<!--SUBSCRIBE-->', '<!--/SUBSCRIBE-->'
    if a in s: s = s[:s.index(a) + len(a)] + (f'<section class="band"><div class="wrap narrow">{SUBSCRIBE}</div></section>' if SUBSCRIBE else '') + s[s.index(b):]
    a, b = '<!--TRACK-->', '<!--/TRACK-->'
    if a in s: s = s[:s.index(a) + len(a)] + TRACK_JS + s[s.index(b):]
    a, b = '<!--BLOG-NAV-->', '<!--/BLOG-NAV-->'
    if a in s:
        nav = '<a href="/blog/"><span class="full">Blog</span><span class="short" aria-hidden="true">Blog</span></a>' if posts else ''
        s = s[:s.index(a) + len(a)] + nav + s[s.index(b):]
    open(hp, 'w', encoding='utf-8').write(s)
    print(f'built {len(posts)} post(s){" (preview)" if PREVIEW else ""}')

if __name__ == '__main__':
    build()
