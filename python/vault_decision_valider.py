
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

# VAULT DOC — étape « Contrôler la décision » (approuver / refuser une tâche d'approbation).
# Entrée : content = XML de doc_documents (le document, relu). Propriétés : T_* (tâche), W_* (workflow), D_*.
# Contrôles : tâche trouvée et à traiter (A_TRAITER), auteur = approbateur désigné (pas d'auto-approbation),
# décision APPROUVE ou REFUSE, commentaire obligatoire en cas de refus.
# Sortie : ok, message, T_* mis à jour, W_* mis à jour, NEXT_* (tâche suivante),
# STATUT (document), EV_ACTION, EV_DETAIL.

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    decision = g('DECISION').strip().upper()
    tache_id = g('TACHE_ID')
    msg = ''
    if P.get('TACHE_TROUVEE') != '1' or not tache_id or tache_id == '-':
        msg = 'Tâche introuvable'
    elif tache_id != g('T_TACHE_ID', '-'):
        msg = 'Tâche introuvable'
    elif g('T_STATUT') != 'A_TRAITER':
        msg = "Cette tâche n'est pas à traiter"
    elif P.get('AUTEUR') != g('T_APPROBATEUR_ID'):
        msg = "Seul l'approbateur désigné peut traiter cette tâche"
    elif decision not in ('APPROUVE', 'REFUSE'):
        msg = 'Décision invalide (APPROUVE ou REFUSE)'
    elif decision == 'REFUSE' and not g('COMMENTAIRE').strip():
        msg = 'Un commentaire est obligatoire pour un refus'
    if msg:
        P['ok'] = '0'
        P['message'] = msg
        return {'ok': '0', 'message': msg, 'properties': P, 'content': ''}

    try:
        ordre = int(g('T_ORDRE', '0'))
    except ValueError:
        ordre = 0
    try:
        nb = int(g('W_NB_TACHES', '0'))
    except ValueError:
        nb = 0
    derniere = ordre >= nb
    refus = decision == 'REFUSE'

    P['T_STATUT'] = decision
    P['T_DECISION'] = decision
    P['T_COMMENTAIRE'] = g('COMMENTAIRE')
    P['T_TRAITE_LE'] = P.get('MAINTENANT', '')

    if refus:
        w_statut = 'REFUSE'
        d_statut = 'REFUSE'
    elif derniere:
        w_statut = 'APPROUVE'
        d_statut = 'APPROUVE'
    else:
        w_statut = 'EN_COURS'
        d_statut = 'EN_VALIDATION'
    P['W_STATUT'] = w_statut
    P['W_CLOTURE_LE'] = P.get('MAINTENANT', '') if w_statut != 'EN_COURS' else g('W_CLOTURE_LE')
    P['W_COMMENTAIRE'] = g('COMMENTAIRE') if refus else g('W_COMMENTAIRE')
    P['STATUT'] = d_statut
    P['MODIFIE_LE'] = P.get('MAINTENANT', '')
    P['MODIFIE_PAR'] = P.get('AUTEUR', '')

    if (not refus) and (not derniere):
        nxt = ordre + 1
        P['NEXT_TACHE_ID'] = g('W_WF_ID') + '_T' + ('0' + str(nxt))[-2:]
        P['NEXT_STATUT'] = 'A_TRAITER'
        P['NEXT_ORDRE'] = str(nxt)
        apps = [x.strip() for x in g('W_APPROBATEURS').split(',') if x.strip()]
        P['NEXT_APPROBATEUR_ID'] = apps[nxt - 1] if nxt - 1 < len(apps) else ''
    else:
        P['NEXT_TACHE_ID'] = tache_id
        P['NEXT_STATUT'] = P['T_STATUT']
        P['NEXT_ORDRE'] = g('T_ORDRE')
        P['NEXT_APPROBATEUR_ID'] = g('T_APPROBATEUR_ID')

    P['EV_ACTION'] = 'REFUS' if refus else 'APPROBATION'
    P['EV_DETAIL'] = 'Tâche ' + tache_id + ' — ' + decision
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
