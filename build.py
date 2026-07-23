#!/usr/bin/env python3
import re, os, json, markdown

# Build all .qmd summaries in this folder into HTML, plus an index.html linking them.
# Run from anywhere:  python3 build.py
FOLDER = os.path.dirname(os.path.abspath(__file__))

def parse_frontmatter(text):
    meta = {}
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n', text, re.S)
    body = text
    if m:
        fm = m.group(1)
        body = text[m.end():]
        for line in fm.splitlines():
            if ':' in line:
                k, v = line.split(':', 1)
                meta[k.strip()] = v.strip().strip('"')
    return meta, body

def render_math(body):
    # Convert $$...$$ display-math arrow flows into readable HTML (no external deps)
    def conv(m):
        s = m.group(1)
        s = re.sub(r'\\xrightarrow\[(.*?)\]\{(.*?)\}', r' →<sub>(\2; \1)</sub> ', s)
        s = re.sub(r'\\xrightarrow\{(.*?)\}', r' →<sub>(\1)</sub> ', s)
        s = s.replace(r'\rightarrow', '→')
        s = re.sub(r'\\textbf\{(.*?)\}', r'<strong>\1</strong>', s)
        s = re.sub(r'\\text\{(.*?)\}', r'\1', s)
        s = (s.replace(r'\alpha', 'α').replace(r'\beta', 'β').replace(r'\gamma', 'γ'))
        s = s.replace(r'\;', ' ').replace(r'\,', ' ').replace('\\', '')
        s = re.sub(r'\s+', ' ', s).strip()
        return f'<div class="flow">{s}</div>'
    return re.sub(r'\$\$(.*?)\$\$', conv, body, flags=re.S)

CSS = """
:root{--bg:#fff;--fg:#1a1a1a;--muted:#666;--accent:#7b2d8e;--line:#e5e5e5;--box:#f7f5f9;--code:#f0f0f2}
@media(prefers-color-scheme:dark){:root{--bg:#16161a;--fg:#e8e8ea;--muted:#a0a0a8;--accent:#c792ea;--line:#2c2c34;--box:#1e1e26;--code:#22222a}}
*{box-sizing:border-box}
body{max-width:820px;margin:0 auto;padding:2.5rem 1.5rem 5rem;background:var(--bg);color:var(--fg);
font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
h1{font-size:1.9rem;line-height:1.25;margin:0 0 .3rem;color:var(--accent)}
.subtitle{color:var(--muted);font-size:1.05rem;margin:0 0 .2rem}
.meta{color:var(--muted);font-size:.9rem;margin:0 0 2rem;border-bottom:1px solid var(--line);padding-bottom:1.2rem}
h2{font-size:1.3rem;margin:2.4rem 0 .8rem;padding-top:.3rem;border-top:1px solid var(--line);padding-top:1.4rem}
h2:first-of-type{border-top:none;padding-top:0}
a{color:var(--accent)}
strong{color:var(--fg)}
blockquote{margin:1rem 0;padding:.6rem 1.1rem;border-left:3px solid var(--accent);background:var(--box);
border-radius:0 6px 6px 0;color:var(--fg);font-style:italic}
code{background:var(--code);padding:.12em .4em;border-radius:4px;font-size:.9em}
table{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.93rem;display:block;overflow-x:auto}
th,td{border:1px solid var(--line);padding:.55rem .7rem;text-align:left;vertical-align:top}
th{background:var(--box)}
.flow{background:var(--box);border:1px solid var(--line);border-radius:8px;padding:1rem 1.2rem;margin:1.2rem 0;
font-size:1rem;line-height:2;text-align:center}
.flow sub{font-size:.72em;color:var(--muted);font-style:italic}
.back{display:inline-block;margin-bottom:1.5rem;font-size:.9rem;text-decoration:none}
"""

