import importlib.util, json, os, sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def load(name):
    spec = importlib.util.spec_from_file_location(name, 'python/' + name + '.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def run(mod, props=None, content=''):
    return mod.step({'properties': props or {}, 'content': content})

def ok(label, out, expect_ok='1'):
    s = out['properties'].get('ok')
    status = 'OK ' if s == expect_ok else 'FAIL'
    print(f"[{status}] {label}: ok={s} message={out['properties'].get('message','')!r}")
    return out

NOW = '2026-12-05T09:00:00.000Z'
req = load('vault_req'); memo_doc = load('vault_memo_doc'); memo_wfs = load('vault_memo_wfs')
val_doc = load('vault_document_valider'); val_wf = load('vault_workflow_valider')
val_dec = load('vault_decision_valider'); ann = load('vault_annuler')
l_doc = load('vault_ligne_document'); l_wfs = load('vault_ligne_workflow')
l_taches = load('vault_lignes_taches'); l_t = load('vault_ligne_tache')
l_tnext = load('vault_ligne_tache_suivante'); l_ev = load('vault_ligne_evenement')

# --- Flux 1 : nouveau document ---
p = req.step({'properties': {}, 'content': json.dumps({'DOC_ID': '-', 'TITRE': 'Procédure X', 'TYPE_DOC': 'PROCEDURE', 'FICHIER_NOM': 'x.pdf', 'FICHIER_TYPE': 'application/pdf', 'FICHIER_B64': 'AAAA', 'MAINTENANT': NOW, 'AUTEUR': 'U004'})})['properties']
ok('req', {'properties': p})
p = memo_doc.step({'properties': p, 'content': ''})['properties']
p = val_doc.step({'properties': p, 'content': ''})['properties']
ok('valider nouveau doc', {'properties': p})
assert p['DOC_ID'].startswith('DOC-') and p['VERSION'] == 'V01' and p['STATUT'] == 'BROUILLON'
xml = l_doc.step({'properties': p, 'content': ''})['content']
assert '<DOC_ID>' in xml and '<VERSION>V01</VERSION>' in xml
print('ligne document:', xml[:120], '...')

# --- Refus : titre manquant ---
p2 = req.step({'properties': {}, 'content': json.dumps({'DOC_ID': '-', 'TYPE_DOC': 'PROCEDURE', 'MAINTENANT': NOW, 'AUTEUR': 'U004'})})['properties']
r = val_doc.step({'properties': p2, 'content': ''})
ok('titre manquant (attendu KO)', r, '0')

# --- Flux 3 : démarrage circuit ---
doc_xml = '<data><row><DOC_ID>DOC-1</DOC_ID><TITRE>Procédure X</TITRE><VERSION>V01</VERSION><STATUT>BROUILLON</STATUT><PROPRIETAIRE_ID>U004</PROPRIETAIRE_ID></row></data>'
p3 = req.step({'properties': {}, 'content': json.dumps({'DOC_ID': 'DOC-1', 'APPROBATEURS': 'U002, U003', 'COMMENTAIRE': 'Merci', 'MAINTENANT': NOW, 'AUTEUR': 'U004'})})['properties']
p3 = memo_doc.step({'properties': p3, 'content': doc_xml})['properties']
p3 = memo_wfs.step({'properties': p3, 'content': ''})['properties']
users_xml = '<data><row><USER_ID>U002</USER_ID><ROLE>APPROBATEUR</ROLE><STATUT>ACTIF</STATUT></row><row><USER_ID>U003</USER_ID><ROLE>APPROBATEUR</ROLE><STATUT>ACTIF</STATUT></row><row><USER_ID>U004</USER_ID><ROLE>DEPOSANT</ROLE><STATUT>ACTIF</STATUT></row></data>'
p3 = val_wf.step({'properties': p3, 'content': users_xml})['properties']
ok('lancer circuit', {'properties': p3})
assert p3['W_NB_TACHES'] == '2' and p3['STATUT'] == 'EN_VALIDATION'
taches = l_taches.step({'properties': p3, 'content': ''})['content']
assert '_T01' in taches and 'A_TRAITER' in taches and '_T02' in taches and 'EN_ATTENTE' in taches
print('taches:', taches)

# --- Auto-approbation refusée ---
p4 = req.step({'properties': {}, 'content': json.dumps({'DOC_ID': 'DOC-1', 'APPROBATEURS': 'U004', 'MAINTENANT': NOW, 'AUTEUR': 'U004'})})['properties']
p4 = memo_doc.step({'properties': p4, 'content': doc_xml})['properties']
p4 = memo_wfs.step({'properties': p4, 'content': ''})['properties']
r = val_wf.step({'properties': p4, 'content': users_xml})
ok('auto-approbation (attendu KO)', r, '0')

# --- Flux 4 : décision T01 approuvée -> T02 activée ---
task_xml = '<data><row><TACHE_ID>WF-1_T01</TACHE_ID><WF_ID>WF-1</WF_ID><DOC_ID>DOC-1</DOC_ID><APPROBATEUR_ID>U002</APPROBATEUR_ID><ORDRE>1</ORDRE><STATUT>A_TRAITER</STATUT><DECISION></DECISION><COMMENTAIRE></COMMENTAIRE><ASSIGNE_LE>' + NOW + '</ASSIGNE_LE><TRAITE_LE></TRAITE_LE></row></data>'
wf_xml = '<data><row><WF_ID>WF-1</WF_ID><DOC_ID>DOC-1</DOC_ID><TYPE_WF>APPROBATION</TYPE_WF><STATUT>EN_COURS</STATUT><NB_TACHES>2</NB_TACHES><APPROBATEURS>U002, U003</APPROBATEURS><INITIE_PAR>U004</INITIE_PAR><INITIE_LE>' + NOW + '</INITIE_LE><CLOTURE_LE></CLOTURE_LE><COMMENTAIRE></COMMENTAIRE></row></data>'
p5 = req.step({'properties': {}, 'content': json.dumps({'TACHE_ID': 'WF-1_T01', 'DECISION': 'APPROUVE', 'COMMENTAIRE': '', 'MAINTENANT': NOW, 'AUTEUR': 'U002'})})['properties']
p5 = load('vault_memo_tache').step({'properties': p5, 'content': task_xml})['properties']
p5 = load('vault_memo_wf').step({'properties': p5, 'content': wf_xml})['properties']
p5 = memo_doc.step({'properties': p5, 'content': doc_xml})['properties']
p5 = val_dec.step({'properties': p5, 'content': ''})['properties']
ok('décision T01', {'properties': p5})
assert p5['NEXT_TACHE_ID'] == 'WF-1_T02' and p5['NEXT_STATUT'] == 'A_TRAITER' and p5['STATUT'] == 'EN_VALIDATION'
nxt = l_tnext.step({'properties': p5, 'content': ''})['content']
assert '<APPROBATEUR_ID>U003</APPROBATEUR_ID>' in nxt and '<STATUT>A_TRAITER</STATUT>' in nxt
print('tache suivante:', nxt)

# --- Décision T02 approuvée -> workflow APPROUVE, doc APPROUVE ---
p6 = req.step({'properties': {}, 'content': json.dumps({'TACHE_ID': 'WF-1_T02', 'DECISION': 'APPROUVE', 'MAINTENANT': NOW, 'AUTEUR': 'U003'})})['properties']
task2 = task_xml.replace('WF-1_T01', 'WF-1_T02').replace('<APPROBATEUR_ID>U002</APPROBATEUR_ID>', '<APPROBATEUR_ID>U003</APPROBATEUR_ID>').replace('<ORDRE>1</ORDRE>', '<ORDRE>2</ORDRE>').replace('<STATUT>A_TRAITER</STATUT>', '<STATUT>A_TRAITER</STATUT>')
p6 = load('vault_memo_tache').step({'properties': p6, 'content': task2})['properties']
p6 = load('vault_memo_wf').step({'properties': p6, 'content': wf_xml})['properties']
p6 = memo_doc.step({'properties': p6, 'content': doc_xml})['properties']
p6 = val_dec.step({'properties': p6, 'content': ''})['properties']
ok('décision T02 (dernière)', {'properties': p6})
assert p6['STATUT'] == 'APPROUVE' and p6['W_STATUT'] == 'APPROUVE'

# --- Refus sans commentaire (KO) ---
p7 = req.step({'properties': {}, 'content': json.dumps({'TACHE_ID': 'WF-1_T01', 'DECISION': 'REFUSE', 'COMMENTAIRE': '', 'MAINTENANT': NOW, 'AUTEUR': 'U002'})})['properties']
p7 = load('vault_memo_tache').step({'properties': p7, 'content': task_xml})['properties']
p7 = load('vault_memo_wf').step({'properties': p7, 'content': wf_xml})['properties']
p7 = memo_doc.step({'properties': p7, 'content': doc_xml})['properties']
r = val_dec.step({'properties': p7, 'content': ''})
ok('refus sans commentaire (attendu KO)', r, '0')

# --- Mauvais approbateur (KO) ---
p8 = req.step({'properties': {}, 'content': json.dumps({'TACHE_ID': 'WF-1_T01', 'DECISION': 'APPROUVE', 'MAINTENANT': NOW, 'AUTEUR': 'U003'})})['properties']
p8 = load('vault_memo_tache').step({'properties': p8, 'content': task_xml})['properties']
p8 = load('vault_memo_wf').step({'properties': p8, 'content': wf_xml})['properties']
p8 = memo_doc.step({'properties': p8, 'content': doc_xml})['properties']
r = val_dec.step({'properties': p8, 'content': ''})
ok('mauvais approbateur (attendu KO)', r, '0')

# --- Flux 5 : annulation ---
p9 = req.step({'properties': {}, 'content': json.dumps({'WF_ID': 'WF-1', 'MAINTENANT': NOW, 'AUTEUR': 'U004'})})['properties']
p9 = load('vault_memo_wf').step({'properties': p9, 'content': wf_xml})['properties']
p9 = memo_doc.step({'properties': p9, 'content': doc_xml})['properties']
p9 = ann.step({'properties': p9, 'content': ''})['properties']
ok('annulation', {'properties': p9})
assert p9['W_STATUT'] == 'ANNULE' and p9['STATUT'] == 'BROUILLON'

# --- Annulation par un autre utilisateur (KO) ---
p10 = req.step({'properties': {}, 'content': json.dumps({'WF_ID': 'WF-1', 'MAINTENANT': NOW, 'AUTEUR': 'U002'})})['properties']
p10 = load('vault_memo_wf').step({'properties': p10, 'content': wf_xml})['properties']
p10 = memo_doc.step({'properties': p10, 'content': doc_xml})['properties']
r = ann.step({'properties': p10, 'content': ''})
ok('annulation par un tiers (attendu KO)', r, '0')

# --- Événement ---
ev = l_ev.step({'properties': p9, 'content': ''})['content']
print('evenement:', ev)
assert '<ACTION>WORKFLOW_ANNULE</ACTION>' in ev

print('\nTous les scénarios passent.')
