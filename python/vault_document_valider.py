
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

# VAULT DOC — étape « Valider le document » (dépôt d'un nouveau document ou d'une nouvelle version).
# Entrée : content = XML de doc_versions (versions existantes du document).
# Contrôles : titre et type obligatoires, fichier requis, document trouvé (si édition),
# propriétaire uniquement, pas de dépôt pendant une validation en cours.
# Sortie : ok, message, colonnes du document (DOC_ID, VERSION, STATUT, FICHIER_*),
# VERSION_ID, FICHIER_ID, NOTES, EV_ACTION, EV_DETAIL. Nouveau DOC_ID = DOC-AAAAMMJJHHMMSS.

def step(input):
    P = dict(input.get('properties') or {})
    versions = xml_rows(input.get('content') or '')

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    types = ['PROCEDURE', 'POLITIQUE', 'MODE_OPERATOIRE', 'CONTRAT', 'RAPPORT', 'AUTRE']
    titre = g('TITRE').strip()
    type_doc = g('TYPE_DOC').strip().upper()
    doc_id = g('DOC_ID', '-')
    nouveau = doc_id in ('', '-')
    msg = ''

    if not titre:
        msg = 'Le titre est obligatoire'
    elif type_doc not in types:
        msg = 'Type de document invalide (' + ', '.join(types) + ')'
    elif not g('FICHIER_NOM') and not g('FICHIER_URL'):
        msg = 'Un fichier ou une URL de fichier est requis'
    elif not nouveau and P.get('DOC_TROUVE') != '1':
        msg = 'Document introuvable'
    elif not nouveau and P.get('AUTEUR') != P.get('D_PROPRIETAIRE_ID'):
        msg = "Seul le propriétaire du document peut y déposer une version"
    elif not nouveau and P.get('D_STATUT') == 'EN_VALIDATION':
        msg = 'Une validation est en cours sur ce document'
    if msg:
        P['ok'] = '0'
        P['message'] = msg
        return {'ok': '0', 'message': msg, 'properties': P, 'content': ''}

    if nouveau:
        st = stamp(P.get('MAINTENANT'))
        if not st:
            P['ok'] = '0'
            P['message'] = 'Horodatage manquant (MAINTENANT)'
            return {'ok': '0', 'message': P['message'], 'properties': P, 'content': ''}
        doc_id = 'DOC-' + st
        version = 'V01'
        P['DOC_ID'] = doc_id
        P['PROPRIETAIRE_ID'] = P.get('AUTEUR', '')
        P['CREE_LE'] = P.get('MAINTENANT', '')
        ev = 'DOCUMENT_CREE'
    else:
        maxi = 0
        for r in versions:
            v = r.get('VERSION', '')
            if v.startswith('V'):
                try:
                    n = int(v[1:])
                except ValueError:
                    n = 0
                if n > maxi:
                    maxi = n
        version = 'V' + ('0' + str(maxi + 1))[-2:]
        ev = 'VERSION_DEPOSEE'

    b64 = P.get('FICHIER_B64') or ''
    version_id = doc_id + '_' + version
    P['VERSION'] = version
    P['STATUT'] = 'BROUILLON'
    P['VERSION_ID'] = version_id
    P['FICHIER_ID'] = version_id
    if b64:
        P['FICHIER_TAILLE'] = str(len(b64) * 3 // 4)
        P['FICHIER_URL'] = 'fichiers:' + version_id
        P['FICHIER_TYPE'] = g('FICHIER_TYPE', 'application/octet-stream')
    P['MODIFIE_LE'] = P.get('MAINTENANT', '')
    P['MODIFIE_PAR'] = P.get('AUTEUR', '')
    P['EV_ACTION'] = ev
    P['EV_DETAIL'] = titre + ' (' + version + ')'
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
