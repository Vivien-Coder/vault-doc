// VAULT DOC — coffre-fort documentaire & circuits d'approbation (FlowEngine code app).
// Pages : accueil, documents, validations (tâches d'approbation), circuits, administration.
// Lectures (app.data.query) : documents, versions, workflows, taches, utilisateurs, evenements, fichiers.
// Écritures : uniquement via les flux : document_deposer, document_modifier, workflow_demarrer,
// workflow_decision, workflow_annuler, utilisateur_enregistrer. Identifiants et valeurs énumérées en MAJUSCULES.
// Rôles : app.access = rôle de l'utilisateur ; app.can('alias') indique si une table/action est
// autorisée (voir docs/roles.md). Sans configuration des rôles, tout est affiché.
// Identité : l'utilisateur courant se choisit dans le menu en bas à gauche (démonstration) ;
// à remplacer par l'identité de la plateforme.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const lc = (v) => String(v || '').toLowerCase();
const by = (column, value, operator = '==') => ({ column, operator, value });
const rowOf = (r) => (r && r.columns ? r.columns : r);
const fmtDT = (v) => String(v || '').replace('T', ' ').slice(0, 16);
const fmtSize = (n) => {
  const x = parseFloat(n) || 0;
  if (x < 1024) return Math.round(x) + ' o';
  if (x < 1048576) return (x / 1024).toFixed(1) + ' Ko';
  return (x / 1048576).toFixed(1) + ' Mo';
};
const ini = (u) => ((u?.PRENOM || ' ')[0] + (u?.NOM || ' ')[0]).toUpperCase();
const fileB64 = (file) => new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(file);
});

// Adaptateurs plateforme : à aligner sur votre version (lectures / appels de flux / identité / rôle).
const hasApp = typeof app !== 'undefined';
const query = async (alias, filters = []) => {
  if (hasApp && app.data && typeof app.data.query === 'function') return (await app.data.query(alias, filters)).map(rowOf);
  return [];
};
const runFlow = async (alias, payload) => {
  if (hasApp && app.flow && typeof app.flow.run === 'function') return app.flow.run(alias, payload);
  if (hasApp && typeof app.runFlow === 'function') return app.runFlow(alias, payload);
  throw new Error('Appel de flux non supporté sur cette version de plateforme');
};
const can = (alias) => {
  try { if (hasApp && typeof app.can === 'function') return !!app.can(alias); } catch (e) { /* rôles non configurés */ }
  return true;
};

const TYPES_DOC = ['PROCEDURE', 'POLITIQUE', 'MODE_OPERATOIRE', 'CONTRAT', 'RAPPORT', 'AUTRE'];
const ROLES = ['LECTEUR', 'DEPOSANT', 'APPROBATEUR', 'ADMIN'];
const BADGE_DOC = { BROUILLON: 'gray', EN_VALIDATION: 'warn', APPROUVE: 'ok', REFUSE: 'ko', OBSOLETE: 'gray' };
const BADGE_WF = { EN_COURS: 'warn', APPROUVE: 'ok', REFUSE: 'ko', ANNULE: 'gray' };
const BADGE_TACHE = { EN_ATTENTE: 'gray', A_TRAITER: 'warn', APPROUVE: 'ok', REFUSE: 'ko' };

const state = {
  page: 'home',
  me: null,
  users: [], docs: [], versions: [], wfs: [], taches: [], events: [],
  q: '', fStatut: '', fType: '',
};

// ---------- Identité & permissions ----------

const myRole = () => state.me?.ROLE || (hasApp && app.access) || 'LECTEUR';
const isAdmin = () => myRole() === 'ADMIN';
const isDeposant = () => ['DEPOSANT', 'ADMIN'].includes(myRole());
const isApprobateur = () => ['APPROBATEUR', 'ADMIN'].includes(myRole());
const userName = (id) => {
  const u = state.users.find((x) => x.USER_ID === id);
  return u ? `${u.PRENOM} ${u.NOM}` : (id || '—');
};
const docReadable = (d) => isAdmin() || d.STATUT === 'APPROUVE' || (d.PROPRIETAIRE_ID === state.me?.USER_ID && isDeposant());

function setMe(u) {
  state.me = u || null;
  if (!u) return;
  $('#vd-avatar').textContent = ini(u);
  $('#vd-me-name').textContent = `${u.PRENOM} ${u.NOM}`;
  $('#vd-me-role').textContent = u.ROLE;
  render();
}

// ---------- Chargement ----------

async function loadAll() {
  [state.users, state.docs, state.versions, state.wfs, state.taches, state.events] = await Promise.all([
    query('utilisateurs'),
    query('documents'),
    query('versions'),
    query('workflows'),
    query('taches'),
    query('evenements'),
  ]);
  state.users.sort((a, b) => lc(a.NOM).localeCompare(lc(b.NOM)));
  state.docs.sort((a, b) => lc(b.MODIFIE_LE).localeCompare(lc(a.MODIFIE_LE)));
  if (!state.me) {
    const uid = hasApp && app.user ? (app.user.id || app.user.USER_ID) : null;
    setMe(state.users.find((u) => u.USER_ID === uid) || state.users[0]);
  }
  render();
}

