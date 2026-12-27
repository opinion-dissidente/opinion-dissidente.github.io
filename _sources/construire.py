#!/usr/bin/env python3
"""Construit le site du journal à partir de _sources/.

  python3 _sources/construire.py                    le site à publier, à la racine du dépôt
  python3 _sources/construire.py --apercu DOSSIER   un aperçu, avec les articles d'exemple et les champs à remplir
"""
import argparse
import html
import re
import shutil
import tomllib
from datetime import date
from pathlib import Path
from urllib.parse import quote

import markdown
from PIL import Image

SOURCES = Path(__file__).resolve().parent
RACINE = SOURCES.parent
RUBRIQUES = {"droit": "Droit", "politique": "Politique", "litterature": "Littérature", "cinema": "Art et cinéma"}
SOBRES = ("droit", "politique")
FONDS = {"bleu-pale": "#d5dcfb", "bleu": "#2b4be0", "papier": "#fbfbf8", "noir": "#111111"}
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
LARGEURS = (800, 1800)
LCEN = "https://www.legifrance.gouv.fr/loda/article_lc/LEGIARTI000049568614/2024-05-23"


# ---------- Lecture des sources

def lire_article(chemin):
    _, entete, corps = chemin.read_text(encoding="utf-8").split("---\n", 2)
    a = dict(ligne.split(": ", 1) for ligne in entete.strip().splitlines())
    for champ in ("titre", "rubrique", "date", "chapo"):
        if not a.get(champ):
            raise SystemExit(f"{chemin.name} : le champ « {champ} » manque.")
    if a["rubrique"] not in RUBRIQUES:
        raise SystemExit(f"{chemin.name} : rubrique inconnue, « {a['rubrique']} ».")
    a["id"] = chemin.stem
    a["jour"] = date.fromisoformat(a["date"])
    a["exemple"] = a.get("exemple") == "oui"
    a["notes"] = {int(n): en_ligne(t) for n, t in re.findall(r"^\[\^(\d+)\]: (.+)$", corps, re.M)}
    corps = re.sub(r"^\[\^\d+\]: .+$", "", corps, flags=re.M)
    a["blocs"] = [b.strip() for b in re.split(r"\n\s*\n", corps) if b.strip()]
    appels = {int(n) for n in re.findall(r"\[\^(\d+)\]", corps)}
    if appels != set(a["notes"]):
        raise SystemExit(f"{chemin.name} : les numéros de notes du texte et de la liste ne correspondent pas.")
    return a


def en_ligne(texte):
    """Markdown d'une seule ligne, sans paragraphe autour."""
    return liens_externes(re.sub(r"^<p>|</p>$", "", markdown.markdown(texte)))


def liens_externes(h):
    return re.sub(r'<a href="(https?:)', r'<a class="lien" target="_blank" rel="noopener" href="\1', h)


def texte_seul(bloc):
    return re.sub(r"<[^>]+>", "", en_ligne(re.sub(r"\[\^\d+\]", "", bloc)))