def build_page(qmd_path, out_path, back_href="summaries.html", back_label="&larr; All summaries"):
    text = open(qmd_path).read()
    meta, body = parse_frontmatter(text)
    body = render_math(body)
    html_body = markdown.markdown(body, extensions=['tables', 'fenced_code', 'sane_lists'])
    title = meta.get('title', os.path.basename(qmd_path))
    sub = meta.get('subtitle', '')
    author = meta.get('author', '')
    date = meta.get('date', '')
    back = f'<a class="back" href="{back_href}">{back_label}</a>' if back_href else ''
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}</style></head><body>
{back}
<h1>{title}</h1>
{f'<p class="subtitle">{sub}</p>' if sub else ''}
<p class="meta">{author}{' &middot; ' if author and date else ''}{date}</p>
{html_body}
</body></html>"""
    open(out_path, 'w').write(page)
    print("built", out_path)
    return title, sub, author

# ---------------------------------------------------------------------------
# Summaries are split into subject categories, each its own subfolder holding
# that paper's .qmd + .pdf + built .html. The category (chooser) pages, the
# portal, and the shared mechanisms/methods/proteins pages all live at the repo
# root. To add a category, drop a folder here and add an entry to CATEGORY_META.
# ---------------------------------------------------------------------------
CATEGORY_META = {
    "Tau":   dict(slug="tau",   icon="🧠",
                  blurb="Tau biology — MAPT, dynactin/p150, axonal & mitochondrial transport, and tauopathy signaling."),
    "Aging": dict(slug="aging", icon="⏳",
                  blurb="Aging & neurodegeneration — proNGF/p75NTR, basal forebrain loss, APP, and protein glycation."),
}

pages = []                                    # flat: every paper record, all categories
pages_by_cat = {c: [] for c in CATEGORY_META}
# Auto-discover every *_summary.qmd inside each category subfolder.
for cat, cm in CATEGORY_META.items():
    catdir = os.path.join(FOLDER, cat)
    if not os.path.isdir(catdir):
        continue
    for qmd in sorted(f for f in os.listdir(catdir) if f.endswith("_summary.qmd")):
        src = os.path.join(catdir, qmd)
        base = qmd.replace('.qmd', '.html')          # e.g. foo_summary.html
        out = os.path.join(catdir, base)
        title, sub, author = build_page(
            src, out,
            back_href=f"../summaries_{cm['slug']}.html",
            back_label=f"&larr; {cat} summaries")
        rec = dict(cat=cat, base=base, href=f"{cat}/{base}",
                   title=title, sub=sub, author=author)
        pages.append(rec)
        pages_by_cat[cat].append(rec)

# ---------------------------------------------------------------------------
# Concept-map layout. Nodes are keyed by output HTML filename; only nodes whose
# HTML was actually built are drawn. Papers with no node still appear as cards
# below (the fallback list), so nothing is ever lost.
# Canvas is 960 x 560 (SVG user units); it scales to fit the page.
# ---------------------------------------------------------------------------
GRAPH_NODES = {
    "p75NTR_RhoAROCK_Carlos_summary.html":   dict(x=150, y=110, title="p75NTR → RhoA/ROCK", tag="Liao 2024 · P301S"),
    "retrograde_axonal_hdac_summary.html":   dict(x=150, y=360, title="Retrograde p75ICD", tag="Pathak 2018"),
    "tau_dynactin_interaction_summary.html": dict(x=430, y=235, title="Tau ↔ dynactin p150", tag="Magnani 2007"),
    "kinesin_dynein_tau_summary.html":       dict(x=630, y=250, title="Kinesin/dynein & tau", tag="Beaudet 2024"),
    "truncated_tau_mitochondria_summary.html": dict(x=815, y=205, title="Truncated tau → TRAK2", tag="Quintanilla 2020"),
    "tau_mitochondria_review_summary.html":  dict(x=705, y=460, title="Tau & mitochondria", tag="review 2026"),
    "cap_dependent_translation_summary.html": dict(x=430, y=540, title="Cap-dependent translation", tag="Ho 2021 · rocaglates"),
    "atf2_neuron_apoptosis_summary.html":    dict(x=870, y=440, title="DLK/LZK → ATF2 → JUN", tag="Gómez-Deza 2026"),
    # Aging category
    "proNGF_APP_BFCN_summary.html":          dict(x=320, y=230, title="proNGF → APP (BFCN)", tag="Dasgupta 2024"),
    "glycation_summary.html":                dict(x=620, y=330, title="Glycation → AGEs", tag="Uceda 2024"),
}
# theme -> colour
THEMES = {"p75": "#e0679a", "p150": "#e08a3c", "transport": "#4f8fe0", "mito": "#8a6fd0", "rhoa": "#3fae7a", "aging": "#c98a2b", "apop": "#d0524a"}
GRAPH_EDGES = [
    ("p75NTR_RhoAROCK_Carlos_summary.html", "retrograde_axonal_hdac_summary.html", "p75NTR", "p75"),
    ("retrograde_axonal_hdac_summary.html", "tau_dynactin_interaction_summary.html", "dynactin-p150", "p150"),
    ("tau_dynactin_interaction_summary.html", "kinesin_dynein_tau_summary.html", "dynactin-p150", "p150"),
    ("kinesin_dynein_tau_summary.html", "truncated_tau_mitochondria_summary.html", "impairs transport", "transport"),
    ("truncated_tau_mitochondria_summary.html", "tau_mitochondria_review_summary.html", "mito transport", "mito"),
    ("kinesin_dynein_tau_summary.html", "tau_mitochondria_review_summary.html", "mito transport", "mito"),
    ("cap_dependent_translation_summary.html", "p75NTR_RhoAROCK_Carlos_summary.html", "RhoA", "rhoa"),
    ("kinesin_dynein_tau_summary.html", "atf2_neuron_apoptosis_summary.html", "microtubule stress", "apop"),
    ("tau_mitochondria_review_summary.html", "atf2_neuron_apoptosis_summary.html", "microtubule stress", "apop"),
    # Aging category
    ("proNGF_APP_BFCN_summary.html", "glycation_summary.html", "aging → neurodegeneration", "aging"),
]

def wrap(text, maxc=22):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= maxc:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines[:2]

def slug(fn):
    return "n_" + re.sub(r'\W+', '_', fn)

def build_svg(available, prefix=""):
    """Emit an empty SVG stage + a JSON blob; the force-directed engine (MAP_JS)
    reads the blob, builds nodes/edges, simulates, and handles drag/click/hover.
    `prefix` is prepended to each node's href (e.g. "Tau/") because the category
    page lives at the repo root while the summaries live in subfolders."""
    nodes = {k: v for k, v in GRAPH_NODES.items() if k in available}
    data = {
        "w": 960, "h": 600, "bw": 196, "bh": 52,
        "nodes": [
            {"key": fn, "href": prefix + fn, "tag": n["tag"], "lines": wrap(n["title"]),
             "x": n["x"], "y": n["y"]}
            for fn, n in nodes.items()
        ],
        "edges": [
            {"a": a, "b": b, "label": label, "color": THEMES[theme]}
            for a, b, label, theme in GRAPH_EDGES if a in nodes and b in nodes
        ],
    }
    legend = " &nbsp; ".join(
        f'<span class="lg"><i style="background:{THEMES[t]}"></i>{name}</span>'
        for t, name in [("p75", "p75NTR"),
                        ("p150", "dynactin-p150"), ("transport", "axonal transport"),
                        ("mito", "mitochondria"), ("rhoa", "RhoA"),
                        ("apop", "apoptosis"), ("aging", "aging")])
    return f"""<div class="mapwrap">
