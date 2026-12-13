# Patrimoine

Application de bureau en français pour suivre un patrimoine individuel ou familial sur **Pop!_OS 22.04 LTS x86_64**. Elle fonctionne hors ligne et enregistre les données sur cet ordinateur.

## Installation

[Télécharger le paquet .deb](https://raw.githubusercontent.com/j-pirate/patrimoine/paquets/v0.1.0/patrimoine_0.1.0_all.deb) · [Notes de version](https://github.com/j-pirate/patrimoine/releases/tag/v0.1.0) · [SHA256SUMS](https://raw.githubusercontent.com/j-pirate/patrimoine/paquets/v0.1.0/SHA256SUMS)

Ouvrez le fichier avec l’installateur de Pop!_OS ou exécutez cette commande depuis le dossier du téléchargement.

```sh
sudo apt install ./patrimoine_0.1.0_all.deb
```

Le suffixe `all` désigne un paquet indépendant de l’architecture. APT installe les bibliothèques adaptées à votre machine. Si vous avez aussi téléchargé `SHA256SUMS`, vérifiez le paquet avec `sha256sum -c SHA256SUMS` avant l’installation.

Ouvrez **Patrimoine** depuis le menu des applications ou lancez `patrimoine` sans sudo. Si APT ne trouve pas les dépendances, vérifiez que le dépôt Ubuntu *universe* est actif, puis lancez `sudo apt update` et réessayez.

## Premiers pas

1. Dans **Accueil**, créez un profil par personne. Le premier rectangle permet de changer de profil ou de groupe. L’application rouvre toujours l’accueil avec la dernière sélection.
2. Dans **Devises**, ajoutez les devises voulues. Le dollar américain est déjà disponible.
3. Sélectionnez un profil individuel, puis **Ajouter un actif**. Chaque validation enregistre immédiatement la fiche.
4. Cliquez sur un diagramme pour afficher les actifs correspondants. Dans **Actifs**, recherchez, filtrez, modifiez au crayon ou supprimez à la corbeille après confirmation.

**Découvrir un exemple** ouvre des données fictives en mémoire, accessibles aussi par **?**. Quitter l’exemple efface ses modifications et retrouve les données personnelles.

![Accueil d’un groupe fictif avec deux devises et trois catégories](docs/accueil.png)

## Fiches d’actifs

| Catégorie | Champs | Valeur retenue |
| --- | --- | --- |
| Métaux / Cryptomonnaies | Nom, poids ou quantité en g, kg ou unités, date d’achat, prix total et devise | Prix payé pour toute la quantité |
| Numéraire | Devise, date et montant | Montant saisi |
| Immobilier | Nom, pays, types et nombres de biens, date d’achat, prix total et devise | Prix global du lot |

**Immobilier.** Choisissez un type ou saisissez son nom. Utilisez **Ajouter un type** pour inscrire, par exemple, 4 garages et 3 appartements sur une seule fiche. Un prix de 90 000 € ajoute exactement 90 000 € au patrimoine.

![Une seule fiche immobilière avec les deux types de biens](docs/immobilier.png)

**Numéraire.** Chaque fiche s’ajoute au total. Pour mettre à jour un solde, modifiez la fiche existante afin d’éviter de compter deux fois le même argent.

Les dates suivent le format jour/mois/année. Les nombres acceptent une virgule ou un point, jusqu’à 15 chiffres entiers et 12 décimales. Les prix et montants peuvent être nuls. Les quantités et taux doivent être strictement positifs.

## Profils et groupes

Dans **Profils et groupes**, créez un groupe nommé, cochez au moins deux profils, puis cliquez sur **Voir**. La vue additionne les actifs des membres et indique leur propriétaire. Pour modifier un actif, sélectionnez son profil individuel.

Un membre peut appartenir à plusieurs groupes. Modifier ou supprimer le groupe conserve tous les profils et leurs fiches. Pour un bien commun, saisissez uniquement la part de chaque personne ou inscrivez le bien une fois chez un seul membre.

Un profil peut être supprimé lorsqu’il ne possède plus d’actif et n’appartient plus à aucun groupe. Retirez-le d’abord des groupes concernés. Si un groupe tombe à moins de deux membres, supprimez ce groupe.

## Devises et calculs

- Ajoutez un code de trois lettres, un nom, un symbole facultatif et la valeur d’une unité en USD. Le bouton **+** du formulaire d’actif permet aussi de créer une devise.
- Les devises et taux sont communs à tous les profils. Le crayon permet de corriger un taux. Le code est fixe. Seule une devise inutilisée, autre que l’USD, peut être supprimée.
- Le total en dollars est la somme des montants de chaque devise multipliés par son taux. Le taux de l’USD vaut 1. Si un taux nécessaire manque, les montants d’origine restent visibles et les conversions attendent votre saisie.
- Les taux sont manuels et s’appliquent à toutes les dates. Les biens restent évalués au prix d’achat. Cette version ne récupère aucun cours de marché.
- Chaque catégorie renseignée a un diagramme. La surface du disque est proportionnelle à sa part du total affiché. L’arc représente le pourcentage. Les petits diagrammes portent leur légende en dessous.
- Les calculs utilisent des décimaux. Seul l’affichage arrondit les conversions au centime et les parts au dixième de point. Les parts arrondies peuvent donc s’écarter légèrement de 100 %.

Dans l’exemple fictif, 105 000 € au taux de 1,10 USD par euro et 64 500 $ donnent 180 000 $. L’immobilier représente 99 000 $, soit 55 %.

## Données et sauvegardes

La base SQLite se trouve dans `~/.local/share/patrimoine/patrimoine.sqlite3`, ou sous `$XDG_DATA_HOME/patrimoine/` si cette variable est définie. **? → Aide et sauvegarde** indique le chemin exact.

**Confidentialité.** La base et ses copies ne sont pas chiffrées. Les profils partagent le même compte Linux et n’ont pas de mot de passe distinct. Le bouton œil masque les montants sur l’accueil et la liste. Les formulaires de modification affichent les valeurs. Conservez les sauvegardes dans un emplacement protégé.

- **Sauvegarder** — cliquez sur **? → Sauvegarder la base** et choisissez un nouveau fichier. La copie inclut les profils, les groupes, les actifs et les devises.
- **Restaurer** — fermez toutes les fenêtres de Patrimoine, renommez le fichier actuel pour le conserver, puis copiez la sauvegarde à sa place sous le nom `patrimoine.sqlite3`. Relancez l’application et vérifiez les totaux.
- **Mettre à jour** — sauvegardez la base, fermez Patrimoine et installez le nouveau paquet avec APT.
- **Désinstaller** — `sudo apt remove patrimoine` conserve vos données personnelles.

## Raccourcis

| Touches | Action |
| --- | --- |
| Ctrl+1 à Ctrl+4 | Accueil, Actifs, Profils et groupes, Devises |
| Ctrl+N | Ajouter un actif depuis Accueil ou Actifs |
| Ctrl+H | Afficher ou masquer les montants |
| F1 | Aide, sauvegarde et exemple |
| Échap | Annuler le formulaire ouvert |

## Développement

Après extraction des [sources](https://github.com/j-pirate/patrimoine), exécutez ces commandes à la racine du projet. Utilisez le Python du système pour charger les modules fournis par APT.

```sh
sudo apt install python3 python3-pyqt5 python3-pyqt5.qtsvg qttranslations5-l10n fonts-open-sans dpkg
/usr/bin/python3 -m patrimoine
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 tools/build_deb.py
```

Les tests utilisent une base temporaire et le mode Qt hors écran. La construction produit le paquet et `SHA256SUMS` dans `dist/`. Le code source et le paquet installé utilisent la même base. Pour un essai isolé, lancez `XDG_DATA_HOME="$(mktemp -d)" /usr/bin/python3 -m patrimoine`.

| Emplacement | Rôle |
| --- | --- |
| `patrimoine/ledger.py` | Schéma SQLite, validations, calculs et sauvegarde |
| `patrimoine/window.py`, `forms.py` | Pages, navigation et saisie |
| `patrimoine/widgets.py`, `art.py` | Composants Qt, diagrammes, icônes et paysage |
| `patrimoine/example.py` | Données fictives en mémoire |
| `tests/`, `packaging/`, `tools/` | Tests, intégration Linux et construction du paquet |

Licence [GNU GPL version 3](LICENSE).
