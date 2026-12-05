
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

# VAULT DOC — étape « Lire la requête » (première étape de chaque flux).
# Entrée : content = JSON plat envoyé par l'app (ex. {"DOC_ID":"-","TITRE":"..."}).
# Sortie : chaque clé devient une propriété ; MAINTENANT, AUTEUR et COMMENTAIRE initialisés si absents.

def parse_json(txt):
    # Parseur minimal pour un objet JSON plat (chaînes, nombres, booléens, null).
    txt = (txt or '').strip()
    if not (txt.startswith('{') and txt.endswith('}')):
        return {}
    body = txt[1:-1]
    props = {}
    i = 0
    n = len(body)
    while i < n:
        while i < n and body[i] in ' ,\r\n\t':
            i = i + 1
        if i >= n or body[i] != '"':
            break
        j = i + 1
        key = ''
        while j < n and body[j] != '"':
            if body[j] == '\\' and j + 1 < n:
                j = j + 1
            key = key + body[j]
            j = j + 1
        j = j + 1
        while j < n and body[j] != ':':
            j = j + 1
        j = j + 1
        while j < n and body[j] in ' \r\n\t':
            j = j + 1
        if j < n and body[j] == '"':
            j = j + 1
            val = ''
            while j < n and body[j] != '"':
                if body[j] == '\\' and j + 1 < n:
                    c = body[j + 1]
                    if c == 'n':
                        val = val + '\n'
                    elif c == 't':
                        val = val + '\t'
                    elif c == 'u' and j + 5 < n:
                        try:
                            val = val + chr(int(body[j + 2:j + 6], 16))
                        except ValueError:
                            val = val + '?'
                        j = j + 4
                    else:
                        val = val + c
                    j = j + 2
                else:
                    val = val + body[j]
                    j = j + 1
            j = j + 1
        else:
            val = ''
            while j < n and body[j] != ',':
                val = val + body[j]
                j = j + 1
            val = val.strip()
            if val == 'true':
                val = '1'
            elif val in ('null', 'undefined', 'false'):
                val = ''
        props[key] = val
        i = j
    return props

def step(input):
    P = dict(input.get('properties') or {})
    payload = parse_json(input.get('content') or '')
    for k in payload:
        P[k] = payload[k]
    if 'MAINTENANT' not in P:
        P['MAINTENANT'] = ''
    if 'AUTEUR' not in P:
        P['AUTEUR'] = ''
    if 'COMMENTAIRE' not in P:
        P['COMMENTAIRE'] = ''
    P['ok'] = '1'
    P['message'] = ''
    return {'ok': '1', 'message': '', 'properties': P, 'content': ''}
