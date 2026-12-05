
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

# VAULT DOC — étape « Ligne workflow » : construit la ligne XML de doc_workflows.
# Valeurs issues des propriétés W_* (mises à jour par l'étape de contrôle).

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    row = {
        'WF_ID': g('WF_ID') or g('W_WF_ID'),
        'DOC_ID': g('DOC_ID') or g('W_DOC_ID'),
        'TYPE_WF': g('W_TYPE_WF'),
        'STATUT': g('W_STATUT'),
        'NB_TACHES': g('W_NB_TACHES'),
        'APPROBATEURS': g('W_APPROBATEURS'),
        'INITIE_PAR': g('W_INITIE_PAR'),
        'INITIE_LE': g('W_INITIE_LE'),
        'CLOTURE_LE': g('W_CLOTURE_LE'),
        'COMMENTAIRE': g('W_COMMENTAIRE'),
    }
    return {'ok': '1', 'message': '', 'properties': P, 'content': data_xml([ligne(row)])}
