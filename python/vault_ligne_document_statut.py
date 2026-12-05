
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

# VAULT DOC — étape « Ligne document statut » : met à jour le statut du document
# (EN_VALIDATION au démarrage d'un circuit, APPROUVE / REFUSE à la décision, BROUILLON à l'annulation).

def step(input):
    P = dict(input.get('properties') or {})
    cols = ['DOC_ID', 'TITRE', 'TYPE_DOC', 'REFERENCE', 'VERSION', 'STATUT', 'PROPRIETAIRE_ID',
            'DEPARTEMENT', 'DESCRIPTION', 'FICHIER_NOM', 'FICHIER_TYPE', 'FICHIER_TAILLE',
            'FICHIER_URL', 'CREE_LE', 'MODIFIE_LE', 'MODIFIE_PAR']
    row = {}
    for c in cols:
        v = P.get(c)
        if v in (None, ''):
            v = P.get('D_' + c, '') or ''
        row[c] = v
    row['DOC_ID'] = P.get('DOC_ID') or P.get('D_DOC_ID', '') or ''
    row['STATUT'] = P.get('STATUT', '')
    row['MODIFIE_LE'] = P.get('MAINTENANT', '')
    row['MODIFIE_PAR'] = P.get('AUTEUR', '')
    return {'ok': '1', 'message': '', 'properties': P, 'content': data_xml([ligne(row)])}
