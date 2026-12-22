"""Convert the book .docx into book.json for the reading site."""
import re, sys, json, zipfile, html, datetime
src = sys.argv[1]; out = sys.argv[2]
z = zipfile.ZipFile(src)
D = z.read('word/document.xml').decode('utf8')
F = z.read('word/footnotes.xml').decode('utf8')
N = z.read('word/numbering.xml').decode('utf8')

def sty(p):
    m = re.search(r'<w:pStyle w:val="([^"]*)"', p)
    v = m.group(1) if m else '-'
    return {'BookTitle': 'MHDBook', 'ParshaTitle': 'MHDParsha', 'CommentarySeparator': 'MHDSeparator',
            'TOC1': 'MHDTOC1', 'TOC2': 'MHDTOC2'}.get(v, v)
def plain(p): return ''.join(a or '-' for a in re.findall(r'<w:t[^>]*>([^<]*)</w:t>|<w:noBreakHyphen/>', p))

# footnote bodies
FN = {}
for fid, body in re.findall(r'<w:footnote [^>]*w:id="(-?\d+)"[^>]*>(.*?)</w:footnote>', F, flags=re.S):
    if int(fid) < 1: continue
    FN[fid] = body

TOK = re.compile(r'<w:t(?: [^>]*)?>([^<]*)</w:t>|<w:tab/>|<w:br/>|<w:noBreakHyphen/>|<w:footnoteReference [^>]*?w:id="(\d+)"[^>]*/>')
def is_bold(rpr):
    for tag in ('b', 'bCs'):
        m = re.search(r'<w:%s(?: w:val="([^"]*)")?/>' % tag, rpr)
        if m and (m.group(1) in (None, '1', 'true', 'on')): return True
    return False

def runs_html(p, notes=None):
    """paragraph xml -> html string; footnote refs become markers"""
    segs = []  # (kind, value, bold)
    for r in re.findall(r'<w:r(?: [^>]*)?>.*?</w:r>', p, flags=re.S):
        if '<w:footnoteRef/>' in r: continue
        m = re.search(r'<w:rPr>(.*?)</w:rPr>', r, flags=re.S); rpr = m.group(1) if m else ''
        b = is_bold(rpr)
        for t in TOK.finditer(r):
            s = t.group(0)
            if t.group(2):
                if notes is not None:
                    notes.append(t.group(2)); segs.append(('fn', len(notes), False))
            elif s == '<w:tab/>': segs.append(('t', ' ', b))
            elif s == '<w:br/>': segs.append(('br', '', False))
            elif s == '<w:noBreakHyphen/>': segs.append(('t', '-', b))
            else: segs.append(('t', html.unescape(t.group(1)), b))
    outp = []; cur_b = False
    for kind, v, b in segs:
        if kind == 't':
            if b and not v.strip() and not cur_b: outp.append(html.escape(v)); continue
            if b != cur_b and v.strip():
                outp.append('<b>' if b else '</b>'); cur_b = b
            outp.append(html.escape(v, quote=False))
        else:
            if cur_b: outp.append('</b>'); cur_b = False
            outp.append('<br>' if kind == 'br' else '\u0001%d\u0001' % v)
    if cur_b: outp.append('</b>')
    s = ''.join(outp).strip()
    s = re.sub(r'</b>(\s*)<b>', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s)

def fn_html(fid):
    body = FN.get(fid, '')
    parts = [runs_html(p) for p in re.findall(r'<w:p[ >].*?</w:p>', body, flags=re.S)]
    return '<br>'.join(x for x in parts if x)

# list numbering
NUMFMT = {}
for nid, aid in re.findall(r'<w:num w:numId="(\d+)"[^>]*>\s*<w:abstractNumId w:val="(\d+)"/>', N):
    m = re.search(r'<w:abstractNum [^>]*w:abstractNumId="%s".*?<w:lvl w:ilvl="0"[^>]*>(.*?)</w:lvl>' % aid, N, flags=re.S)
    fmt = re.search(r'<w:numFmt w:val="([^"]*)"', m.group(1)).group(1) if m else 'decimal'
    NUMFMT[nid] = fmt
HEB = [(400,'ת'),(300,'ש'),(200,'ר'),(100,'ק'),(90,'צ'),(80,'פ'),(70,'ע'),(60,'ס'),(50,'נ'),(40,'מ'),(30,'ל'),(20,'כ'),(10,'י'),(9,'ט'),(8,'ח'),(7,'ז'),(6,'ו'),(5,'ה'),(4,'ד'),(3,'ג'),(2,'ב'),(1,'א')]
def heb(n):
    s = ''
    for v, ch in HEB:
        while n >= v: s += ch; n -= v
    return s.replace('יה', 'טו').replace('יו', 'טז')
