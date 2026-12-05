
def esc(v):
    return str(v if v is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&apos;')

def unesc(v):
    return str(v or '').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&apos;', "'").replace('&amp;', '&')

def xml_rows(txt):
    # Lit le XML d'un Data Store (Query) : <data><row><COLONNE>valeur</COLONNE>...</row></data>.
    txt = txt or ''
    rows = []
    pos = 0
    while True:
        a = txt.find('<row>', pos)
        if a < 0:
            break
        b = txt.find('</row>', a)
        if b < 0:
            break
        body = txt[a + 5:b]
        r = {}
        i = 0
        while True:
            s = body.find('<', i)
            if s < 0:
                break
            t = body.find('>', s)
            if t < 0:
                break
            tag = body[s + 1:t]
            name = tag.split(' ')[0].rstrip('/')
            if tag.endswith('/'):
                r[name] = ''
                i = t + 1
                continue
            close = body.find('</' + name + '>', t)
            if close < 0:
                break
            r[name] = unesc(body[t + 1:close])
            i = close + len(name) + 3
        rows.append(r)
        pos = b + 6
    return rows

def ligne(cols):
    cells = ''
    for k in cols:
        cells = cells + '<' + k + '>' + esc(cols[k]) + '</' + k + '>'
    return '<row>' + cells + '</row>'

def data_xml(rows):
    return '<data>' + ''.join(rows) + '</data>'

def stamp(txt):
    # AAAAMMJJHHMMSS extrait d'un horodatage ISO (ex. 2026-12-02T09:00:00.000Z).
    d = ''
    for c in (txt or ''):
        if c.isdigit():
            d = d + c
    return d[:14]

def step(input):
    return {'ok': '1', 'message': '', 'properties': dict(input.get('properties') or {}), 'content': input.get('content') or ''}

# VAULT DOC — étape « Lignes tâches » : construit une ligne doc_taches par approbateur
# (ORDRE 1..n ; la première tâche est A_TRAITER, les suivantes EN_ATTENTE).

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    wf_id = g('WF_ID') or g('W_WF_ID')
    doc_id = g('DOC_ID') or g('D_DOC_ID')
    initie_le = g('W_INITIE_LE', g('MAINTENANT'))
    rows = []
    i = 0
    for a in [x.strip() for x in g('APPROBATEURS').split(',') if x.strip()]:
        i = i + 1
        rows.append(ligne({
            'TACHE_ID': wf_id + '_T' + ('0' + str(i))[-2:],
            'WF_ID': wf_id,
            'DOC_ID': doc_id,
            'APPROBATEUR_ID': a,
            'ORDRE': str(i),
            'STATUT': 'A_TRAITER' if i == 1 else 'EN_ATTENTE',
            'DECISION': '',
            'COMMENTAIRE': '',
            'ASSIGNE_LE': initie_le,
            'TRAITE_LE': '',
        }))
    return {'ok': '1', 'message': '', 'properties': P, 'content': data_xml(rows)}