const versionsOf = (docId) => state.versions.filter((v) => v.DOC_ID === docId).sort((a, b) => lc(a.VERSION).localeCompare(lc(b.VERSION)));
const wfsOf = (docId) => state.wfs.filter((w) => w.DOC_ID === docId);
const eventsOf = (docId) => state.events.filter((e) => e.DOC_ID === docId).sort((a, b) => lc(b.HORODATAGE).localeCompare(lc(a.HORODATAGE)));
const tachesOf = (wfId) => state.taches.filter((t) => t.WF_ID === wfId).sort((a, b) => (a.ORDRE | 0) - (b.ORDRE | 0));
const wfEnCoursOf = (docId) => state.wfs.find((w) => w.DOC_ID === docId && w.STATUT === 'EN_COURS');
const myTaches = () => state.taches.filter((t) => t.APPROBATEUR_ID === state.me?.USER_ID && t.STATUT === 'A_TRAITER');

// ---------- Badges & fragments ----------

const badge = (txt, kind) => `<span class="vd-badge vd-badge-${kind}">${esc(txt)}</span>`;
const badgeDoc = (s) => badge(s, BADGE_DOC[s] || 'gray');
const badgeWf = (s) => badge(s, BADGE_WF[s] || 'gray');
const badgeTache = (s) => badge(s, BADGE_TACHE[s] || 'gray');
const empty = (msg) => `<div class="vd-empty">${esc(msg)}</div>`;

// ---------- Pages ----------

function pageHome() {
  const mine = state.docs.filter((d) => d.PROPRIETAIRE_ID === state.me?.USER_ID && d.STATUT !== 'OBSOLETE');
  const taches = myTaches();
  const encours = state.wfs.filter((w) => w.STATUT === 'EN_COURS' && (isAdmin() || w.INITIE_PAR === state.me?.USER_ID || isApprobateur()));
  const feed = state.events.slice().sort((a, b) => lc(b.HORODATAGE).localeCompare(lc(a.HORODATAGE))).slice(0, 10);
  return `
  <div class="vd-cards">
    <div class="vd-card"><small>À valider</small><div class="vd-big">${taches.length}</div><div class="vd-hint">tâche(s) d'approbation en attente</div></div>
    <div class="vd-card"><small>Mes documents</small><div class="vd-big">${mine.length}</div><div class="vd-hint">${mine.filter((d) => d.STATUT === 'APPROUVE').length} approuvé(s)</div></div>
    <div class="vd-card"><small>Circuits en cours</small><div class="vd-big">${encours.length}</div><div class="vd-hint">approbations en cours</div></div>
  </div>
  <div class="vd-panel">
    <h2>Mes validations en attente</h2>
    ${taches.length ? `<div class="vd-table-wrap"><table class="vd-table"><thead><tr><th>Document</th><th>Ordre</th><th>Assignée le</th><th></th></tr></thead><tbody>
      ${taches.map((t) => {
        const d = state.docs.find((x) => x.DOC_ID === t.DOC_ID);
        return `<tr><td class="vd-doc">${esc(d?.TITRE || t.DOC_ID)}<span class="vd-sub">${esc(d?.REFERENCE || '')}</span></td>
        <td>${esc(t.ORDRE)} / ${esc(state.wfs.find((w) => w.WF_ID === t.WF_ID)?.NB_TACHES || '')}</td>
        <td>${fmtDT(t.ASSIGNE_LE)}</td>
        <td><div class="vd-actions">
          <button class="vd-btn mini primary" data-act="decide" data-tache="${esc(t.TACHE_ID)}" data-decision="APPROUVE">Approuver</button>
          <button class="vd-btn mini danger" data-act="decide" data-tache="${esc(t.TACHE_ID)}" data-decision="REFUSE">Refuser</button>
        </div></td></tr>`;
      }).join('')}
    </tbody></table></div>` : empty('Aucune validation en attente.')}
  </div>
  <div class="vd-panel">
    <h2>Derniers événements</h2>
    ${feed.length ? `<ul class="vd-feed">${feed.map((e) => `<li><time>${fmtDT(e.HORODATAGE)}</time>
      <div class="vd-feed-txt"><b>${esc(e.ACTION)}</b> · ${esc(userName(e.AUTEUR))}<span>${esc(e.DETAIL)}</span></div></li>`).join('')}</ul>` : empty('Aucun événement.')}
  </div>`;
}