<svg id="cmap" viewBox="0 0 {data['w']} {data['h']}" role="img" aria-label="Concept map of paper connections"></svg></div>
<div class="legend">{legend}</div>
<script id="gdata" type="application/json">{json.dumps(data)}</script>"""

def card_html(href, title, sub, author):
    return (f'<a class="card" href="{href}">\n'
            f'<span class="card-title">{title}</span>\n'
            f'<span class="card-sub">{sub}</span>\n'
            f'<span class="card-author">{author}</span></a>\n')

MAP_CSS = """
.mapwrap{overflow:hidden;margin:1.5rem 0 .5rem;border:1px solid var(--line);border-radius:12px;background:var(--box);padding:.5rem;touch-action:none}
#cmap{display:block;width:100%;height:auto;font-family:inherit;user-select:none;-webkit-user-select:none}
.gnode rect{fill:var(--bg);stroke:var(--line);stroke-width:1.5;transition:stroke .15s,opacity .15s}
.gnode.hot rect{stroke:var(--accent);stroke-width:2.5}
.gnode .ntitle{fill:var(--fg);font-size:13px;font-weight:600;text-anchor:middle}
.gnode .ntag{fill:var(--muted);font-size:10.5px;text-anchor:middle}
.gnode{cursor:grab}
.gnode.grabbing{cursor:grabbing}
.gnode.dim{opacity:.22}
.gedge line{stroke-width:2.5;transition:stroke-width .15s,opacity .15s}
.gedge .elab{font-size:11px;text-anchor:middle;font-weight:600}
.gedge .elabbg{fill:var(--bg);opacity:.92}
.gedge.dim{opacity:.08}
.gedge.hot line{stroke-width:4}
.legend{display:flex;flex-wrap:wrap;gap:.3rem 1rem;font-size:.82rem;color:var(--muted);margin:0 0 1.5rem;padding:0 .3rem}
.legend .lg{display:inline-flex;align-items:center;gap:.35rem}
.legend i{width:14px;height:4px;border-radius:2px;display:inline-block}
.maphint{color:var(--muted);font-size:.85rem;margin:.2rem 0 0}
"""

MAP_JS = """
<script>
(function(){
 var SVGNS="http://www.w3.org/2000/svg";
 var data=JSON.parse(document.getElementById('gdata').textContent);
 var svg=document.getElementById('cmap');
 var W=data.w,H=data.h,BW=data.bw,BH=data.bh,CX=W/2,CY=H/2;
 var byKey={}; data.nodes.forEach(function(n){n.vx=0;n.vy=0;n.pinned=false;byKey[n.key]=n;});

 // ---- build DOM: edges first (behind), then nodes ----
 var edgeEls=data.edges.map(function(e){
   var g=document.createElementNS(SVGNS,'g'); g.setAttribute('class','gedge');
   var line=document.createElementNS(SVGNS,'line'); line.setAttribute('stroke',e.color);
   var bg=document.createElementNS(SVGNS,'rect'); bg.setAttribute('class','elabbg');
   bg.setAttribute('rx','6'); bg.setAttribute('height','20');
   var t=document.createElementNS(SVGNS,'text'); t.setAttribute('class','elab');
   t.setAttribute('fill',e.color); t.textContent=e.label;
   g.appendChild(line); g.appendChild(bg); g.appendChild(t);
   svg.appendChild(g);
   return {e:e,g:g,line:line,bg:bg,t:t,a:byKey[e.a],b:byKey[e.b]};
 });
 var nodeEls=data.nodes.map(function(n){
   var g=document.createElementNS(SVGNS,'g'); g.setAttribute('class','gnode'); g.dataset.key=n.key;
   var r=document.createElementNS(SVGNS,'rect'); r.setAttribute('width',BW); r.setAttribute('height',BH);
   r.setAttribute('rx','11'); r.setAttribute('x',-BW/2); r.setAttribute('y',-BH/2);
   var title=document.createElementNS(SVGNS,'text'); title.setAttribute('class','ntitle');
   var ty=-6-(n.lines.length-1)*8;
   n.lines.forEach(function(ln,i){var ts=document.createElementNS(SVGNS,'tspan');
     ts.setAttribute('x',0); ts.setAttribute('y',ty+i*16); ts.textContent=ln; title.appendChild(ts);});
   var tag=document.createElementNS(SVGNS,'text'); tag.setAttribute('class','ntag');
   tag.setAttribute('x',0); tag.setAttribute('y',18); tag.textContent=n.tag;
   g.appendChild(r); g.appendChild(title); g.appendChild(tag);
   svg.appendChild(g);
   return {n:n,g:g};
 });

 function render(){
   nodeEls.forEach(function(o){o.g.setAttribute('transform','translate('+o.n.x+','+o.n.y+')');});
   edgeEls.forEach(function(o){
     o.line.setAttribute('x1',o.a.x); o.line.setAttribute('y1',o.a.y);
     o.line.setAttribute('x2',o.b.x); o.line.setAttribute('y2',o.b.y);
     var mx=(o.a.x+o.b.x)/2,my=(o.a.y+o.b.y)/2, lw=o.e.label.length*6.2+12;
     o.bg.setAttribute('x',mx-lw/2); o.bg.setAttribute('y',my-10); o.bg.setAttribute('width',lw);
     o.t.setAttribute('x',mx); o.t.setAttribute('y',my+4);
   });
 }

 // ---- force simulation ----
 var REP=42000, SPRING=0.015, REST=210, GRAV=0.012, DAMP=0.9;
 function step(){
   var ns=data.nodes,i,j;
   for(i=0;i<ns.length;i++){
     var a=ns[i]; if(a.drag){continue;}
     var fx=(CX-a.x)*GRAV, fy=(CY-a.y)*GRAV;
     for(j=0;j<ns.length;j++){ if(i===j)continue; var b=ns[j];
       var dx=a.x-b.x, dy=a.y-b.y, d2=dx*dx+dy*dy+0.01, d=Math.sqrt(d2);
       var f=REP/d2; fx+=dx/d*f; fy+=dy/d*f; }
     a.fx=fx; a.fy=fy;
   }
   data.edges.forEach(function(e){ var a=byKey[e.a], b=byKey[e.b];
     var dx=b.x-a.x, dy=b.y-a.y, d=Math.sqrt(dx*dx+dy*dy)+0.01, f=(d-REST)*SPRING;
     var ux=dx/d*f, uy=dy/d*f;
     if(!a.drag){a.fx+=ux; a.fy+=uy;} if(!b.drag){b.fx-=ux; b.fy-=uy;} });
   for(i=0;i<ns.length;i++){ var n=ns[i]; if(n.drag||n.pinned)continue;
     n.vx=(n.vx+n.fx)*DAMP; n.vy=(n.vy+n.fy)*DAMP;
     n.vx=Math.max(-30,Math.min(30,n.vx)); n.vy=Math.max(-30,Math.min(30,n.vy));
     n.x+=n.vx; n.y+=n.vy;
     n.x=Math.max(BW/2,Math.min(W-BW/2,n.x)); n.y=Math.max(BH/2,Math.min(H-BH/2,n.y)); }
 }
 // Run the layout until it settles, then FREEZE. After that, nodes never move on
 // their own — only the one being dragged moves, and it stays where you drop it.
 var frames=0, running=true;
 function energy(){var k=0; data.nodes.forEach(function(n){k+=n.vx*n.vx+n.vy*n.vy;}); return k;}
 function loop(){ if(!running)return; step(); render();
   if(energy()<0.04 || ++frames>1500){ running=false; render(); }
   else requestAnimationFrame(loop); }
 requestAnimationFrame(loop);

 // ---- hover highlight ----
 function adj(key,k){return data.edges.some(function(e){
   return (e.a===key&&e.b===k)||(e.b===key&&e.a===k);});}
 function hl(key){
   nodeEls.forEach(function(o){var k=o.n.key,near=!key||k===key||adj(key,k);
     o.g.classList.toggle('dim',!!key&&!near); o.g.classList.toggle('hot',!!key&&k===key);});
   edgeEls.forEach(function(o){var on=!key||o.e.a===key||o.e.b===key;
     o.g.classList.toggle('dim',!!key&&!on); o.g.classList.toggle('hot',!!key&&on);});
 }

 // ---- drag + click-to-open ----
 function toSvg(evt){var ctm=svg.getScreenCTM(); var pt=svg.createSVGPoint();
   pt.x=evt.clientX; pt.y=evt.clientY; var p=pt.matrixTransform(ctm.inverse()); return p;}
 nodeEls.forEach(function(o){
   var g=o.g, n=o.n, downP=null, moved=false;
   g.addEventListener('mouseenter',function(){ if(!downP) hl(n.key); });
   g.addEventListener('mouseleave',function(){ if(!downP) hl(null); });
   g.addEventListener('pointerdown',function(evt){
     evt.preventDefault(); g.setPointerCapture(evt.pointerId);
     downP=toSvg(evt); moved=false; n.drag=true; n.vx=n.vy=0;
     g.classList.add('grabbing'); hl(n.key);
   });
   g.addEventListener('pointermove',function(evt){ if(!downP)return;
     var p=toSvg(evt); if(Math.abs(p.x-downP.x)+Math.abs(p.y-downP.y)>4) moved=true;
     n.x=Math.max(BW/2,Math.min(W-BW/2,p.x)); n.y=Math.max(BH/2,Math.min(H-BH/2,p.y)); render();
   });
   function up(evt){ if(!downP)return; g.classList.remove('grabbing'); n.drag=false;
     n.pinned=true; n.vx=n.vy=0;              // stays where dropped; never floats
     if(!moved){ window.location.href=n.href; }  // a click (no drag) opens the paper
     downP=null; hl(null);
   }
   g.addEventListener('pointerup',up);
   g.addEventListener('pointercancel',up);
 });
})();
</script>"""

# ---------------------------------------------------------------------------
# Shared shell + portal / list pages
# ---------------------------------------------------------------------------
SHARED_CSS = """
.card{display:block;text-decoration:none;color:var(--fg);border:1px solid var(--line);
border-radius:10px;padding:1.2rem 1.4rem;margin:1rem 0;background:var(--box);transition:border-color .15s}
.card:hover{border-color:var(--accent)}
.card-title{display:block;font-size:1.15rem;font-weight:600;color:var(--accent);margin-bottom:.25rem}
.card-sub{display:block;color:var(--fg);font-size:.95rem}
.card-author{display:block;color:var(--muted);font-size:.85rem;margin-top:.4rem}
.back{display:inline-block;margin-bottom:1.3rem;font-size:.9rem;text-decoration:none}
.portal{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:1.1rem;margin:1.8rem 0}
.pcard{display:flex;flex-direction:column;text-decoration:none;color:var(--fg);border:1px solid var(--line);
border-radius:14px;padding:1.5rem;background:var(--box);transition:border-color .15s,transform .1s}
.pcard:hover{border-color:var(--accent);transform:translateY(-2px)}
.pcard-ico{font-size:2rem;margin-bottom:.6rem;line-height:1}
.pcard-title{font-size:1.2rem;font-weight:700;color:var(--accent);margin-bottom:.15rem}
.pcard-count{font-size:.78rem;color:var(--muted);margin-bottom:.5rem}
.pcard-desc{font-size:.9rem;color:var(--muted);line-height:1.5}
.entry{border:1px solid var(--line);border-radius:10px;padding:1rem 1.2rem;margin:.8rem 0;background:var(--box)}
.entry-head{display:flex;align-items:baseline;gap:.6rem;flex-wrap:wrap;margin-bottom:.4rem}
.entry-name{font-size:1.1rem;font-weight:700;color:var(--accent)}
.entry-gene{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.85rem;color:var(--muted)}
.entry-tag{font-size:.7rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);
border:1px solid var(--line);border-radius:20px;padding:.12rem .55rem}
.entry-desc{font-size:.95rem;line-height:1.55;margin-bottom:.55rem}
.entry-study{font-size:.85rem;text-decoration:none;color:var(--accent);font-weight:600}
.entry-study:hover{text-decoration:underline}
"""

def shell(title, subtitle, body, extra_css="", extra_js="", back=None):
    backlink = f'<a class="back" href="{back[0]}">{back[1]}</a>' if back else ''
    subhtml = f'<p class="subtitle">{subtitle}</p>' if subtitle else ''
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}
{SHARED_CSS}
{extra_css}</style></head><body>
{backlink}
<h1>{title}</h1>
{subhtml}
<p class="meta">Rutgers &middot; PaperReviews</p>
{body}
{extra_js}
</body></html>"""