def jour(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def espaces(h):
    """Espaces insécables de la typographie française, dans le texte seulement."""
    def corriger(m):
        return re.sub(r"([«§]) ", "\\1\u00a0", re.sub(r" ([:;?!»])", "\u00a0\\1", m[0]))
    return re.sub(r">[^<]+", corriger, h)


class Site:
    def __init__(self, sortie, apercu):
        self.sortie, self.apercu = sortie, apercu
        self.reglages = tomllib.loads((SOURCES / "journal.toml").read_text(encoding="utf-8"))
        if not apercu:
            vides = [c for c in ("signature", "email") if not self.reglages[c]]
            if vides:
                raise SystemExit("À remplir dans _sources/journal.toml avant de publier : " + ", ".join(vides))
        tous = [lire_article(c) for c in sorted((SOURCES / "articles").glob("*.md"))]
        self.articles = sorted((a for a in tous if apercu or not a["exemple"]), key=lambda a: a["jour"], reverse=True)
        self.par_id = {a["id"]: a for a in self.articles}
        self.journaux = sorted((j for j in self.reglages.get("journaux", []) if apercu or not j.get("exemple")),
                               key=lambda j: j["mois"], reverse=True)
        self.menu = [("a-propos", "À propos")] + ([("journaux", "Le journal en PDF")] if self.journaux else [])
        self.menu += [("contact", "Contact"), ("mentions-legales", "Mentions légales")]
        self.base = ""
        self.pages = []

    # ---------- Petits morceaux

    def champ(self, cle, libelle):
        """Une valeur des réglages ou, dans l'aperçu, le rappel de ce qui manque."""
        v = self.reglages[cle]
        return html.escape(v) if v else f'<span class="a-remplir">[{libelle}]</span>'

    def email(self):
        v = self.reglages["email"]
        return f'<a class="lien" href="mailto:{html.escape(v)}">{html.escape(v)}</a>' if v else self.champ("email", "adresse e-mail du journal")

    def lien(self, page, texte, classe=""):
        return f'<a{f" class={chr(34)}{classe}{chr(34)}" if classe else ""} href="{self.base}{page}.html">{texte}</a>'

    def url(self, a):
        return f"{self.base}articles/{a['id']}.html"

    def image(self, nom, alt, tailles="100vw", style="", paresse=True):
        """Copie l'image en deux largeurs, pour que le téléphone ne charge que la petite."""
        dossier = self.sortie / "statique" / "images"
        dossier.mkdir(parents=True, exist_ok=True)
        with Image.open(SOURCES / "images" / nom) as im:
            l, h = im.size
            jeux = []
            for largeur in sorted({min(x, l) for x in LARGEURS}):
                fichier = f"{Path(nom).stem}-{largeur}.webp"
                if not (dossier / fichier).exists():
                    im.resize((largeur, round(h * largeur / l)), Image.LANCZOS).save(dossier / fichier, quality=80, method=4)
                jeux.append((f"{self.base}statique/images/{fichier}", largeur))
        jeu = ", ".join(f"{u} {x}w" for u, x in jeux)
        return (f'<img src="{jeux[-1][0]}" srcset="{jeu}" sizes="{tailles}" width="{l}" height="{h}" alt="{html.escape(alt)}"'
                f'{f" style={chr(34)}{style}{chr(34)}" if style else ""}{" loading=" + chr(34) + "lazy" + chr(34) if paresse else ""}>')

    def illustration(self, a, tailles="100vw", paresse=True):
        cadre = f"object-position:{a['cadrage']}" if a.get("cadrage") else ""
        return self.image(a["image"], a.get("alt", ""), tailles, cadre, paresse)

    def gravure(self, a, large=False):
        classe = "gravure" + (" medaillon" if a.get("medaillon") else "") + (" large" if large else "")
        return f'<span class="{classe}">{self.image(a["image"], a.get("alt", ""), "(max-width:600px) 90vw, 460px")}</span>'

    def etiquette(self, a, rubrique=True):
        r = f"<span>{RUBRIQUES[a['rubrique']]}</span>" if rubrique else ""
        return f'<span class="etiquette">{r}<time datetime="{a["date"]}">{jour(a["jour"])}</time></span>'

    # ---------- Cadre commun

    def bouton_menu(self, actif):
        liens = "".join(f'<a href="{self.base}{n}.html"{self.courant(n, actif)}>{t}</a>' for n, t in self.menu)
        return ('<div class="menu"><button type="button" aria-expanded="false" aria-controls="menu">Menu<svg width="11" height="7" viewBox="0 0 11 7" aria-hidden="true">'
                '<path d="M1 1l4.5 4.5L10 1" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>'
                f'<nav id="menu" tabindex="-1" aria-label="Menu">{liens}</nav></div>')

    @staticmethod
    def courant(n, actif):
        return ' aria-current="page"' if n == actif else ""

    def entete(self, actif=""):
        rubs = "".join(f'<a href="{self.base}{n}.html"{self.courant(n, actif)}>{t}</a>' for n, t in RUBRIQUES.items())
        return (f'<header class="tete"><a class="nom" href="{self.base}index.html">L’OPINION DISSIDENTE</a>'
                f'<nav class="rubs" aria-label="Rubriques">{rubs}</nav>{self.bouton_menu(actif)}</header>')

    def pied(self):
        liens = "".join(self.lien(n, t) for n, t in self.menu)
        return (f'<footer class="pied"><div class="cadre"><div class="pied-haut"><div class="pied-nom"><div class="nom">L’OPINION DISSIDENTE</div><p>{self.reglages["description"]}</p></div>'
                f'<nav aria-label="Bas de page">{liens}</nav></div>'
                '<p class="pied-bas">Images du domaine public, Smithsonian Open Access (CC0).</p></div></footer>')

    def ecrire(self, chemin, titre, corps, classe="clair", description="", partage="journal", type_="website"):
        r = self.reglages
        adresse = r["adresse"] + "/" + ("" if chemin == "index" else chemin + ".html")
        d = html.escape(texte_seul(description or r["description"]))
        complet = r["nom"] if chemin == "index" else f"{texte_seul(titre)} | {r['nom']}"
        # Lue par le lecteur d'aperçus de Claude, absente du site publié.
        recherche = ('<meta name="claude:search" content="Aperçu du site d’un journal sur le droit, la politique, la littérature, l’art et le cinéma : accueil, rubriques, articles et pages d’information.">'
                     if self.apercu else "")
        page = f'''<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>{html.escape(complet)}</title>
{recherche}
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{d}">
<link rel="canonical" href="{adresse}">
<meta property="og:site_name" content="{r['nom']}">
<meta property="og:locale" content="fr_FR">
<meta property="og:type" content="{type_}">
<meta property="og:title" content="{html.escape(texte_seul(titre))}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{adresse}">
<meta property="og:image" content="{r['adresse']}/statique/partage/{partage}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{self.base}statique/icone.svg" type="image/svg+xml">
<link rel="preload" href="{self.base}statique/polices/stix-two-text-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{self.base}statique/style.css">
<script src="{self.base}statique/script.js" defer></script>
</head>
<body class="{classe}">
{corps}
</body>
</html>
'''
        page = "\n".join(l for l in espaces(page).splitlines() if l.strip()) + "\n"
        cible = self.sortie / f"{chemin}.html"
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(page, encoding="utf-8")
        if chemin != "404":
            self.pages.append(adresse)

    # ---------- Accueil

    def accueil(self):
        """Tout vient de la date : 3 droit et politique, 2 littérature, 1 art et cinéma, puis 3 autres."""
        par = lambda *r: [a for a in self.articles if a["rubrique"] in r]
        serieux, lettres, art = par(*SOBRES)[:3], par("litterature")[:2], par("cinema")[:1]
        pris = [a["id"] for a in serieux + lettres + art]
        aussi = [a for a in self.articles if a["id"] not in pris][:3]
        rubs = "".join(self.lien(n, t) for n, t in RUBRIQUES.items())
        o = [f'<header class="cadre une-tete"><div class="une-haut"><span data-aujourdhui></span>{self.bouton_menu("")}</div>'
             f'<h1 class="une-nom">L’OPINION DISSIDENTE</h1><nav class="une-rubs" aria-label="Rubriques">{rubs}</nav></header><main class="accueil">']
        if not self.articles:
            o.append('<p class="vide">Le premier article paraîtra bientôt.</p>')
        if serieux:
            o.append(f'<section class="marge" aria-label="Droit et politique"><div class="grille">{"".join(self.colonne(a, i == 0) for i, a in enumerate(serieux))}</div></section>')
        if lettres:
            o.append(f'<section class="tuiles espace" aria-label="Littérature">{"".join(self.tuile(a, "accueil") for a in lettres)}</section>')
        if art and art[0].get("presentation") == "photo":
            a = art[0]
            o.append(f'<section class="grand-art" aria-label="Art et cinéma"><a href="{self.url(a)}">{self.illustration(a)}<span class="grand-art-texte"><span class="grand-art-titre">{a["titre"]}</span>'
                     f'<span class="grand-art-chapo">{self.etiquette(a)}<span>{en_ligne(a["chapo"])}</span></span></span></a></section>')
        elif art:
            o.append(f'<section class="tuiles" aria-label="Art et cinéma">{self.tuile(art[0], "accueil")}</section>')
        if aussi:
            o.append(f'<section class="tuiles" aria-label="À lire aussi">{"".join(self.tuile(a, "aussi") for a in aussi)}</section>')
        if self.journaux:
            j = self.journaux[0]
            o.append(f'<section class="papier cadre">{self.image(j["une"], "Une du journal papier, " + j["titre"].lower(), "340px")}<div><h2>Le même journal, sur papier</h2>'
                     '<p>Chaque numéro réunit les articles du site dans un journal de quatre pages, à lire à l’écran, à imprimer ou à faire passer.</p>'
                     f'<a class="bouton" href="{self.base}journaux/{j["fichier"]}">Ouvrir le {j["titre"].lower()}</a>{self.lien("journaux", "Tous les numéros à télécharger", "souligne")}</div></section>')
        self.ecrire("index", self.reglages["nom"], "".join(o) + f"</main>{self.pied()}")

    def colonne(self, a, premier=False, texte=None):
        u = self.url(a)
        im = f'<a href="{u}" tabindex="-1">{self.illustration(a, "(max-width:760px) 100vw, 800px", False)}</a>' if premier and a.get("image") else ""
        if texte is None:
            texte = en_ligne(a["chapo"]) if premier else self.extrait(a)
        return (f'<article class="colonne{" premiere" if premier else ""}">{im}{self.etiquette(a)}'
                f'<h2><a href="{u}">{a["titre"]}</a></h2><p>{texte}</p></article>')

    @staticmethod
    def extrait(a, mots=110):
        t = " ".join(texte_seul(b) for b in a["blocs"][:2] if not b.startswith(("#", ">", "["))).split()
        return " ".join(t[:mots]) + (" […]" if len(t) > mots else "")

    def tuile(self, a, genre, rubrique=True):
        """genre : accueil, aussi, rubrique, rubrique grande ou suite"""
        chapo = "" if genre in ("aussi", "suite") else f'<span class="tuile-chapo">{en_ligne(a["chapo"])}</span>'
        texte = f'<span class="tuile-texte">{self.etiquette(a, rubrique)}<span class="tuile-titre">{a["titre"]}</span>{chapo}</span>'
        if a.get("presentation") == "photo":
            return f'<a class="tuile photo {genre}" href="{self.url(a)}">{self.illustration(a)}{texte}</a>'
        if a.get("presentation") == "gravure":
            return f'<a class="tuile dessin {genre} fond-{a.get("fond", "bleu-pale")}" href="{self.url(a)}">{self.gravure(a)}{texte}</a>'
        return f'<a class="tuile sans-image {genre} fond-bleu-pale" href="{self.url(a)}"><span class="tuile-texte">{self.etiquette(a, rubrique)}<span class="tuile-titre">{a["titre"]}</span><span class="tuile-chapo">{en_ligne(a["chapo"])}</span></span></a>'

    # ---------- Rubriques

    def rubrique(self, r):
        xs = [a for a in self.articles if a["rubrique"] == r]
        vide = "" if xs else '<p class="vide">Le premier article de cette rubrique paraîtra bientôt.</p>'
        titre = RUBRIQUES[r]
        if r in SOBRES:
            lignes = "".join(
                f'<article class="ligne"><time datetime="{a["date"]}">{jour(a["jour"])}</time><div><h2><a href="{self.url(a)}">{a["titre"]}</a></h2><p>{en_ligne(a["chapo"])}</p></div>'
                + (f'<a class="ligne-image" href="{self.url(a)}" tabindex="-1">{self.illustration(a, "(max-width:760px) 100vw, 420px")}</a>' if a.get("image") else "") + "</article>" for a in xs)
            corps = f'<main class="filet"><div class="cadre page"><h1 class="titre-page">{titre}</h1>{lignes}{vide}</div></main>'
        else:
            tuiles = "".join(self.tuile(a, "rubrique grande" if i == 0 else "rubrique", False) for i, a in enumerate(xs))
            corps = f'<main><h1 class="titre-visuel">{titre}</h1><div class="tuiles">{tuiles}</div>{vide}</main>'
        self.ecrire(r, titre, self.entete(r) + corps + self.pied(), "clair" if r in SOBRES else "sombre", f"{titre} : tous les articles, du plus récent au plus ancien.")

    # ---------- Articles

    def bloc(self, a, b):
        if b.startswith(">>> "):
            return f'<p class="citation">{en_ligne(b[4:])}</p>'
        h = liens_externes(markdown.markdown(re.sub(r"\[\^(\d+)\]", r"⟦\1⟧", b)))
        ns = [int(n) for n in re.findall(r"⟦(\d+)⟧", h)]
        if not ns:
            return h
        h = re.sub(r"⟦(\d+)⟧", r'<a class="appel" href="#note-\1" data-note="\1" aria-label="Note \1">\1</a>', h)
        notes = "".join(f'<div class="note" id="marge-{n}" role="note" hidden><b>{n}.</b> {a["notes"][n]}</div>' for n in ns)
        return f'<div class="avec-notes">{h}{notes}</div>'

    def signature(self, a):
        n = max(1, round(sum(len(texte_seul(b).split()) for b in a["blocs"] if not b.startswith(("[film", ">>>"))) / 180))
        return (f'Par {self.champ("signature", "votre signature")}, le <time datetime="{a["date"]}">{jour(a["jour"])}</time>, '
                f'lecture : {n}\u00a0minute{"s" if n > 1 else ""}')

    def fin(self, a):
        o = []
        if a["notes"]:
            o.append('<section><h2>Notes et sources</h2><ol class="notes">' + "".join(f'<li id="note-{n}" value="{n}">{t}</li>' for n, t in sorted(a["notes"].items())) + "</ol></section>")
        u = f"{self.reglages['adresse']}/articles/{a['id']}.html"
        t = texte_seul(a["titre"])
        o.append('<section class="partage"><h2>Partager cet article</h2><div>'
                 f'<button type="button" data-copier="{u}">Copier le lien</button>'
                 f'<a href="https://wa.me/?text={quote(t + " " + u)}" target="_blank" rel="noopener">WhatsApp</a>'
                 f'<a href="https://www.linkedin.com/sharing/share-offsite/?url={quote(u, safe="")}" target="_blank" rel="noopener">LinkedIn</a>'
                 f'<a href="mailto:?subject={quote(t)}&amp;body={quote(u)}">E-mail</a></div><p role="status"></p></section>')
        o.append(f'<p class="reagir">Pour réagir à cet article, écrivez à {self.email()}.</p>')
        return f'<div class="fin">{"".join(o)}</div>'

    def article(self, a):
        corps = self.article_sobre(a) if a["rubrique"] in SOBRES else self.article_visuel(a)
        self.ecrire(f"articles/{a['id']}", a["titre"], self.entete(a["rubrique"]) + corps + self.pied(),
                    "clair" if a["rubrique"] in SOBRES else "sombre", a["chapo"], a["id"] if a.get("image") else "journal", "article")

    def article_sobre(self, a):
        im = f'<figure class="figure">{self.illustration(a, "(max-width:860px) 100vw, 860px", False)}<figcaption>{en_ligne(a.get("credit", ""))}</figcaption></figure>' if a.get("image") else ""
        autres = [next((b for b in self.articles if b["rubrique"] == r), None) for r in RUBRIQUES if r != a["rubrique"]]
        suite = "".join(self.colonne(b, texte=texte_seul(b["blocs"][0]) if b["rubrique"] == "politique" else en_ligne(b["chapo"])) for b in autres if b)
        suite = f'<div class="suite-sobre"><div class="grille">{suite}</div></div>' if suite else ""
        return (f'<main class="filet"><article class="cadre page-article"><header class="article-tete">{self.lien(a["rubrique"], RUBRIQUES[a["rubrique"]], "rubrique")}<h1>{a["titre"]}</h1>'
                f'<p class="chapo">{en_ligne(a["chapo"])}</p><div class="signature">{self.signature(a)}</div></header>{im}'
                f'<div class="texte lettrine">{"".join(self.bloc(a, b) for b in a["blocs"])}{self.fin(a)}</div></article>{suite}</main>')

    def article_visuel(self, a):
        rub = self.lien(a["rubrique"], RUBRIQUES[a["rubrique"]], "rubrique")
        titre = f'{rub}<h1>{a["titre"]}</h1>'
        genre = a.get("presentation")
        film = any(b.startswith("[film ") for b in a["blocs"])
        if genre == "photo":
            tete = f'<div class="ouverture-photo">{self.illustration(a, paresse=False)}<div><div>{titre}</div></div></div>'
        elif genre == "gravure":
            tete = f'<div class="ouverture-dessin fond-{a.get("fond", "bleu-pale")}"><div class="cadre-libre"><div>{titre}</div>{self.gravure(a)}</div></div>'
        else:
            tete = f'<div class="ouverture-texte">{titre}</div>'
        credit = f'<p class="credit">{en_ligne(a["credit"])}</p>' if a.get("credit") and not film else ""
        o, texte = [], []

        def vider(fin=""):
            if texte or fin:
                lettrine = " lettrine" if not o else ""
                o.append(f'<div class="bande-texte"><div class="texte{lettrine}">{"".join(texte)}{fin}</div></div>')
                texte.clear()
        for b in a["blocs"]:
            if b.startswith("[film "):
                vider()
                o.append(self.film(a, b))
            elif b.startswith(">>> "):
                vider()
                o.append(f'<div class="bande-citation">{self.bloc(a, b)}</div>')
            else:
                texte.append(self.bloc(a, b))
        vider(self.fin(a))
        # Renvois : deux articles en photo, les plus récents. Art et cinéma renvoie vers la littérature.
        rubs = ("litterature",) if a["rubrique"] == "cinema" else ("litterature", "cinema")
        autres = [b for b in self.articles if b["id"] != a["id"] and b["rubrique"] in rubs]
        autres.sort(key=lambda b: b.get("presentation") != "photo")
        suite = "".join(self.tuile(b, "suite") for b in autres[:2])
        return (f'<main><article>{tete}<div class="presentation {genre or ""}"><p class="chapo">{en_ligne(a["chapo"])}</p><p class="signature">{self.signature(a)}</p>{credit}</div>'
                f'{"".join(o)}</article>{f"<div class={chr(34)}tuiles{chr(34)}>{suite}</div>" if suite else ""}</main>')

    def film(self, a, b):
        """[film image.jpg | nombre d'images | titre | texte] : une suite d'images à faire défiler."""
        nom, n, titre, texte = (x.strip() for x in b[6:-1].split("|"))
        (self.sortie / "statique" / "images").mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCES / "images" / nom, self.sortie / "statique" / "images" / nom)
        with Image.open(SOURCES / "images" / nom) as im:
            l, h = im.size
        n = int(n)
        return (f'<div class="bande-film" data-film="{n}"><div class="film-jeu"><div class="film" role="img" aria-label="{html.escape(a.get("alt", titre))}" '
                f'style="aspect-ratio:{l // n}/{h};background-image:url({self.base}statique/images/{nom});background-size:{n * 100}% 100%"></div>'
                f'<div class="film-reglages"><button type="button">Lancer la séquence</button><label><span>Image 1 sur {n}</span><input type="range" min="1" max="{n}" value="1"></label></div></div>'
                f'<div class="film-texte"><h2>{titre}</h2><p>{en_ligne(texte)}</p><p class="credit">{en_ligne(a.get("credit", ""))}</p></div></div>')

    # ---------- Journaux et pages du menu

    def liste_journaux(self):
        o = []
        for j in self.journaux:
            an, m = j["mois"].split("-")
            titres = "".join(f'<li><a href="{self.url(self.par_id[i])}">{self.par_id[i]["titre"]}</a></li>' for i in j["articles"] if i in self.par_id)
            pdf = RACINE / "journaux" / j["fichier"]
            u = f"{self.base}journaux/{j['fichier']}"
            poids = f"PDF, {pdf.stat().st_size / 1e6:.1f} Mo".replace(".", ",")
            o.append(f'<article class="numero"><div>{self.image(j["une"], "Une du journal, " + j["titre"].lower(), "260px")}</div><div><time datetime="{j["mois"]}">{MOIS[int(m) - 1].capitalize()} {an}</time><h2>{j["titre"]}</h2><ul>{titres}</ul>'
                     f'<div class="actions"><a class="bouton" href="{u}" download>Télécharger</a><a class="souligne" href="{u}">Lire en ligne</a><span>{poids}</span></div></div></article>')
        self.ecrire("journaux", "Le journal en PDF", self.entete("journaux") + f'<main class="filet"><div class="cadre page"><h1 class="titre-page">Le journal en PDF</h1><p class="sous-titre">Du plus récent au plus ancien.</p>{"".join(o)}</div></main>' + self.pied(),
                    description="Tous les numéros du journal à télécharger.")

    def page_simple(self, nom, titre, intro, corps):
        intro = f'<p class="chapo">{intro}</p>' if intro else ""
        self.ecrire(nom, titre, self.entete(nom) + f'<main class="filet"><div class="cadre page"><h1 class="titre-page">{titre}</h1>{intro}<div class="texte simple">{corps}</div></div></main>' + self.pied(), description=texte_seul(intro))

    def pages_menu(self):
        p = lambda *x: "".join(f"<p>{t}</p>" for t in x)
        ext = lambda t, u: f'<a class="lien" target="_blank" rel="noopener" href="{u}">{t}</a>'
        contact = self.lien("contact", "page Contact", "lien")
        papier = self.lien("journaux", "un journal de quatre pages", "lien") if self.journaux else "un journal de quatre pages"
        self.page_simple("a-propos", "À propos", "Un journal personnel sur le droit, la politique, la littérature, l’art et le cinéma.",
            "<h2>Pourquoi ce nom</h2>" + p(
                "Dans certaines cours, un juge en désaccord avec la décision peut écrire pourquoi. Ce texte s’appelle une opinion dissidente. Il ne change pas le résultat, mais il oblige à donner ses raisons.",
                "C’est la règle de ce journal : on peut y être en désaccord avec tout le monde, à condition d’argumenter.")
            + ("<h2>Qui écrit</h2>" + p(self.champ("presentation", "Deux ou trois phrases sur toi : ce que tu étudies ou fais, ce qui t’a donné envie d’écrire.")) if self.apercu or self.reglages["presentation"] else "")
            + "<h2>Comment il paraît</h2>" + p(
                f"Un article paraît chaque semaine sur le site. Quand il y en a assez, ils sont réunis dans {papier}, à lire à l’écran ou à imprimer.",
                "Le journal est gratuit. Il n’affiche pas de publicité et ne suit pas ses lecteurs.")
            + "<h2>Réagir</h2>" + p(f"Il n’y a pas de commentaires sous les articles. Pour réagir, passez par la {contact}."))
        self.page_simple("contact", "Contact", "Une erreur à signaler, une question, une proposition : écrivez.",
            f'<p class="adresse">{self.email()}</p>' + p(f"Votre message et votre adresse servent seulement à vous répondre. Le détail est dans les {self.lien('mentions-legales', 'mentions légales', 'lien')}."))
        self.page_simple("mentions-legales", "Mentions légales", "",
            "<h2>Éditeur</h2>" + p(
                f"Ce site est édité à titre non professionnel par une personne physique, sous la signature {self.champ('signature', 'pseudonyme')}. Elle a choisi de rester anonyme, comme le permet {ext('l’article 1-1, II, de la loi du 21 juin 2004', LCEN)} pour la confiance dans l’économie numérique : seules les coordonnées de l’hébergeur sont publiées.",
                f"Pour écrire au journal : {self.email()}.")
            + "<h2>Hébergeur</h2>" + p("GitHub, Inc.<br>88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis<br>+1 877 448 4820")
            + "<h2>Droit de réponse</h2>" + p("Toute personne nommée ou désignée sur ce site peut demander la publication d’une réponse, gratuitement, dans les trois mois qui suivent la mise en ligne du texte. L’éditeur étant anonyme, la demande est adressée à l’hébergeur, qui la transmet sans délai.")
            + "<h2>Textes et images</h2>" + p(
                "Les articles appartiennent à leurs auteurs. Vous pouvez en citer de courts extraits en indiquant l’auteur, le titre et le lien. Pour toute autre reprise, demandez l’autorisation.",
                "Les images viennent de Smithsonian Open Access et sont dans le domaine public (CC0). Leur légende figure dans chaque article.")
            + "<h2>Données personnelles</h2>" + p(
                f"Si vous écrivez au journal, l’éditeur reçoit votre adresse e-mail et votre message. Ils servent à vous répondre, ce qui est son intérêt légitime, et sont effacés au plus tard un an après le dernier échange.",
                f"Quand vous visitez le site, l’hébergeur enregistre votre adresse IP pour des raisons de sécurité, y compris aux États-Unis. L’éditeur n’y a pas accès. Le détail est dans {ext('la déclaration de confidentialité de GitHub', 'https://docs.github.com/fr/site-policy/privacy-policies/github-general-privacy-statement')}.",
                f"Vous pouvez demander l’accès à vos données, leur rectification, leur effacement ou la limitation de leur utilisation, et vous opposer à leur utilisation, en écrivant à {self.email()}. Vous pouvez aussi adresser une réclamation à la CNIL, sur {ext('cnil.fr', 'https://www.cnil.fr/')}.")
            + "<h2>Cookies</h2>" + p("Ce site n’affiche pas de publicité et ne dépose aucun cookie.")
            + p(f"Dernière mise à jour : {jour(date.fromisoformat(self.reglages['mentions_mises_a_jour']))}."))
        self.base = "/"
        self.ecrire("404", "Page introuvable", self.entete() + f'<main class="filet"><div class="cadre page"><h1 class="titre-page">Page introuvable</h1><p class="chapo">Cette adresse ne mène à aucun article. {self.lien("index", "Revenir à l’accueil", "lien")}</p></div></main>' + self.pied())
        self.base = ""

    # ---------- Images de partage, fichiers annexes

    def partage(self, a):
        """L'image montrée quand le lien d'un article est envoyé : 1200 × 630."""
        dossier = self.sortie / "statique" / "partage"
        dossier.mkdir(parents=True, exist_ok=True)
        with Image.open(SOURCES / "images" / a["image"]) as im:
            im = im.convert("RGBA")
            if a.get("presentation") == "gravure":
                fond = Image.new("RGB", (1200, 630), "#ffffff" if a.get("medaillon") else FONDS[a.get("fond", "bleu-pale")])
                im.thumbnail((1080, 570), Image.LANCZOS)
                fond.paste(im, ((1200 - im.width) // 2, (630 - im.height) // 2), im)
            else:
                e = max(1200 / im.width, 630 / im.height)
                im = im.resize((round(im.width * e), round(im.height * e)), Image.LANCZOS)
                x, y = (float(v.rstrip("%")) / 100 for v in a.get("cadrage", "50% 50%").split())
                g, h = round((im.width - 1200) * x), round((im.height - 630) * y)
                fond = im.crop((g, h, g + 1200, h + 630)).convert("RGB")
            fond.save(dossier / f"{a['id']}.jpg", quality=84)

    def construire(self):
        # On repart de zéro pour qu'un article retiré disparaisse aussi du site.
        for ancien in ("articles", "statique/images", "statique/partage"):
            shutil.rmtree(self.sortie / ancien, ignore_errors=True)
        for ancien in self.sortie.glob("*.html"):
            ancien.unlink()
        shutil.copytree(SOURCES / "statique", self.sortie / "statique", dirs_exist_ok=True)
        (self.sortie / "statique" / "partage").mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCES / "images" / "partage-journal.jpg", self.sortie / "statique" / "partage" / "journal.jpg")
        self.accueil()
        for r in RUBRIQUES:
            self.rubrique(r)
        if self.journaux:
            self.liste_journaux()
        self.pages_menu()
        self.base = "../"
        for a in self.articles:
            self.article(a)
            if a.get("image"):
                self.partage(a)
        (self.sortie / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{u}</loc></url>\n" for u in self.pages) + "</urlset>\n", encoding="utf-8")
        (self.sortie / "robots.txt").write_text(f"User-agent: *\nDisallow: /_sources/\nSitemap: {self.reglages['adresse']}/sitemap.xml\n", encoding="utf-8")
        (self.sortie / ".nojekyll").touch()
        print(f"{len(self.articles)} articles, {len(self.journaux)} journaux, dans {self.sortie}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apercu", metavar="DOSSIER", type=Path)
    dossier = ap.parse_args().apercu
    if dossier:
        dossier.mkdir(parents=True, exist_ok=True)
    Site(dossier or RACINE, bool(dossier)).construire()