function pageDocuments() {
  const lecteur = myRole() === 'LECTEUR';
  let docs = state.docs.filter(docReadable);
  if (lecteur) docs = docs.filter((d) => d.STATUT === 'APPROUVE');
  if (state.fStatut) docs = docs.filter((d) => d.STATUT === state.fStatut);
  if (state.fType) docs = docs.filter((d) => d.TYPE_DOC === state.fType);
  if (state.q) docs = docs.filter((d) => [d.TITRE, d.REFERENCE, d.DESCRIPTION, d.DOC_ID].some((v) => lc(v).includes(lc(state.q))));
  const enCours = (d) => !!wfEnCoursOf(d.DOC_ID);
  return `
  <div class="vd-toolbar">
    <input class="vd-input grow" id="vd-q" placeholder="Rechercher un document…" value="${esc(state.q)}">
    <select class="vd-select" id="vd-fstatut">
      <option value="">Tous les statuts</option>
      ${Object.keys(BADGE_DOC).map((s) => `<option value="${s}" ${state.fStatut === s ? 'selected' : ''}>${s}</option>`).join('')}
    </select>
    <select class="vd-select" id="vd-ftype">
      <option value="">Tous les types</option>
      ${TYPES_DOC.map((t) => `<option value="${t}" ${state.fType === t ? 'selected' : ''}>${t}</option>`).join('')}
    </select>
    ${can('document_deposer') && isDeposant() ? `<button class="vd-btn primary" data-act="deposer" data-doc="-">Déposer un document</button>` : ''}
  </div>
  ${docs.length ? `<div class="vd-table-wrap"><table class="vd-table"><thead>
    <tr><th>Document</th><th>Type</th><th>Version</th><th>Statut</th><th>Propriétaire</th><th>Modifié</th><th></th></tr>
  </thead><tbody>
  ${docs.map((d) => `<tr>
    <td class="vd-doc">${esc(d.TITRE)}<span class="vd-sub">${esc(d.REFERENCE || d.DOC_ID)}</span></td>
    <td>${esc(d.TYPE_DOC)}</td>
    <td>${esc(d.VERSION)}</td>
    <td>${badgeDoc(d.STATUT)}${enCours(d) ? ' ' + badge('circuit en cours', 'brand') : ''}</td>
    <td>${esc(userName(d.PROPRIETAIRE_ID))}</td>
    <td>${fmtDT(d.MODIFIE_LE)}</td>
    <td><div class="vd-actions">
      <button class="vd-btn mini" data-act="voir" data-doc="${esc(d.DOC_ID)}">Détail</button>
      ${can('document_deposer') && isDeposant() && d.PROPRIETAIRE_ID === state.me?.USER_ID && d.STATUT !== 'EN_VALIDATION' ? `<button class="vd-btn mini" data-act="deposer" data-doc="${esc(d.DOC_ID)}">Nouvelle version</button>` : ''}
      ${can('document_modifier') && isDeposant() && d.PROPRIETAIRE_ID === state.me?.USER_ID && d.STATUT !== 'EN_VALIDATION' ? `<button class="vd-btn mini" data-act="modifier" data-doc="${esc(d.DOC_ID)}">Modifier</button>` : ''}
      ${can('workflow_demarrer') && isDeposant() && d.PROPRIETAIRE_ID === state.me?.USER_ID && !enCours(d) && ['BROUILLON', 'REFUSE'].includes(d.STATUT) ? `<button class="vd-btn mini primary" data-act="demarrer" data-doc="${esc(d.DOC_ID)}">Lancer le circuit</button>` : ''}
      ${isAdmin() && d.STATUT === 'APPROUVE' ? `<button class="vd-btn mini" data-act="obsolete" data-doc="${esc(d.DOC_ID)}">Rebut</button>` : ''}
    </div></td>
  </tr>`).join('')}
  </tbody></table></div>` : empty('Aucun document à afficher.')}`;
}

function pageValidations() {
  const taches = myTaches();
  if (!isApprobateur() && !taches.length) return empty("Votre rôle n'a pas de validations en attente.");
  return `
  <div class="vd-panel"><h2>Tâches à traiter (${taches.length})</h2>
  ${taches.length ? `<div class="vd-table-wrap"><table class="vd-table"><thead>
    <tr><th>Document</th><th>Circuit</th><th>Ordre</th><th>Initiateur</th><th>Assignée le</th><th></th></tr>
  </thead><tbody>
  ${taches.map((t) => {
    const d = state.docs.find((x) => x.DOC_ID === t.DOC_ID);
    const w = state.wfs.find((x) => x.WF_ID === t.WF_ID);
    return `<tr>
      <td class="vd-doc">${esc(d?.TITRE || t.DOC_ID)}<span class="vd-sub">${esc(d?.REFERENCE || '')}</span></td>
      <td>${esc(t.WF_ID)}</td>
      <td>${esc(t.ORDRE)} / ${esc(w?.NB_TACHES || '?')}</td>
      <td>${esc(userName(w?.INITIE_PAR))}</td>
      <td>${fmtDT(t.ASSIGNE_LE)}</td>
      <td><div class="vd-actions">
        <button class="vd-btn mini" data-act="voir" data-doc="${esc(t.DOC_ID)}">Détail</button>
        <button class="vd-btn mini primary" data-act="decide" data-tache="${esc(t.TACHE_ID)}" data-decision="APPROUVE">Approuver</button>
        <button class="vd-btn mini danger" data-act="decide" data-tache="${esc(t.TACHE_ID)}" data-decision="REFUSE">Refuser</button>
      </div></td></tr>`;
  }).join('')}
  </tbody></table></div>` : empty('Aucune tâche à traiter.')}</div>`;
}

