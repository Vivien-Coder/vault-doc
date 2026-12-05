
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

# VAULT DOC — étape « Valider l'utilisateur » (création / modification, rôle ADMIN dans l'app).
# Contrôles : USER_ID, NOM, PRENOM, EMAIL obligatoires, e-mail valide (contient @ et un point),
# ROLE dans LECTEUR / DEPOSANT / APPROBATEUR / ADMIN, STATUT dans ACTIF / INACTIF (ACTIF par défaut).
# Sortie : ok, message, colonnes de l'utilisateur.

def step(input):
    P = dict(input.get('properties') or {})

    def g(k, d=''):
        v = P.get(k)
        return v if v not in (None, '') else d

    roles = ['LECTEUR', 'DEPOSANT', 'APPROBATEUR', 'ADMIN']
    role = g('ROLE').strip().upper()
    statut = g('STATUT').strip().upper() or 'ACTIF'
    email = g('EMAIL').strip()
    msg = ''
    if not g('USER_ID').strip():
        msg = "L'identifiant utilisateur est obligatoire"
    elif not g('NOM').strip():
        msg = 'Le nom est obligatoire'
    elif not g('PRENOM').strip():
        msg = 'Le prénom est obligatoire'
    elif '@' not in email or '.' not in email.split('@')[-1]:
        msg = 'Adresse e-mail invalide'
    elif role not in roles:
        msg = 'Rôle invalide (' + ', '.join(roles) + ')'
    elif statut not in ('ACTIF', 'INACTIF'):
        msg = 'Statut invalide (ACTIF ou INACTIF)'
    if msg:
        P['ok'] = '0'
        P['message'] = msg
        return {'ok': '0', 'message': msg, 'properties': P, 'content': ''}

    P['ROLE'] = role
    P['STATUT'] = statut
    P['CREE_LE'] = g('CREE_LE', P.get('MAINTENANT', ''))
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
