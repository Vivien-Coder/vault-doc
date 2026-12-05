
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

# VAULT DOC — étape « Ligne tâche suivante » : active la tâche suivante (A_TRAITER)
# quand la décision est APPROUVE et qu'il reste des approbateurs. Sinon, réécrit la tâche
# courante à l'identique (écriture neutre, pour garder un chemin unique dans le flux).

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    if g('NEXT_TACHE_ID') != g('TACHE_ID'):
        row = {
            'TACHE_ID': g('NEXT_TACHE_ID'),
            'WF_ID': g('W_WF_ID') or g('WF_ID'),
            'DOC_ID': g('DOC_ID') or g('D_DOC_ID'),
            'APPROBATEUR_ID': g('NEXT_APPROBATEUR_ID'),
            'ORDRE': g('NEXT_ORDRE'),
            'STATUT': g('NEXT_STATUT'),
            'DECISION': '',
            'COMMENTAIRE': '',
            'ASSIGNE_LE': g('W_INITIE_LE'),
            'TRAITE_LE': '',
        }
    else:
        row = {
            'TACHE_ID': g('T_TACHE_ID'),
            'WF_ID': g('T_WF_ID'),
            'DOC_ID': g('T_DOC_ID'),
            'APPROBATEUR_ID': g('T_APPROBATEUR_ID'),
            'ORDRE': g('T_ORDRE'),
            'STATUT': g('T_STATUT'),
            'DECISION': g('T_DECISION'),
            'COMMENTAIRE': g('T_COMMENTAIRE'),
            'ASSIGNE_LE': g('T_ASSIGNE_LE'),
            'TRAITE_LE': g('T_TRAITE_LE'),
        }
    return {'ok': '1', 'message': '', 'properties': P, 'content': data_xml([ligne(row)])}