# ---- Paper Summaries: a category chooser + one page per category -----------
# Each category page carries its own concept map (drawn only when >= 2 of its
# papers have graph nodes) and the full card list for that category.
for cat, cm in CATEGORY_META.items():
    recs = pages_by_cat[cat]
    bases = {r["base"] for r in recs}
    mapped = [b for b in GRAPH_NODES if b in bases]     # preserve layout order
    show_map = len(mapped) >= 2
    body = ""
    if show_map:
        body += ('<h2>Concept map</h2>\n'
                 '<p class="maphint">Each box is a paper — <b>click</b> to open its summary, '
                 '<b>drag</b> to rearrange (nodes stay where you drop them). Hover to highlight '
                 'connections; edge labels name the shared theme.</p>\n'
                 + build_svg(set(mapped), prefix=f"{cat}/"))
    body += f"<h2>All {cat} summaries</h2>\n"
    for r in recs:
        body += card_html(r["href"], r["title"], r["sub"], r["author"])
    out = os.path.join(FOLDER, f"summaries_{cm['slug']}.html")
    open(out, 'w').write(
        shell(f"{cat} — Paper Summaries", cm["blurb"], body,
              extra_css=MAP_CSS if show_map else "",
              extra_js=MAP_JS if show_map else "",
              back=("summaries.html", "&larr; Choose category")))
    print("built", out)

