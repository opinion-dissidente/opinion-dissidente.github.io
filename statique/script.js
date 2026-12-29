// Date du jour, en haut de l'accueil
const jour = document.querySelector('[data-aujourdhui]');
if (jour) {
  const t = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).replace(' 1 ', ' 1er ');
  jour.textContent = t.charAt(0).toUpperCase() + t.slice(1);
}

// Menu en haut à droite
const menu = document.querySelector('.menu');
if (menu) {
  const bouton = menu.querySelector('button');
  const ouvrir = (oui) => {
    bouton.setAttribute('aria-expanded', oui);
    bouton.querySelector('span').textContent = oui ? 'Fermer' : 'Menu';
  };
  bouton.addEventListener('click', () => ouvrir(bouton.getAttribute('aria-expanded') !== 'true'));
  document.addEventListener('click', (e) => { if (!menu.contains(e.target)) ouvrir(false); });
  menu.addEventListener('focusout', (e) => { if (e.relatedTarget && !menu.contains(e.relatedTarget)) ouvrir(false); });
  menu.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { ouvrir(false); bouton.focus(); }
  });
}

// Notes : une seule ouverte à la fois, à côté du texte
const appels = document.querySelectorAll('.appel');
for (const appel of appels) {
  const note = document.getElementById('marge-' + appel.dataset.note);
  appel.setAttribute('role', 'button');
  appel.setAttribute('aria-expanded', 'false');
  appel.setAttribute('aria-controls', note.id);
  const basculer = (e) => {
    e.preventDefault();
    const montrer = note.hidden;
    document.querySelectorAll('.note').forEach((n) => { n.hidden = true; });
    appels.forEach((a) => a.setAttribute('aria-expanded', 'false'));
    note.hidden = !montrer;
    appel.setAttribute('aria-expanded', montrer);
  };
  appel.addEventListener('click', basculer);
  appel.addEventListener('keydown', (e) => { if (e.key === ' ') basculer(e); });
}

// Copier le lien d'un article
for (const bouton of document.querySelectorAll('[data-copier]')) {
  bouton.addEventListener('click', async () => {
    const message = bouton.closest('.partage').querySelector('[role=status]');
    try {
      await navigator.clipboard.writeText(bouton.dataset.copier);
      message.textContent = 'Lien copié.';
    } catch {
      message.textContent = 'Lien à copier : ' + bouton.dataset.copier;
    }
  });
}

// Suites d'images à faire défiler
for (const bande of document.querySelectorAll('[data-film]')) {
  const total = Number(bande.dataset.film);
  const film = bande.querySelector('.film');
  const bouton = bande.querySelector('button');
  const reglette = bande.querySelector('input');
  const compteur = bande.querySelector('label span');
  let minuteur = null;
  const montrer = (n) => {
    film.style.backgroundPosition = (n - 1) * 100 / (total - 1) + '% 0';
    reglette.value = n;
    compteur.textContent = `Image ${n} sur ${total}`;
  };
  const arreter = () => {
    clearInterval(minuteur);
    minuteur = null;
    bouton.textContent = 'Lancer la séquence';
  };
  bouton.addEventListener('click', () => {
    if (minuteur) return arreter();
    bouton.textContent = 'Arrêter';
    minuteur = setInterval(() => montrer(Number(reglette.value) % total + 1), 170);
  });
  reglette.addEventListener('input', () => { arreter(); montrer(Number(reglette.value)); });
  montrer(Math.ceil(total / 2) + 1);
}