function pageCircuits() {
  let wfs = state.wfs.slice().sort((a, b) => lc(b.INITIE_LE).localeCompare(lc(a.INITIE_LE)));
  if (!isApprobateur() && !isAdmin()) wfs = wfs.filter((w) => w.INITIE_PAR === state.me?.USER_ID);
  return `
  ${wfs.length ? `<div class="vd-table-wrap"><table class="vd-table"><thead>
    <tr><th>Circuit</th><th>Document</th><th>Statut</th><th>Approbateurs</th><th>Initié par</th><th>Initié le</th><th>Clôturé le</th><th></th></tr>
  </thead><tbody>
  ${wfs.map((w) => {
    const d = state.docs.find((x) => x.DOC_ID === w.DOC_ID);
    return `<tr>
      <td class="vd-doc">${esc(w.WF_ID)}<span class="vd-sub">${esc(w.TYPE_WF)}</span></td>
      <td>${esc(d?.TITRE || w.DOC_ID)}</td>
      <td>${badgeWf(w.STATUT)}</td>
      <td>${esc(w.APPROBATEURS || '')}${w.NB_TACHES ? `<span class="vd-sub">${esc(w.NB_TACHES)} étape(s)</span>` : ''}</td>
      <td>${esc(userName(w.INITIE_PAR))}</td>
      <td>${fmtDT(w.INITIE_LE)}</td>
      <td>${fmtDT(w.CLOTURE_LE)}</td>
      <td><div class="vd-actions">
        <button class="vd-btn mini" data-act="circuit" data-wf="${esc(w.WF_ID)}">Détail</button>
        ${can('workflow_annuler') && w.STATUT === 'EN_COURS' && w.INITIE_PAR === state.me?.USER_ID ? `<button class="vd-btn mini danger" data-act="annuler" data-wf="${esc(w.WF_ID)}">Annuler</button>` : ''}
      </div></td></tr>`;
  }).join('')}
  </tbody></table></div>` : empty('Aucun circuit.')}`;
}

function pageAdmin() {
  if (!isAdmin()) return empty('Réservé aux ADMIN.');
  return `
  <div class="vd-toolbar">
    <span class="vd-hint" style="color:var(--vd-muted)">Rôles : LECTEUR, DEPOSANT, APPROBATEUR, ADMIN</span>
    ${can('utilisateur_enregistrer') ? `<button class="vd-btn primary" data-act="user" data-user="-" style="margin-left:auto">Nouvel utilisateur</button>` : ''}
  </div>
  <div class="vd-table-wrap"><table class="vd-table"><thead>
    <tr><th>Utilisateur</th><th>E-mail</th><th>Rôle</th><th>Équipe</th><th>Statut</th><th></th></tr>
  </thead><tbody>
  ${state.users.map((u) => `<tr>
    <td class="vd-doc">${esc(u.PRENOM)} ${esc(u.NOM)}<span class="vd-sub">${esc(u.USER_ID)}</span></td>
    <td>${esc(u.EMAIL)}</td>
    <td>${badge(u.ROLE, u.ROLE === 'ADMIN' ? 'ko' : u.ROLE === 'APPROBATEUR' ? 'brand' : 'gray')}</td>
    <td>${esc(u.EQUIPE || '—')}</td>
    <td>${u.STATUT === 'ACTIF' ? badge('ACTIF', 'ok') : badge('INACTIF', 'ko')}</td>
    <td><div class="vd-actions">${can('utilisateur_enregistrer') ? `<button class="vd-btn mini" data-act="user" data-user="${esc(u.USER_ID)}">Modifier</button>` : ''}</div></td>
  </tr>`).join('')}
  </tbody></table></div>`;
}

// ---------- Rendu global ----------

const TITLES = {
  home: ['Accueil', 'Vue d\u2019ensemble de votre coffre-fort documentaire'],
  documents: ['Documents', 'Stockage, versions et circuits d\u2019approbation'],
  validations: ['Validations', 'Tâches d\u2019approbation qui vous sont assignées'],
  circuits: ['Circuits', 'Workflows d\u2019approbation du coffre-fort'],
  admin: ['Administration', 'Gestion des utilisateurs et des rôles'],
};

function render() {
  const [h1, sub] = TITLES[state.page];
  $('#vd-h1').textContent = h1;
  $('#vd-sub').textContent = sub;
  $$('#vd-nav button').forEach((b) => b.classList.toggle('active', b.dataset.p === state.page));

  const taches = myTaches();
  const count = $('#vd-nav-count');
  count.hidden = !taches.length;
  count.textContent = String(taches.length);
  $('#vd-nav-admin').hidden = !isAdmin();

  const mainBtn = $('#vd-action-main');
  if (state.page === 'documents' && can('document_deposer') && isDeposant()) {
    mainBtn.hidden = false;
    mainBtn.textContent = 'Déposer un document';
    mainBtn.dataset.act = 'deposer';
    mainBtn.dataset.doc = '-';
  } else mainBtn.hidden = true;

  $('#vd-main').innerHTML =
    state.page === 'home' ? pageHome() :
    state.page === 'documents' ? pageDocuments() :
    state.page === 'validations' ? pageValidations() :
    state.page === 'circuits' ? pageCircuits() : pageAdmin();

  const q = $('#vd-q');
  if (q) q.oninput = () => { state.q = q.value; pageDocumentsRefresh(); };
}

function pageDocumentsRefresh() {
  const main = $('#vd-main');
  const pos = main.scrollTop;
  main.innerHTML = pageDocuments();
  main.scrollTop = pos;
  const q = $('#vd-q');
  if (q) {
    q.focus();
    q.setSelectionRange(q.value.length, q.value.length);
    q.oninput = () => { state.q = q.value; pageDocumentsRefresh(); };
  }
}

// ---------- Modales ----------

function openDialog(html) {
  $('#vd-dialog').innerHTML = html;
  $('#vd-overlay').hidden = false;
}
function closeDialog() {
  $('#vd-overlay').hidden = true;
  $('#vd-dialog').innerHTML = '';
}
function dialogActions(submitLabel) {
  return `<div class="vd-dialog-actions">
    <button type="button" class="vd-btn" data-act="close">Annuler</button>
    <button type="button" class="vd-btn primary" data-act="submit">${esc(submitLabel)}</button>
  </div>`;
}
function dialogError() { return `<div class="vd-error" id="vd-error" hidden></div>`; }
function showError(msg) {
  const el = $('#vd-error');
  el.hidden = false;
  el.textContent = msg;
}