counters = {}
def list_label(p):
    m = re.search(r'<w:numId w:val="(\d+)"/>', p)
    if not m or m.group(1) == '0': return None
    nid = m.group(1); counters[nid] = counters.get(nid, 0) + 1; n = counters[nid]
    f = NUMFMT.get(nid, 'decimal')
    if f == 'bullet': return '•'
    if f.startswith('hebrew'): return heb(n) + '.'
    return '%d.' % n

body = D[D.index('<w:body>'):]
paras = re.findall(r'<w:p[ >].*?</w:p>', body, flags=re.S)
idx_ded = next(i for i, p in enumerate(paras) if plain(p).strip().startswith('לעילוי נשמת'))
idx_toc = next(i for i, p in enumerate(paras) if sty(p) == '2' and plain(p).strip() == 'תוכן העניינים')
idx_body = next(i for i, p in enumerate(paras) if sty(p) == 'MHDBook')

def simple_blocks(rng, notes):
    out = []
    for p in rng:
        s = sty(p)
        if s == 'MHDSeparator' or s.startswith('MHDTOC'): continue
        h = runs_html(p, notes)
        if not h: continue
        if s == '4': out.append({'k': 'h', 'h': h}); continue
        jc = re.search(r'<w:jc w:val="(center|both|left|right|start|end)"/>', p)
        k = 'c' if jc and jc.group(1) == 'center' else ('e' if jc and jc.group(1) in ('left', 'end') else 'p')
        out.append({'k': k, 'h': h})
    return out

front_lines = [plain(p).strip() for p in paras[:idx_ded] if plain(p).strip() and sty(p) != 'MHDSeparator']
# front matter after the title page: dedication, then any number of titled sections (style heading 2),
# skipping the table of contents wherever it sits
chunks = [['', []]]
for p in paras[idx_ded:idx_body]:
    if sty(p) == '2':
        chunks.append([plain(p).strip(), []]); continue
    chunks[-1][1].append(p)
ded_notes = []; ded = simple_blocks(chunks[0][1], ded_notes)
intros = []
for title, ps_ in chunks[1:]:
    if title == 'תוכן העניינים': continue
    n = []; bl = simple_blocks(ps_, n)
    intros.append({'title': title, 'blocks': bl, 'notes': n})

books = []; book = parsha = sec = None
for p in paras[idx_body:]:
    s = sty(p); t = plain(p).strip()
    if s == 'MHDBook':
        book = {'name': t, 'parshiot': []}; books.append(book); counters.clear(); continue
    if s == 'MHDParsha':
        parsha = {'name': t, 'sections': [], 'notes': []}; book['parshiot'].append(parsha); sec = None; continue
    if parsha is None or s == 'MHDSeparator': continue
    if s == '3':
        sec = {'by': t, 'blocks': []}; parsha['sections'].append(sec); continue
    h = runs_html(p, parsha['notes'])
    if not h: continue
    if sec is None:
        sec = {'by': '', 'blocks': []}; parsha['sections'].append(sec)
    if s == '4': sec['blocks'].append({'k': 'h', 'h': h}); continue
    lab = list_label(p) if '<w:numPr>' in p else None
    if lab: sec['blocks'].append({'k': 'li', 'l': lab, 'h': h})
    else: sec['blocks'].append({'k': 'p', 'h': h})

def resolve(notes): return [fn_html(fid) for fid in notes]
for b in books:
    for pa in b['parshiot']:
        pa['notes'] = resolve(pa['notes'])
data = {
    'title': front_lines[0], 'front': front_lines[1:],
    'dedication': ded, 'dedicationNotes': resolve(ded_notes),
    'intros': [{'title': x['title'], 'blocks': x['blocks'], 'notes': resolve(x['notes'])} for x in intros],
    'books': books,
    'updated': datetime.date.today().isoformat(),
}
json.dump(data, open(out, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
np = sum(len(b['parshiot']) for b in books); ns = sum(len(pa['sections']) for b in books for pa in b['parshiot'])
nn = sum(len(pa['notes']) for b in books for pa in b['parshiot'])
print(f'books {len(books)}, parshiot {np}, sections {ns}, notes {nn}, intros {[(x['title'], len(x['blocks'])) for x in intros]}, dedication blocks {len(ded)}')
