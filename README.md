# L’opinion dissidente

Le site du journal : droit, politique, littérature, art et cinéma.
Adresse : https://opinion-dissidente.github.io

## Comment c’est rangé

- `_sources/articles/` : un fichier par article.
- `_sources/images/` : les images d’origine.
- `_sources/journal.toml` : sous-titre, signature, adresse e-mail, liste des journaux en PDF.
- `_sources/a-propos.md` : le texte de la page À propos.
- `_sources/statique/` : l’apparence du site et ses polices.
- `journaux/` : les PDF à télécharger.

Tout le reste est fabriqué par `_sources/construire.py` : ne pas le modifier à la main, les changements seraient effacés.

## Publier un article

1. Créer `_sources/articles/titre-de-l-article.md`. Le nom du fichier devient l’adresse de la page.
2. L’écrire ainsi :

       ---
       titre: Le titre
       rubrique: droit
       date: 2027-01-03
       chapo: Une ou deux phrases sous le titre.
       ---

       Premier paragraphe, avec une note.[^1]

       ## Un intertitre

       Deuxième paragraphe, avec un mot en *italique*.

       [^1]: La source. [Lire le texte](https://exemple.fr)

3. Construire le site, puis envoyer le tout sur la branche `main` :

       pip install markdown pillow
       python3 _sources/construire.py

Ce dépôt est public : un brouillon déposé ici est visible de tous.

### Champs facultatifs

| Champ | Rôle |
| --- | --- |
| `image`, `alt`, `credit`, `source` | fichier de `_sources/images/`, description, légende, provenance et licence ; `credit` et `source` sont obligatoires dès qu’il y a une image |
| `presentation` | littérature, art et cinéma : `photo` (texte sur l’image) ou `gravure` (dessin sur fond de couleur) |
| `fond` | couleur derrière une gravure : `bleu-pale`, `bleu` ou `papier` |
| `cadrage` | partie de la photo à garder, par exemple `50% 30%` |
| `exemple: oui` | l’article reste dans l’aperçu et n’est jamais publié |

Dans le texte, une ligne qui commence par `>>> ` met une phrase en avant.

## Voir un aperçu sans publier

    python3 _sources/construire.py --apercu /tmp/apercu

## Licences

Images : la source et la licence de chacune sont indiquées sous l’image. Polices : SIL Open Font License, textes joints dans `_sources/statique/polices/`.