const nowISO = () => new Date().toISOString();
const MAINTENANT = () => nowISO();

async function flowCall(alias, payload) {
  try {
    const res = await runFlow(alias, payload);
    const out = typeof res === 'string' ? JSON.parse(res || '{}') : (res || {});
    if (out.ok === false || out.ok === '0' || out.ok === 0) throw new Error(out.message || 'Opération refusée');
    return out;
  } catch (e) {
    const msg = (e && e.message) || 'Erreur inconnue';
    if ($('#vd-error')) showError(msg);
    toast(msg, 'ko');
    return null;
  }
}

function dialogDeposer(doc) {
  const isNew = !doc;
  openDialog(`
    <h2>${isNew ? 'Déposer un document' : 'Nouvelle version — ' + esc(doc.TITRE)}</h2>
    <p class="vd-dialog-sub">${isNew ? 'Le document est créé en BROUILLON (version V01).' : 'Version actuelle : ' + esc(doc.VERSION) + '. La nouvelle version repassera en BROUILLON.'}</p>
    <div class="vd-form">
      ${dialogError()}
      <label>Fichier
        <div class="vd-file-drop" id="vd-drop">Cliquez pour choisir un fichier (PDF, Office, image… ≤ 2 Mo conseillé)</div>
        <input type="file" id="vd-file" hidden>
      </label>
      <label>Titre *<input class="vd-input" id="vd-titre" value="${esc(doc?.TITRE || '')}"></label>
      <div class="vd-two">
        <label>Type *
          <select class="vd-select" id="vd-type">${TYPES_DOC.map((t) => `<option value="${t}" ${doc?.TYPE_DOC === t ? 'selected' : ''}>${t}</option>`).join('')}</select>
        </label>
        <label>Référence<input class="vd-input" id="vd-ref" value="${esc(doc?.REFERENCE || '')}" placeholder="PRO-QUAL-001"></label>
      </div>
      <label>Département<input class="vd-input" id="vd-dep" value="${esc(doc?.DEPARTEMENT || '')}"></label>
      <label>Description<textarea class="vd-area" id="vd-desc">${esc(doc?.DESCRIPTION || '')}</textarea></label>
      ${isNew ? '' : '<label>Notes de version<input class="vd-input" id="vd-notes" placeholder="Objet de cette nouvelle version"></label>'}
      ${dialogActions('Déposer')}
    </div>`);
  const file = $('#vd-file');
  const drop = $('#vd-drop');
  drop.onclick = () => file.click();
  file.onchange = () => {
    const f = file.files[0];
    if (!f) return;
    drop.textContent = `${f.name} — ${fmtSize(f.size)}`;
    drop.classList.add('hasfile');
  };
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const f = file.files[0];
    if (isNew && !f) return showError('Un fichier est requis');
    const titre = $('#vd-titre').value.trim();
    if (!titre) return showError('Le titre est obligatoire');
    const payload = {
      DOC_ID: isNew ? '-' : doc.DOC_ID,
      TITRE: titre,
      TYPE_DOC: $('#vd-type').value,
      REFERENCE: $('#vd-ref').value.trim(),
      DEPARTEMENT: $('#vd-dep').value.trim(),
      DESCRIPTION: $('#vd-desc').value.trim(),
      NOTES: isNew ? '' : $('#vd-notes').value.trim(),
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    };
    if (f) {
      if (f.size > 2 * 1024 * 1024) toast('Fichier volumineux : le transfert peut être lent ou refusé par la plateforme', 'warn');
      payload.FICHIER_NOM = f.name;
      payload.FICHIER_TYPE = f.type || 'application/octet-stream';
      payload.FICHIER_B64 = await fileB64(f);
    }
    const out = await flowCall('document_deposer', payload);
    if (!out) return;
    closeDialog();
    toast(`Version ${out.VERSION || ''} déposée (${out.STATUT || 'BROUILLON'})`, 'ok');
    await loadAll();
  };
}

