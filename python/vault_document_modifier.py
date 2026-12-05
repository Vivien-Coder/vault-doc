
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

# VAULT DOC — étape « Contrôler la modification » (métadonnées d'un document).
# Entrée : content = XML de doc_documents (le document, relu). Propriétés : D_* (mémorisées), payload.
# Contrôles : document trouvé, propriétaire uniquement, pas de modification pendant une validation,
# titre obligatoire, type valide. Sortie : ok, message, colonnes modifiées, EV_ACTION, EV_DETAIL.

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    types = ['PROCEDURE', 'POLITIQUE', 'MODE_OPERATOIRE', 'CONTRAT', 'RAPPORT', 'AUTRE']
    titre = g('TITRE').strip()
    type_doc = g('TYPE_DOC').strip().upper()
    msg = ''
    if P.get('DOC_TROUVE') != '1':
        msg = 'Document introuvable'
    elif P.get('AUTEUR') != P.get('D_PROPRIETAIRE_ID'):
        msg = "Seul le propriétaire du document peut le modifier"
    elif P.get('D_STATUT') == 'EN_VALIDATION':
        msg = 'Une validation est en cours sur ce document'
    elif not titre:
        msg = 'Le titre est obligatoire'
    elif type_doc not in types:
        msg = 'Type de document invalide'
    if msg:
        P['ok'] = '0'
        P['message'] = msg
        return {'ok': '0', 'message': msg, 'properties': P, 'content': ''}

    P['TITRE'] = titre
    P['TYPE_DOC'] = type_doc
    P['REFERENCE'] = g('REFERENCE')
    P['DEPARTEMENT'] = g('DEPARTEMENT')
    P['DESCRIPTION'] = g('DESCRIPTION')
    P['STATUT'] = P.get('D_STATUT', 'BROUILLON')
    P['MODIFIE_LE'] = P.get('MAINTENANT', '')
    P['MODIFIE_PAR'] = P.get('AUTEUR', '')
    P['EV_ACTION'] = 'DOCUMENT_MODIFIE'
    P['EV_DETAIL'] = 'Métadonnées modifiées : ' + titre
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