# ---- The chooser itself (what "Paper Summaries" opens) ----
chooser_cards = ""
for cat, cm in CATEGORY_META.items():
    n = len(pages_by_cat[cat])
    chooser_cards += (
        f'<a class="pcard" href="summaries_{cm["slug"]}.html">'
        f'<span class="pcard-ico">{cm["icon"]}</span>'
        f'<span class="pcard-title">{cat}</span>'
        f'<span class="pcard-count">{n} paper{"" if n == 1 else "s"}</span>'
        f'<span class="pcard-desc">{cm["blurb"]}</span></a>')
open(os.path.join(FOLDER, "summaries.html"), 'w').write(
    shell("Paper Summaries", "Choose a subject area — Tau or Aging",
          '<div class="portal">' + chooser_cards + '</div>',
          back=("index.html", "&larr; Portal home")))
print("built", os.path.join(FOLDER, "summaries.html"))

# ---- Knowledge-base data (add entries here as you read) --------------------
# study reference = (href, label)
CAP = ("Tau/cap_dependent_translation_summary.html", "Ho 2021 · Cap-dependent translation")
PRONGF = ("Aging/proNGF_APP_BFCN_summary.html", "Dasgupta 2024 · proNGF/p75NTR retrograde BFCN degeneration")
TAUMITO = ("Tau/tau_mitochondria_review_summary.html", "Castillo-Casañas & Coria 2026 · Tau & mitochondria (review)")
ATF2 = ("Tau/atf2_neuron_apoptosis_summary.html", "Gómez-Deza 2026 · ATF2 drives neuron apoptosis")

MECHANISMS = [
    {"name": "Cap-dependent translation", "kind": "mechanism",
     "desc": "The canonical route for initiating translation of most eukaryotic mRNAs. The <b>eIF4F</b> complex — cap-binding <b>eIF4E</b>, scaffold <b>eIF4G</b>, and the DEAD-box helicase <b>eIF4A</b> — recognizes the 5′ m7G cap and unwinds 5′-UTR structure so the 43S pre-initiation complex can load and scan to the start codon. It is the process targeted by rocaglates / zotatifin (which clamp eIF4A onto mRNA). Ho et al. show that blocking it does not simply shut translation off but <b>remodels the translatome</b> — some proteins are upregulated — which drives GEF-H1/RhoA/JNK proapoptotic signaling.",
     "study": CAP},
]