function dialogModifier(doc) {
  openDialog(`
    <h2>Modifier — ${esc(doc.TITRE)}</h2>
    <p class="vd-dialog-sub">Métadonnées du document ${esc(doc.DOC_ID)}.</p>
    <div class="vd-form">
      ${dialogError()}
      <label>Titre *<input class="vd-input" id="vd-titre" value="${esc(doc.TITRE)}"></label>
      <div class="vd-two">
        <label>Type *<select class="vd-select" id="vd-type">${TYPES_DOC.map((t) => `<option value="${t}" ${doc.TYPE_DOC === t ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
        <label>Référence<input class="vd-input" id="vd-ref" value="${esc(doc.REFERENCE || '')}"></label>
      </div>
      <label>Département<input class="vd-input" id="vd-dep" value="${esc(doc.DEPARTEMENT || '')}"></label>
      <label>Description<textarea class="vd-area" id="vd-desc">${esc(doc.DESCRIPTION || '')}</textarea></label>
      ${dialogActions('Enregistrer')}
    </div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const out = await flowCall('document_modifier', {
      DOC_ID: doc.DOC_ID,
      TITRE: $('#vd-titre').value.trim(),
      TYPE_DOC: $('#vd-type').value,
      REFERENCE: $('#vd-ref').value.trim(),
      DEPARTEMENT: $('#vd-dep').value.trim(),
      DESCRIPTION: $('#vd-desc').value.trim(),
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast('Document mis à jour', 'ok');
    await loadAll();
  };
}

function dialogDemarrer(doc) {
  const approuveurs = state.users.filter((u) => u.STATUT === 'ACTIF' && ['APPROBATEUR', 'ADMIN'].includes(u.ROLE) && u.USER_ID !== doc.PROPRIETAIRE_ID);
  openDialog(`
    <h2>Lancer le circuit d'approbation</h2>
    <p class="vd-dialog-sub">${esc(doc.TITRE)} (${esc(doc.VERSION)}). Choisissez les approbateurs, dans l'ordre de validation.</p>
    <div class="vd-form">
      ${dialogError()}
      <label>Approbateurs * (cochez dans l'ordre ; réordonnez via les flèches)</label>
      <div id="vd-apps">${approuveurs.length ? approuveurs.map((u) => `
        <label style="flex-direction:row;align-items:center;gap:8px">
          <input type="checkbox" value="${esc(u.USER_ID)}"> ${esc(u.PRENOM)} ${esc(u.NOM)} <small>(${esc(u.ROLE)})</small>
        </label>`).join('') : '<div class="vd-empty">Aucun APPROBATEUR ou ADMIN actif.</div>'}
      </div>
      <label>Commentaire<input class="vd-input" id="vd-com" placeholder="Objet de la validation"></label>
      ${dialogActions('Lancer le circuit')}
    </div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const liste = $$('#vd-apps input:checked').map((c) => c.value);
    if (!liste.length) return showError('Sélectionnez au moins un approbateur');
    const out = await flowCall('workflow_demarrer', {
      DOC_ID: doc.DOC_ID,
      APPROBATEURS: liste.join(','),
      COMMENTAIRE: $('#vd-com').value.trim(),
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast(`Circuit ${out.WF_ID || ''} lancé — document EN_VALIDATION`, 'ok');
    await loadAll();
  };
}

function dialogDecide(tacheId, decision) {
  const t = state.taches.find((x) => x.TACHE_ID === tacheId);
  const d = state.docs.find((x) => x.DOC_ID === t?.DOC_ID);
  const refuse = decision === 'REFUSE';
  openDialog(`
    <h2>${refuse ? 'Refuser' : 'Approuver'} — ${esc(d?.TITRE || t?.DOC_ID)}</h2>
    <p class="vd-dialog-sub">Tâche ${esc(tacheId)} · ordre ${esc(t?.ORDRE)} · approbateur ${esc(userName(t?.APPROBATEUR_ID))}</p>
    <div class="vd-form">
      ${dialogError()}
      <label>Commentaire${refuse ? ' * (obligatoire pour un refus)' : ''}<textarea class="vd-area" id="vd-com"></textarea></label>
      ${dialogActions(refuse ? 'Refuser' : 'Approuver')}
    </div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const commentaire = $('#vd-com').value.trim();
    if (refuse && !commentaire) return showError('Un commentaire est obligatoire pour un refus');
    const out = await flowCall('workflow_decision', {
      TACHE_ID: tacheId,
      DECISION: decision,
      COMMENTAIRE: commentaire,
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast(refuse ? 'Document refusé' : `Décision enregistrée (${out.STATUT || ''})`, 'ok');
    await loadAll();
  };
}

function dialogAnnuler(wfId) {
  const w = state.wfs.find((x) => x.WF_ID === wfId);
  openDialog(`
    <h2>Annuler le circuit ${esc(wfId)}</h2>
    <p class="vd-dialog-sub">Le document retournera en BROUILLON et les tâches en attente seront sans effet.</p>
    <div class="vd-form">
      ${dialogError()}
      <label>Commentaire<input class="vd-input" id="vd-com" value=""></label>
      ${dialogActions('Annuler le circuit')}
    </div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const out = await flowCall('workflow_annuler', {
      WF_ID: wfId,
      COMMENTAIRE: $('#vd-com').value.trim(),
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast('Circuit annulé — document en BROUILLON', 'ok');
    await loadAll();
  };
}

function dialogObsolete(doc) {
  openDialog(`
    <h2>Mettre au rebut — ${esc(doc.TITRE)}</h2>
    <p class="vd-dialog-sub">Le document passera en OBSOLETE (hors flux d'approbation).</p>
    <div class="vd-form">${dialogError()}<label>Commentaire<input class="vd-input" id="vd-com"></label>${dialogActions('Mettre au rebut')}</div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const out = await flowCall('document_modifier', {
      DOC_ID: doc.DOC_ID,
      TITRE: doc.TITRE,
      TYPE_DOC: doc.TYPE_DOC,
      REFERENCE: doc.REFERENCE || '',
      DEPARTEMENT: doc.DEPARTEMENT || '',
      DESCRIPTION: doc.DESCRIPTION || '',
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast('Document mis à jour', 'ok');
    await loadAll();
  };
}

function dialogUser(userId) {
  const u = state.users.find((x) => x.USER_ID === userId);
  openDialog(`
    <h2>${u ? 'Modifier' : 'Nouvel'} utilisateur</h2>
    <div class="vd-form">
      ${dialogError()}
      <div class="vd-two">
        <label>Identifiant *<input class="vd-input" id="vd-uid" value="${esc(u?.USER_ID || '')}" ${u ? 'readonly' : 'placeholder="U007"'}></label>
        <label>Équipe<input class="vd-input" id="vd-eq" value="${esc(u?.EQUIPE || '')}"></label>
      </div>
      <div class="vd-two">
        <label>Prénom *<input class="vd-input" id="vd-pn" value="${esc(u?.PRENOM || '')}"></label>
        <label>Nom *<input class="vd-input" id="vd-nm" value="${esc(u?.NOM || '')}"></label>
      </div>
      <label>E-mail *<input class="vd-input" id="vd-em" value="${esc(u?.EMAIL || '')}"></label>
      <div class="vd-two">
        <label>Rôle *<select class="vd-select" id="vd-role">${ROLES.map((r) => `<option value="${r}" ${u?.ROLE === r ? 'selected' : ''}>${r}</option>`).join('')}</select></label>
        <label>Statut *<select class="vd-select" id="vd-st"><option value="ACTIF" ${u?.STATUT !== 'INACTIF' ? 'selected' : ''}>ACTIF</option><option value="INACTIF" ${u?.STATUT === 'INACTIF' ? 'selected' : ''}>INACTIF</option></select></label>
      </div>
      ${dialogActions('Enregistrer')}
    </div>`);
  $('#vd-dialog [data-act="submit"]').onclick = async () => {
    const out = await flowCall('utilisateur_enregistrer', {
      USER_ID: $('#vd-uid').value.trim(),
      NOM: $('#vd-nm').value.trim(),
      PRENOM: $('#vd-pn').value.trim(),
      EMAIL: $('#vd-em').value.trim(),
      ROLE: $('#vd-role').value,
      EQUIPE: $('#vd-eq').value.trim(),
      STATUT: $('#vd-st').value,
      MAINTENANT: MAINTENANT(),
      AUTEUR: state.me.USER_ID,
    });
    if (!out) return;
    closeDialog();
    toast(`Utilisateur ${out.USER_ID || ''} enregistré`, 'ok');
    await loadAll();
  };
}

function dialogVoir(docId) {
  const d = state.docs.find((x) => x.DOC_ID === docId);
  if (!d) return;
  const wfs = wfsOf(docId).sort((a, b) => lc(b.INITIE_LE).localeCompare(lc(a.INITIE_LE)));
  const w = wfs[0];
  const taches = w ? tachesOf(w.WF_ID) : [];
  openDialog(`
    <h2>${esc(d.TITRE)}</h2>
    <p class="vd-dialog-sub">${esc(d.REFERENCE || d.DOC_ID)} · version ${esc(d.VERSION)}</p>
    <dl class="vd-kv">
      <dt>Statut</dt><dd>${badgeDoc(d.STATUT)}</dd>
      <dt>Type</dt><dd>${esc(d.TYPE_DOC)}</dd>
      <dt>Propriétaire</dt><dd>${esc(userName(d.PROPRIETAIRE_ID))}</dd>
      <dt>Département</dt><dd>${esc(d.DEPARTEMENT || '—')}</dd>
      <dt>Fichier</dt><dd>${esc(d.FICHIER_NOM || '—')} ${d.FICHIER_TAILLE ? '(' + fmtSize(d.FICHIER_TAILLE) + ')' : ''}</dd>
      <dt>Description</dt><dd>${esc(d.DESCRIPTION || '—')}</dd>
    </dl>
    <h2 style="font-size:13px">Versions</h2>
    <ul class="vd-feed">${versionsOf(docId).map((v) => `<li><time>${fmtDT(v.CREE_LE)}</time>
      <div class="vd-feed-txt"><b>${esc(v.VERSION)}</b> · ${esc(v.FICHIER_NOM || '')}<span>${esc(v.NOTES || '')}</span>
      <button class="vd-btn mini" data-act="download" data-doc="${esc(d.DOC_ID)}" data-ver="${esc(v.VERSION)}">Télécharger</button></div></li>`).join('') || '<li>Aucune version.</li>'}</ul>
    ${w ? `<h2 style="font-size:13px">Circuit d'approbation (${esc(w.WF_ID)}) ${badgeWf(w.STATUT)}</h2>
    <ul class="vd-feed">${taches.map((t) => `<li><time>${fmtDT(t.TRAITE_LE || t.ASSIGNE_LE)}</time>
      <div class="vd-feed-txt"><b>Étape ${esc(t.ORDRE)}</b> · ${esc(userName(t.APPROBATEUR_ID))} ${badgeTache(t.STATUT)}
      <span>${esc(t.COMMENTAIRE || '')}</span></div></li>`).join('')}</ul>` : ''}
    <h2 style="font-size:13px">Historique</h2>
    <ul class="vd-feed">${eventsOf(docId).map((e) => `<li><time>${fmtDT(e.HORODATAGE)}</time>
      <div class="vd-feed-txt"><b>${esc(e.ACTION)}</b> · ${esc(userName(e.AUTEUR))}<span>${esc(e.DETAIL)}</span></div></li>`).join('') || '<li>Aucun événement.</li>'}</ul>
    <div class="vd-dialog-actions"><button type="button" class="vd-btn" data-act="close">Fermer</button></div>`);
}

function dialogCircuit(wfId) {
  const w = state.wfs.find((x) => x.WF_ID === wfId);
  if (!w) return;
  const d = state.docs.find((x) => x.DOC_ID === w.DOC_ID);
  openDialog(`
    <h2>Circuit ${esc(w.WF_ID)} ${badgeWf(w.STATUT)}</h2>
    <p class="vd-dialog-sub">${esc(d?.TITRE || w.DOC_ID)} · initié par ${esc(userName(w.INITIE_PAR))} le ${fmtDT(w.INITIE_LE)}</p>
    ${w.COMMENTAIRE ? `<p class="vd-dialog-sub">Commentaire : ${esc(w.COMMENTAIRE)}</p>` : ''}
    <ul class="vd-feed">${tachesOf(wfId).map((t) => `<li><time>${fmtDT(t.TRAITE_LE || t.ASSIGNE_LE)}</time>
      <div class="vd-feed-txt"><b>Étape ${esc(t.ORDRE)}</b> · ${esc(userName(t.APPROBATEUR_ID))} ${badgeTache(t.STATUT)}
      <span>${esc(t.COMMENTAIRE || '')}</span></div></li>`).join('')}</ul>
    <div class="vd-dialog-actions">
      ${can('workflow_annuler') && w.STATUT === 'EN_COURS' && w.INITIE_PAR === state.me?.USER_ID ? `<button type="button" class="vd-btn danger" data-act="annuler" data-wf="${esc(wfId)}">Annuler le circuit</button>` : ''}
      <button type="button" class="vd-btn" data-act="close">Fermer</button>
    </div>`);
}

// ---------- Téléchargement ----------

async function download(docId, version) {
  const d = state.docs.find((x) => x.DOC_ID === docId);
  if (!d) return;
  const rows = await query('fichiers', [by('FICHIER_ID', `${docId}_${version}`)]);
  const f = rows[0];
  const a = document.createElement('a');
  if (f && f.CONTENU_B64) {
    a.href = `data:${f.MIME || 'application/octet-stream'};base64,${f.CONTENU_B64}`;
    a.download = f.NOM || docId;
    a.click();
    return;
  }
  const url = (f && /^https?:/i.test(f.NOM || '') && f.NOM) || (/^https?:/i.test(d.FICHIER_URL || '') ? d.FICHIER_URL : '');
  if (url) { window.open(url, '_blank'); return; }
  toast('Fichier non disponible (stocké hors plateforme ou métadonnée seule)', 'warn');
}

// ---------- Toasts ----------

function toast(msg, kind = '') {
  const el = document.createElement('div');
  el.className = `vd-toast ${kind}`;
  el.textContent = msg;
  $('#vd-toasts').appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

// ---------- Menu utilisateur ----------

function toggleMenu() {
  const menu = $('#vd-menu');
  if (!menu.hidden) { menu.hidden = true; return; }
  menu.innerHTML = state.users.map((u) => `
    <button type="button" role="menuitem" data-user="${esc(u.USER_ID)}">
      <span class="vd-avatar">${esc(ini(u))}</span>
      <span>${esc(u.PRENOM)} ${esc(u.NOM)}</span>
      <span class="vd-menu-role">${esc(u.ROLE)}</span>
    </button>`).join('');
  $$('#vd-menu button').forEach((b) => (b.onclick = () => {
    menu.hidden = true;
    setMe(state.users.find((u) => u.USER_ID === b.dataset.user));
  }));
  const r = $('#vd-me').getBoundingClientRect();
  menu.style.left = Math.max(8, r.left) + 'px';
  menu.style.bottom = (window.innerHeight - r.top + 8) + 'px';
  menu.style.top = 'auto';
  menu.hidden = false;
}

// ---------- Événements ----------

$('#vd-nav').onclick = (e) => {
  const b = e.target.closest('button[data-p]');
  if (!b) return;
  state.page = b.dataset.p;
  render();
};
$('#vd-refresh').onclick = () => loadAll();
$('#vd-me').onclick = toggleMenu;
document.addEventListener('click', (e) => {
  if (!e.target.closest('#vd-menu') && !e.target.closest('#vd-me')) $('#vd-menu').hidden = true;
});
$('#vd-overlay').onclick = (e) => { if (e.target === $('#vd-overlay')) closeDialog(); };
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeDialog(); });

document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-act]');
  if (!b) return;
  const act = b.dataset.act;
  if (act === 'close') return closeDialog();
  if (act === 'deposer') return dialogDeposer(state.docs.find((x) => x.DOC_ID === b.dataset.doc) || null);
  if (act === 'modifier') return dialogModifier(state.docs.find((x) => x.DOC_ID === b.dataset.doc));
  if (act === 'demarrer') return dialogDemarrer(state.docs.find((x) => x.DOC_ID === b.dataset.doc));
  if (act === 'decide') return dialogDecide(b.dataset.tache, b.dataset.decision);
  if (act === 'annuler') return dialogAnnuler(b.dataset.wf);
  if (act === 'circuit') return dialogCircuit(b.dataset.wf);
  if (act === 'user') return dialogUser(b.dataset.user);
  if (act === 'voir') return dialogVoir(b.dataset.doc);
  if (act === 'download') return download(b.dataset.doc, b.dataset.ver);
  if (act === 'obsolete') return dialogObsolete(state.docs.find((x) => x.DOC_ID === b.dataset.doc));
});

const main = $('#vd-main');
main.addEventListener('change', (e) => {
  if (e.target.id === 'vd-fstatut') { state.fStatut = e.target.value; pageDocumentsRefresh(); }
  if (e.target.id === 'vd-ftype') { state.fType = e.target.value; pageDocumentsRefresh(); }
});

loadAll();
