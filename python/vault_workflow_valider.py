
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

# VAULT DOC — étape « Lancer le circuit » (démarrage du workflow d'approbation).
# Entrée : content = XML de doc_utilisateurs (utilisateurs ACTIF).
# Propriétés : D_* (document mémorisé), WFS_XML / NB_EN_COURS (circuits existants), payload.
# Contrôles : document trouvé, statut BROUILLON ou REFUSE, aucun circuit en cours, au moins un
# approbateur, approbateurs actifs (rôle APPROBATEUR ou ADMIN), distincts, différents du propriétaire.
# Sortie : ok, message, W_* (ligne workflow), APPROBATEURS, STATUT (document), EV_ACTION, EV_DETAIL.

def step(input):
    P = dict(input.get('properties') or {})
    users = xml_rows(input.get('content') or '')

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    liste = []
    for x in g('APPROBATEURS').split(','):
        x = x.strip()
        if x and x not in liste:
            liste.append(x)
    msg = ''
    if P.get('DOC_TROUVE') != '1':
        msg = 'Document introuvable'
    elif P.get('D_STATUT') not in ('BROUILLON', 'REFUSE'):
        msg = "Le document n'est pas en état d'être soumis (statut " + g('D_STATUT', '-') + ')'
    elif g('NB_EN_COURS', '0') != '0':
        msg = 'Un circuit d\'approbation est déjà en cours sur ce document'
    elif not liste:
        msg = 'Au moins un approbateur est requis'
    else:
        umap = {}
        for u in users:
            umap[u.get('USER_ID', '')] = u
        for a in liste:
            u = umap.get(a)
            if not u:
                msg = 'Approbateur inconnu : ' + a
                break
            if u.get('STATUT') != 'ACTIF':
                msg = 'Approbateur inactif : ' + a
                break
            if u.get('ROLE') not in ('APPROBATEUR', 'ADMIN'):
                msg = a + " n'a pas le rôle approbateur"
                break
            if a == P.get('D_PROPRIETAIRE_ID'):
                msg = "Le propriétaire du document ne peut pas l'approuver"
                break
    if msg:
        P['ok'] = '0'
        P['message'] = msg
        return {'ok': '0', 'message': msg, 'properties': P, 'content': ''}

    st = stamp(P.get('MAINTENANT'))
    if not st:
        P['ok'] = '0'
        P['message'] = 'Horodatage manquant (MAINTENANT)'
        return {'ok': '0', 'message': P['message'], 'properties': P, 'content': ''}

    wf_id = 'WF-' + st
    P['WF_ID'] = wf_id
    P['W_WF_ID'] = wf_id
    P['W_DOC_ID'] = g('DOC_ID')
    P['W_TYPE_WF'] = 'APPROBATION'
    P['W_STATUT'] = 'EN_COURS'
    P['W_NB_TACHES'] = str(len(liste))
    P['W_APPROBATEURS'] = ', '.join(liste)
    P['APPROBATEURS'] = ', '.join(liste)
    P['W_INITIE_PAR'] = P.get('AUTEUR', '')
    P['W_INITIE_LE'] = P.get('MAINTENANT', '')
    P['W_CLOTURE_LE'] = ''
    P['W_COMMENTAIRE'] = g('COMMENTAIRE')
    P['STATUT'] = 'EN_VALIDATION'
    P['MODIFIE_LE'] = P.get('MAINTENANT', '')
    P['MODIFIE_PAR'] = P.get('AUTEUR', '')
    P['EV_ACTION'] = 'WORKFLOW_DEMARRE'
    P['EV_DETAIL'] = 'Circuit ' + wf_id + ' : ' + str(len(liste)) + ' approbateur(s) — ' + ', '.join(liste)
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