METHODS = [
    {"name": "TMT-pSILAC", "kind": "proteomics",
     "desc": "Tandem Mass Tag – pulsed SILAC. A short <b>pulse of heavy (isotope-labeled) amino acids</b> is given so that only <b>newly synthesized</b> proteins incorporate the label; <b>TMT isobaric tags</b> then let many samples be quantified together by mass spectrometry. Readout = the <b>translatome</b> — which proteins are actively being made, and how their synthesis shifts under a drug, rather than steady-state abundance.",
     "study": CAP},
    {"name": "MATRIX", "kind": "proteomics",
     "desc": "Mass-spectrometry Analysis of active TRanslation factors using ribosome-density fractionation and Isotopic-labeling eXperiments. Cells are <b>fractionated by ribosome/polysome density</b> to isolate actively translating complexes, and <b>isotopic labeling + MS</b> quantify which translation factors are engaged there. Readout = the state of the <b>translation machinery</b> — which factors a drug inhibits vs. activates (rocaglates do both).",
     "study": CAP},
    {"name": "Blocking retrograde transport — ciliobrevin D", "kind": "perturbation · axonal transport",
     "desc": "<b>How retrograde transport was blocked.</b> Ciliobrevin D is a small-molecule inhibitor of <b>cytoplasmic dynein</b>, the minus-end (retrograde) microtubule motor. In compartmentalized <b>microfluidic cultures</b>, one fluid-isolated compartment (the <b>axons</b>, or separately the <b>somas</b>) was pretreated with <b>ciliobrevin D at 50 µM for 20 min</b> before proNGF was applied to the axon terminals; degeneration/death was read out 24 h later. Because dynein carries cargo back from the axon terminal to the cell body, ciliobrevin D <b>halts the retrograde delivery of the pro-degenerative signal</b>. Result: blocking dynein in <i>either</i> the axons or the somas rescued the neurons — proving retrograde (and subsequent anterograde) transport is <b>necessary</b> for proNGF-induced death, not merely correlated. Compartment-restricted application is what makes it a clean test of <b>local, axon-initiated</b> transport.",
     "study": PRONGF},
    {"name": "Blocking local protein synthesis — cycloheximide", "kind": "perturbation · translation",
     "desc": "<b>How protein synthesis was blocked.</b> Cycloheximide inhibits translation <b>elongation on the 80S ribosome</b>, shutting off new protein synthesis. To block it <b>only in the axons</b>, the axon compartment of microfluidic cultures was pretreated with <b>cycloheximide (1 µg/ml, 20 min)</b> before axonal proNGF; the fluidic isolation keeps the drug off the somata, so any rescue is attributable to <b>local axonal translation</b>. Local cycloheximide protected BFCNs from both cell death and axon fragmentation. <b>Delayed</b> addition (0.5, 1, 2 h after proNGF) mapped the requirement to a <b>1–2 h window</b> — protection was lost once the drug was added after 2 h. Nascent synthesis itself was <i>visualized</i> by low-dose <b>puromycin</b> incorporation into elongating chains (SUnSET-style) and <i>captured for mass spec</i> with <b>O-propargyl-puromycin (OPP, 10 µM)</b> via click chemistry, confirming proNGF induces new axonal translation (chiefly APP).",
     "study": PRONGF},
    {"name": "Genome-wide CRISPRi knockdown screen", "kind": "functional genomics · loss-of-function screen",
     "desc": "<b>The workhorse of the paper — an unbiased whole-genome survival screen to find genes <i>required</i> for neurons to die.</b> Uses <b>CRISPR <i>interference</i> (CRISPRi)</b>: a catalytically dead Cas9 fused to a repressor (<b>Zim3-dCas9</b>) is guided to a gene's promoter to <b>silence transcription</b> rather than cut DNA — a titratable, reversible knockdown well-suited to essential genes in post-mitotic neurons. <b>Workflow:</b> (1) i3iPSCs stably expressing Zim3-dCas9 are transduced with a <b>pooled genome-wide dual-guide-RNA library</b> plus <b>2,500 non-targeting controls</b>, at low MOI so each cell carries one gRNA; (2) cells are selected and differentiated into <b>cortical i3Neurons (10 days)</b>; (3) neurons are challenged with <b>10 nM vincristine (48 h)</b> or DMSO; (4) <b>next-generation sequencing</b> counts gRNAs in surviving vs. control neurons — guides <b>enriched</b> in survivors mark genes whose knockdown is <b>protective</b> (i.e. required for death). <b>Analysis:</b> robust-rank-aggregation / MAGeCK-style scoring, <b>FDR ≤ 0.05</b>; the screen was run <b>twice</b> with different collection methods (209 and 119 hits) and the <b>46-gene intersection</b> taken as high-confidence. Hits were assembled into a <b>STRING-DB protein–protein interaction network</b> and <b>Gene Ontology</b>-analyzed, surfacing <b>DLK (MAP3K12), JUN, and ATF2</b> as a pro-death module. The screen is <i>positive-selection</i> (survivors are sequenced), which is what lets it read out death-<i>required</i> genes.",
     "study": ATF2},
    {"name": "i3Neuron differentiation (iPSC-derived human neurons)", "kind": "cell model",
     "desc": "The human cellular substrate for the screen and mechanistic work. <b>i3</b> ('integrated, inducible, isogenic') iPSCs carry a <b>doxycycline-inducible NGN2</b> cassette that rapidly and synchronously converts them into defined neuronal types — here both <b>cortical (excitatory)</b> and <b>sensory i3Neurons</b> — giving large, genetically uniform human-neuron populations suitable for pooled genetic screens and drug treatment.",
     "study": ATF2},
    {"name": "Isogenic CRISPR knockout neurons (DLK / LZK / double-KO)", "kind": "genetics · validation",
     "desc": "To validate screen hits, <b>isogenic knockout i3Neuron lines</b> were engineered — <b>DLK KO, LZK KO,</b> and <b>DLK/LZK double-KO</b> — in both cortical and sensory neurons. Comparing vincristine-induced death and transcriptional responses across these lines shows DLK and LZK act <b>cooperatively</b> (only the double-KO fully blocks the JUN transcriptional response), separating their redundant contributions.",
     "study": ATF2},
    {"name": "Bulk RNA-seq transcriptional profiling", "kind": "transcriptomics",
     "desc": "Genome-wide RNA sequencing of WT vs. DLK/LZK-KO neurons after vincristine mapped the <b>injury transcriptional response</b> and pinned the regulated node: <b>JUN transcription rises</b> in WT/single-KO but not DLK/LZK double-KO, whereas <b>ATF2 mRNA stays constant</b> — evidence that ATF2 is regulated by <b>phosphorylation/activity, not abundance</b>, and acts upstream to drive JUN expression.",
     "study": ATF2},
    {"name": "ChIP-seq (transcription-factor DNA binding)", "kind": "genomics · protein–DNA",
     "desc": "Chromatin immunoprecipitation sequencing tested whether <b>c-Jun phosphorylation changes its DNA binding</b>. FLAG-tagged <b>WT c-Jun</b> vs. a phospho-dead <b>c-Jun AA</b> mutant were expressed in JUN-knockdown neurons; ChIP-seq showed <b>no significant difference</b> in genome-wide binding between them — supporting the surprising conclusion that JUN <i>phosphorylation</i> is dispensable and the pathway acts through JUN <i>transcription</i> (via ATF2) instead.",
     "study": ATF2},
    {"name": "In vivo neuronal injury models — mTBI & optic nerve crush", "kind": "in vivo · mouse",
     "desc": "Two independent injury paradigms confirmed the pathway in living mice: <b>mild traumatic brain injury (mTBI)</b> and <b>optic nerve crush (ONC)</b>. Using a <b>layer-V-specific Rbp4-Cre::DLK<sup>fl/fl</sup>::Sun1-sfGFP</b> system (Cre-dependent nuclear GFP reporter to identify DLK-deleted neurons), the authors showed injury raises <b>nuclear phospho-ATF2</b> in a <b>DLK-dependent</b> manner — the rise is abolished in DLK conditional-KO neurons.",
     "study": ATF2},
    {"name": "Pathway & transcription inhibitors (tool compounds)", "kind": "perturbation · pharmacology",
     "desc": "A panel of small molecules dissected the cascade: <b>vincristine</b> (microtubule destabilizer, the death stimulus); the <b>DLK/LZK inhibitor GNE-3511 (DLKi)</b> and a <b>JNK inhibitor (JNKi)</b> to block the kinase relay; and two <b>transcription inhibitors — actinomycin D (ActD)</b> and the <b>CDK7 inhibitor THZ1 (CDK7i)</b> — to test whether death requires new transcription. Blocking the kinases or transcription both suppressed the p-c-Jun rise and rescued viability, placing the commitment step at a <b>transcriptional</b> level downstream of DLK/LZK-JNK.",
     "study": ATF2},
]

ENTITIES = [
    {"name": "eIF4A", "gene": "EIF4A1", "kind": "Protein · RNA helicase",
     "desc": "DEAD-box helicase of the eIF4F cap-binding complex; unwinds 5′-UTR structure during initiation. The <b>nominal target</b> of rocaglates / zotatifin. Key twist from Ho et al.: eIF4A silencing does <b>not</b> reproduce rocaglate cytotoxicity.",
     "study": CAP},
    {"name": "eEF1ε1", "gene": "EEF1E1 (AIMP3/p18)", "kind": "Protein · tRNA-synthetase complex",
     "desc": "Auxiliary component of the multi-aminoacyl-tRNA-synthetase complex; here found to be <b>required</b> for rocaglate-induced proapoptotic GEF-H1/RhoA/JNK signaling.",
     "study": CAP},
    {"name": "GEF-H1", "gene": "ARHGEF2", "kind": "Protein · Rho-GEF",
     "desc": "Microtubule-regulated guanine-nucleotide exchange factor that <b>activates RhoA</b>; the trigger of the anti-survival response induced by rocaglates.",
     "study": CAP},
    {"name": "RhoA", "gene": "RHOA", "kind": "Protein · small GTPase",
     "desc": "Small GTPase activated downstream of GEF-H1; relays the proapoptotic signal onward to JNK.",
     "study": CAP},
    {"name": "JNK", "gene": "MAPK8 / MAPK9", "kind": "Protein · kinase",
     "desc": "c-Jun N-terminal kinase; the terminal <b>proapoptotic effector</b> of the GEF-H1 → RhoA → JNK axis.",
     "study": CAP},
    {"name": "Tau", "gene": "MAPT", "kind": "Protein · microtubule-associated / scaffold",
     "desc": "The microtubule-associated protein at the center of this review. Six CNS isoforms arise by alternative splicing (0/1/2N N-terminal inserts; <b>3R vs 4R</b> microtubule-binding repeats) — 4R stabilizes microtubules more strongly, 3R oligomerizes more readily. Its <b>intrinsically disordered</b>, heavily phosphorylated/acetylated/truncated structure lets it act far beyond microtubule stabilization: it is increasingly viewed as a <b>scaffold protein</b> that nucleates multi-protein complexes and is found at the <b>outer mitochondrial membrane, intermembrane space, and matrix</b>. Through partners spanning membrane channels, fission–fusion GTPases, and kinases, tau disrupts <b>ETC/ATP output, mitochondrial transport and distribution, fission–fusion, mitophagy, and Ca²⁺/ROS balance</b> — positioning mitochondrial dysfunction as a core, tau-driven arm of tauopathy.",
     "study": TAUMITO},
    {"name": "Fyn", "gene": "FYN", "kind": "Protein · Src-family tyrosine kinase",
     "desc": "A membrane-associated <b>Src-family tyrosine kinase</b> and one of tau's best-characterized binding partners (via tau's proline-rich domain to Fyn's SH3 domain). Fyn helps target tau to postsynaptic and membrane compartments and links it to <b>NMDA-receptor signaling and excitotoxicity</b>. Its interaction with tau exemplifies tau's role as a <b>signaling scaffold</b> rather than a purely structural protein, and it phosphorylates tau on Tyr18.",
     "study": TAUMITO},
    {"name": "ApoE3", "gene": "APOE (ε3)", "kind": "Protein · lipid-transport apolipoprotein",
     "desc": "The common <b>apolipoprotein E</b> isoform (contrasted with the AD risk allele ApoE4), the principal lipid/cholesterol carrier in the brain. ApoE genotype modulates <b>tau pathology and neurodegeneration</b>, and ApoE is reported among tau's interaction partners — connecting tau's interactome to <b>lipid metabolism and AD genetic risk</b>.",
     "study": TAUMITO},
    {"name": "VDAC1", "gene": "VDAC1", "kind": "Protein · outer-membrane channel",
     "desc": "<b>Voltage-dependent anion channel 1</b>, the most abundant protein of the <b>outer mitochondrial membrane</b> and the main conduit for metabolites (ATP/ADP, NADH) and ions between mitochondria and cytosol. Tau binds VDAC1 and can <b>block the channel</b>, impairing metabolite exchange and contributing to bioenergetic failure; VDAC1 also participates in mitochondrial permeability-transition and apoptosis.",
     "study": TAUMITO},
    {"name": "Drp1", "gene": "DNM1L", "kind": "Protein · fission GTPase",
     "desc": "<b>Dynamin-related protein 1</b>, the cytosolic GTPase that is recruited to mitochondria to drive <b>fission (division)</b>. Aberrant tau–Drp1 interaction promotes <b>excessive fragmentation</b> of the mitochondrial network, a hallmark of the fission–fusion imbalance seen in tauopathy and AD.",
     "study": TAUMITO},
    {"name": "Opa1", "gene": "OPA1", "kind": "Protein · fusion / cristae GTPase",
     "desc": "<b>Optic atrophy 1</b>, an inner-membrane dynamin-family GTPase that mediates <b>inner-membrane fusion</b> and maintains <b>cristae architecture</b> (and thus respiratory-chain organization). It counterbalances Drp1; disruption of the tau–Opa1 relationship shifts the network toward fragmentation and <b>compromised cristae and bioenergetics</b>.",
     "study": TAUMITO},
    {"name": "Tomm40", "gene": "TOMM40", "kind": "Protein · import translocase pore",
     "desc": "<b>Translocase of the outer membrane 40</b>, the central β-barrel channel of the <b>TOM complex</b> through which nuclear-encoded mitochondrial proteins are imported. It sits in a strong linkage-disequilibrium block with <i>APOE</i> and is an AD-associated locus; tau interaction/interference at the import pore can impair <b>mitochondrial protein import and biogenesis</b>.",
     "study": TAUMITO},
    {"name": "PLCγ", "gene": "PLCG1", "kind": "Protein · phospholipase / signaling enzyme",
     "desc": "<b>Phospholipase C-gamma</b>, which hydrolyzes PIP₂ to the second messengers <b>IP₃ and DAG</b>, driving intracellular <b>Ca²⁺ release and PKC signaling</b>. Tau can bind and modulate PLCγ, tying tau's interactome to <b>calcium and lipid second-messenger pathways</b> — consistent with its dysregulation of mitochondrial Ca²⁺ handling.",
     "study": TAUMITO},
    {"name": "ATF2", "gene": "ATF2", "kind": "TF · bZIP (AP-1 family)",
     "desc": "<b>Activating transcription factor 2</b>, a basic-leucine-zipper (bZIP) transcription factor of the AP-1 family and the <b>central discovery of this paper</b>. Previously understudied in neuronal death, ATF2 is the <b>rate-limiting transcriptional switch</b> in the DLK/LZK cascade: <b>phosphorylation of ATF2 by MAP3 kinases</b> (not a change in its mRNA level) activates it to <b>drive transcription of <i>JUN</i></b> and other TFs, committing the neuron to apoptosis. Blocking ATF2 or its phosphorylation prevents neuron death in vitro and in vivo, making it a proposed pan-neurodegeneration therapeutic target.",
     "study": ATF2},
    {"name": "c-Jun / JUN", "gene": "JUN", "kind": "TF · bZIP (AP-1 family)",
     "desc": "<b>The AP-1 transcription factor c-Jun</b>, a classic effector of the DLK–JNK stress-response pathway. Here it sits <b>downstream of phospho-ATF2</b>, which <b>up-regulates <i>JUN</i> transcription</b> to execute the apoptotic program. Surprisingly, <b>c-Jun phosphorylation is dispensable</b> — a phospho-dead c-Jun (Jun AA) binds DNA like WT by ChIP-seq — so the pathway controls c-Jun mainly through its <b>abundance/transcription</b> rather than its phosphorylation.",
     "study": ATF2},
    {"name": "DLK", "gene": "MAP3K12", "kind": "Protein · MAP3 kinase",
     "desc": "<b>Dual leucine zipper kinase</b>, a neuronally enriched <b>mitogen-activated protein triple kinase (MAP3K)</b> and master regulator of axon degeneration and neuron death. Activated by <b>cytoskeletal/microtubule stress</b>, it initiates the pro-death relay <b>DLK → JNK → p-ATF2 → JUN</b>. DLK inhibitors have been pursued clinically but a trial was halted for safety — a key motivation for targeting the <b>downstream ATF2 node</b> instead.",
     "study": ATF2},
    {"name": "LZK", "gene": "MAP3K13", "kind": "Protein · MAP3 kinase",
     "desc": "<b>Leucine zipper kinase</b>, a close homolog of DLK sharing its catalytic and leucine-zipper domains but far less studied. It acts <b>cooperatively/redundantly with DLK</b> — only <b>DLK/LZK double-knockout</b> neurons fully lose the vincristine-induced JUN transcriptional response and death, showing both kinases feed the same ATF2-driven apoptotic switch.",
     "study": ATF2},
    {"name": "CDK7", "gene": "CDK7", "kind": "Protein · transcriptional kinase",
     "desc": "<b>Cyclin-dependent kinase 7</b>, part of the general transcription factor TFIIH that phosphorylates the RNA Pol II C-terminal domain to license transcription. It appears here as a <b>mechanistic tool</b>: the CDK7 inhibitor <b>THZ1 (CDK7i)</b>, like actinomycin D, blocks new transcription and rescues neurons from vincristine — evidence that the death step requires a <b>transcriptional</b> response downstream of DLK/LZK-JNK.",
     "study": ATF2},
]

def render_entries(items, gene=False):
    out = ""
    for it in items:
        tag = f'<span class="entry-tag">{it["kind"]}</span>' if it.get("kind") else ''
        gtxt = f' <span class="entry-gene">{it["gene"]}</span>' if gene and it.get("gene") else ''
        s = it["study"]
        out += f"""<div class="entry">
<div class="entry-head"><span class="entry-name">{it['name']}</span>{gtxt}{tag}</div>
<div class="entry-desc">{it['desc']}</div>
<a class="entry-study" href="{s[0]}">Source: {s[1]} &rarr;</a></div>\n"""
    return out

open(os.path.join(FOLDER, "mechanisms.html"), 'w').write(
    shell("Important Mechanisms", "Key mechanisms to remember — each linked to its source study",
          render_entries(MECHANISMS), back=("index.html", "&larr; Portal home")))
print("built", os.path.join(FOLDER, "mechanisms.html"))

open(os.path.join(FOLDER, "methods.html"), 'w').write(
    shell("Methods", "Experimental & analytical methods — explained and linked to studies",
          render_entries(METHODS), back=("index.html", "&larr; Portal home")))
print("built", os.path.join(FOLDER, "methods.html"))

open(os.path.join(FOLDER, "proteins.html"), 'w').write(
    shell("Genes, Proteins &amp; TFs", "Genes, proteins and transcription factors worth remembering",
          render_entries(ENTITIES, gene=True), back=("index.html", "&larr; Portal home")))
print("built", os.path.join(FOLDER, "proteins.html"))

# ---- Portal landing page ----
PORTAL = [
    ("summaries.html",  "📄", "Paper Summaries",
     " · ".join(f"{c} {len(pages_by_cat[c])}" for c in CATEGORY_META),
     "Choose a subject area (Tau or Aging), then browse per-paper summaries and an interactive concept map."),
    ("mechanisms.html", "⚙️", "Important Mechanisms",   f"{len(MECHANISMS)} entr" + ("y" if len(MECHANISMS)==1 else "ies"),
     "Key biological mechanisms to remember, each linked to its source study."),
    ("methods.html",    "🔬", "Methods",                f"{len(METHODS)} entr" + ("y" if len(METHODS)==1 else "ies"),
     "Experimental and analytical methods explained, linked to the studies that use them."),
    ("proteins.html",   "🧬", "Genes, Proteins &amp; TFs", f"{len(ENTITIES)} entr" + ("y" if len(ENTITIES)==1 else "ies"),
     "Genes, proteins and transcription factors worth remembering, with role and source."),
]
portal_body = '<div class="portal">' + "".join(
    f'<a class="pcard" href="{h}"><span class="pcard-ico">{ico}</span>'
    f'<span class="pcard-title">{t}</span><span class="pcard-count">{cnt}</span>'
    f'<span class="pcard-desc">{d}</span></a>' for h, ico, t, cnt, d in PORTAL) + '</div>'
open(os.path.join(FOLDER, "index.html"), 'w').write(
    shell("PaperReviews Portal", "tau · p75NTR · axonal transport — a working knowledge base",
          portal_body))
print("built", os.path.join(FOLDER, "index.html"))

# ---------------------------------------------------------------------------
# The whole folder is one git repo pushed to GitHub Pages (serves index.html
# from root). Ensure a .gitignore so the copyrighted article PDFs are NEVER
# committed, and a .nojekyll so Pages serves files as-is.
# ---------------------------------------------------------------------------
GITIGNORE = """# Copyrighted article PDFs — these are not ours; never publish them
*.pdf

# Figures extracted from papers — copyrighted; keep out of the public repo
Figures/

# Local-only PDF cross-reference (names the private PDFs) — never publish
pdf_index.py
pdf_index.html

# Python / scratch
__pycache__/
*.pyc
"""
gi = os.path.join(FOLDER, ".gitignore")
if not os.path.exists(gi) or open(gi).read() != GITIGNORE:
    open(gi, 'w').write(GITIGNORE)
open(os.path.join(FOLDER, ".nojekyll"), 'w').write("")
print("ensured .gitignore + .nojekyll")
