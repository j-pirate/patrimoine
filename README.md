# Patrimoine

Application de bureau en français pour suivre un patrimoine individuel ou familial sur **Pop!_OS 22.04 LTS x86_64**. Elle fonctionne hors ligne et enregistre les données sur cet ordinateur.

## Installation de la 0.1.4 du 15 décembre 2026

[Télécharger le paquet .deb](https://raw.githubusercontent.com/j-pirate/patrimoine/paquets/v0.1.4/patrimoine_0.1.4_all.deb) · [Notes de version](https://github.com/j-pirate/patrimoine/releases/tag/v0.1.4) · [SHA256SUMS](https://raw.githubusercontent.com/j-pirate/patrimoine/paquets/v0.1.4/SHA256SUMS)

Avant la mise à jour, sauvegardez vos données avec **? → Sauvegarder la base** dans la 0.1.3 ou une version antérieure, puis fermez toutes les fenêtres de Patrimoine. La 0.1.4 conserve le format de la base de la 0.1.3 et retrouve vos données au lancement.

Si vous venez d’une version antérieure à la 0.1.3, la première ouverture recalcule les numéros dans l’ordre des dates. Pour les anciennes opérations d’un même jour, les entrées précèdent les sorties car ces versions ne mémorisaient pas l’ordre commun de saisie.

Ouvrez le fichier avec l’installateur de Pop!_OS ou exécutez cette commande depuis le dossier du téléchargement.

```sh
sudo apt install ./patrimoine_0.1.4_all.deb
```

Le suffixe `all` désigne un paquet indépendant de l’architecture. APT installe les bibliothèques adaptées à votre machine. Si vous avez aussi téléchargé `SHA256SUMS`, vérifiez le paquet avec `sha256sum -c SHA256SUMS` avant l’installation.

Ouvrez **Patrimoine** depuis le menu des applications ou lancez `patrimoine` sans sudo. Si APT ne trouve pas les dépendances, vérifiez que le dépôt Ubuntu *universe* est actif, puis lancez `sudo apt update` et réessayez.

## Premiers pas

1. Dans **Accueil**, créez un profil par personne. Ouvrez le sélecteur pour changer de profil ou de groupe. La [ligne survolée](docs/profils.png) passe en vert clair. L’application rouvre toujours l’accueil avec la dernière sélection.
2. Dans **Devises**, ajoutez les devises voulues. Le dollar américain est déjà disponible.
3. Sélectionnez un profil individuel, puis **Ajouter un actif**. Les [exemples en gris](docs/exemples.png) disparaissent dès la saisie. Chaque validation enregistre immédiatement la fiche.
4. Cliquez sur un diagramme pour afficher les actifs correspondants. Dans **Entrées et Sorties**, utilisez le crayon pour corriger une opération et la corbeille pour la supprimer après confirmation.

**Découvrir un exemple** ouvre des données fictives en mémoire, accessibles aussi par **?**. Sélectionnez Alice Martin pour essayer les sorties. Quitter l’exemple efface les essais et réaffiche vos données.

![Accueil d’un groupe fictif avec deux devises et trois catégories](docs/accueil.png)

## Entrées et Sorties

Chaque profil a **une suite chronologique unique** pour les entrées et les sorties, toutes catégories confondues. La plus ancienne opération porte le n° 1. Les nouvelles opérations du même jour sont départagées par ordre de saisie.

Si A du 03/02/2026 est seule, elle porte le n° 1. En ajoutant B du 02/02/2026, B prend le n° 1 et A passe au n° 2. Une suppression ou une correction de date recalcule aussi les numéros. Les liens entre les opérations utilisent des identifiants internes stables.

Le journal s’ouvre en **Date croissante**. Le tri inverse et les filtres conservent les numéros. La recherche `n° 2` retrouve l’opération n° 2 et `origine n° 2` les sorties qui utilisent cette entrée.

Dans l’exemple d’Alice, **Or** du 18 juin 2024 porte le n° 2. **Épargne** du 2 novembre 2025 porte le n° 4. La sortie **Vacances** n° 6 prélève 500 € sur le n° 4 et laisse 14 500 €.

![Journal d’Alice dans l’ordre chronologique](docs/mouvements.png)

**Nouvelle entrée** enregistre un achat ou une somme reçue. **Nouvelle sortie** permet de choisir une devise ou un bien. Le bouton **Sortir** présélectionne la devise pour le numéraire ou le lot pour les autres actifs. Saisissez une date et une valeur positive. Le journal affiche la déduction en rouge avec un signe moins.

### Numéraire

Le champ **Nom ou descriptif** est facultatif pour les entrées et les sorties. La recherche retrouve ces libellés, par exemple « Salaire » ou « Courses ».

Chaque dépense utilise d’abord l’entrée la plus ancienne du même profil dans la même devise. À date égale, l’ordre de création départage les entrées. Le tri du journal ne change jamais ce calcul.

| Opération | Reste sur le n° 1 | Reste sur le n° 3 |
| --- | ---: | ---: |
| N° 1 · Entrée de 150 $ | 150 $ | — |
| N° 2 · Sortie de 50 $ | 100 $ | — |
| N° 3 · Entrée de 200 $ | 100 $ | 200 $ |
| N° 4 · Sortie de 101 $ | 0 $ | 199 $ |

L’aperçu indique les 100 $ pris sur le n° 1 et le dollar pris sur le n° 3. La sortie reste sur [une seule ligne du journal](docs/soldes.png). Cliquez sur **Origine** ou **Origines** pour revoir le détail.

![Aperçu de la répartition d’une sortie de 101 dollars](docs/numeraire.png)

### Autres actifs

- **Métaux et cryptomonnaies** — Retirez une quantité dans l’unité d’origine. La valeur déduite suit la proportion du prix d’achat.
- **Immobilier** — Le lot AB de trois garages en France achetés 45 000 € garde deux garages et 30 000 € après une sortie. Le pays et le type proviennent de l’entrée. Pour un lot de plusieurs types, indiquez la part du prix d’achat des biens retirés. Le dernier retrait solde le lot.

**Dates.** Une sortie peut avoir lieu le jour de l’entrée ou après. Toutes les opérations enregistrées comptent immédiatement dans le solde, quelle que soit leur date.

**Limites.** Le disponible tient compte des sorties futures déjà saisies. Une entrée à venir ne peut pas financer une dépense antérieure. Pour les biens, les limites s’appliquent séparément par lot et par type, même si deux lots ont le même nom. **Tout retirer** utilise le solde disponible. Une entrée soldée reste consultable.

![Sortie d’un garage parmi les deux encore disponibles](docs/sortie.png)

**Corrections.** Modifiez ou supprimez une sortie pour recalculer les soldes. Pour changer de devise ou de lot, supprimez la sortie puis recréez-la. Une entrée utilisée par une sortie est protégée contre la suppression. Vous pouvez ajuster sa date, son prix et ses quantités si le solde reste suffisant, et corriger librement son descriptif de numéraire.

Une sortie retire une valeur du patrimoine. Pour enregistrer une vente, ajoutez séparément le montant encaissé en numéraire.

## Fiches d’actifs

| Catégorie | Champs | Valeur retenue |
| --- | --- | --- |
| Métaux / Cryptomonnaies | Nom, poids ou quantité en g, kg ou unités, date d’achat, prix total et devise | Prix payé pour toute la quantité |
| Numéraire | Devise, date, montant et descriptif facultatif | Montant saisi |
| Immobilier | Nom, pays, types et nombres de biens, date d’achat, prix total et devise | Prix global du lot |

**Immobilier.** Choisissez un type ou saisissez son nom. Utilisez **Ajouter un type** pour inscrire, par exemple, 4 garages et 3 appartements sur une seule fiche. Un prix de 90 000 € ajoute exactement 90 000 € au patrimoine.

![Une seule fiche immobilière avec les deux types de biens](docs/immobilier.png)

Saisissez les dates au format jour/mois/année et les nombres avec une virgule ou un point (15 chiffres entiers et 12 décimales maximum). Le prix ou le montant d’une entrée peut être nul. Les retraits en numéraire, les quantités et les taux saisis doivent être strictement positifs. Pour un lot immobilier, indiquez de 1 à 999 999 biens par type.

## Profils et groupes

Dans **Profils et groupes**, cliquez sur **Créer un groupe**, donnez-lui un nom et cochez au moins deux profils. Validez avec **Créer le groupe**, puis cliquez sur **Voir**. La vue additionne les actifs des membres et indique leur propriétaire. Pour modifier un actif, sélectionnez son profil individuel.

Un membre peut appartenir à plusieurs groupes. Modifier ou supprimer le groupe conserve tous les profils et leurs fiches. Pour un bien commun, saisissez uniquement la part de chaque personne ou inscrivez le bien une fois chez un seul membre.

Un profil peut être supprimé si son historique est vide et s’il n’appartient à aucun groupe. Même soldée, une entrée bloque la suppression. Pour retirer un membre d’un groupe de deux, ajoutez un autre profil ou supprimez le groupe.

## Devises et calculs

- Saisissez un code de trois lettres et un nom. Le symbole et le taux en USD sont facultatifs. Le bouton **+** du formulaire d’actif permet aussi de créer une devise.
- Les devises et taux sont communs à tous les profils. Le crayon permet de corriger un taux. Le code est fixe. Seule une devise inutilisée, autre que l’USD, peut être supprimée.
- Le total en dollars est la somme des montants de chaque devise multipliés par son taux. Le taux de l’USD vaut 1. Si un taux nécessaire manque, les montants d’origine restent visibles et les conversions attendent votre saisie.
- Les taux sont manuels et s’appliquent à toutes les dates. Les biens restent évalués au prix d’achat. Cette version ne récupère aucun cours de marché.
- Chaque catégorie encore détenue a un diagramme. La surface du disque est proportionnelle à sa part du total affiché. L’arc représente le pourcentage. Les petits diagrammes portent leur légende en dessous.
- Le calcul au prorata arrondit le coût cumulé au centime ou à la précision du prix initial si elle est supérieure. La dernière sortie absorbe l’écart d’arrondi. L’affichage arrondit les conversions au centime et les parts au dixième de point. Les parts arrondies peuvent donc s’écarter légèrement de 100 %.

Dans l’exemple fictif, 134 500 € au taux de 1,10 USD par euro et 64 500 $ donnent 212 450 $. L’immobilier représente 132 000 $, soit 62,1 %.

## Exporter et restaurer ses données

### Faire une sauvegarde complète

Appuyez sur **F1** ou cliquez sur **?**, puis sur **Exporter les données**. Choisissez un dossier et un nom de fichier libre. Par défaut, Patrimoine crée deux fichiers du même nom.

| Fichier | Utilisation |
| --- | --- |
| `.sqlite3` | **À conserver pour tout restaurer.** Patrimoine rouvre la copie, contrôle son intégrité et compare les champs des neuf tables à la base d’origine. |
| `.ods` | Consultation dans LibreOffice Calc. Décochez l’option pour créer uniquement la sauvegarde. |

La sauvegarde inclut **tous les profils**, même vides, les groupes et leurs membres, les devises et taux, les entrées et sorties avec leurs dates, descriptifs, montants exacts, quantités, unités, pays et types de biens. Elle conserve les liens, les identifiants, les compteurs, l’ordre de saisie et la dernière sélection. Les numéros chronologiques, soldes et répartitions des retraits sont recalculés à partir de ces données.

**Confidentialité.** Les filtres et le bouton œil ne limitent pas l’export. La base et les deux fichiers contiennent les montants en clair. Gardez une copie du `.sqlite3` sur un support protégé. En mode exemple, l’export contient uniquement les données fictives.

![Choix de la sauvegarde et du tableur dans l’aide](docs/sauvegarde.png)

### Lire le tableur

- **Journal** contient une ligne par opération, avec son numéro et son montant signé. **Soldes** indique le reste par entrée. **Origines** détaille les prélèvements. Ainsi, une sortie de 101 $ figure une fois dans le journal et peut avoir deux origines de 100 $ et 1 $.
- **Immobilier** détaille chaque type de bien d’un lot. **Totaux** récapitule les soldes par devise et les conversions par profil et par groupe. Additionner les groupes à leurs membres compterait les mêmes biens deux fois.
- **Profils**, **Groupes** et **Devises** recensent les personnes, les appartenances et les taux. Les valeurs dépassant la précision de Calc sont écrites en texte pour conserver tous les chiffres.

Les modifications du tableur restent dans celui-ci. Si sa création échoue après la vérification de la sauvegarde, le fichier `.sqlite3` reste utilisable.

### Restaurer une sauvegarde

1. Quittez l’exemple et fermez les autres fenêtres de Patrimoine. Dans **? → Importer une sauvegarde**, sélectionnez le fichier `.sqlite3` créé par Patrimoine, y compris avec une version antérieure depuis la 0.1.0.
2. Après vérification du fichier, [comparez les deux récapitulatifs](docs/import.png). **Annuler** conserve l’état actuel.
3. Si vous cliquez sur **Remplacer les données**, Patrimoine crée une copie de sécurité, remplace toute la base sans fusion, y compris les devises et les taux, puis revient à l’accueil. Le fichier importé reste intact. En cas d’échec, les données actuelles sont conservées.

**Pour annuler un import**, réimportez le fichier `avant-import-…sqlite3` dont le chemin s’affiche à la fin de l’opération. Il se trouve dans le dossier `sauvegardes/` à côté de la base.

### Retrouver la base locale

**?** indique le chemin exact de la base, généralement `~/.local/share/patrimoine/patrimoine.sqlite3` ou `$XDG_DATA_HOME/patrimoine/patrimoine.sqlite3`. Les profils d’un même compte Linux partagent cette base.

Si l’application ne démarre plus, fermez-la, renommez le dossier `patrimoine` pour le conserver, puis relancez l’application et importez votre sauvegarde depuis la base vide. La commande `sudo apt remove patrimoine` désinstalle l’application et conserve les données personnelles.

## Raccourcis

| Touches | Action |
| --- | --- |
| Ctrl+1 à Ctrl+4 | Accueil, Entrées et Sorties, Profils et groupes, Devises |
| Ctrl+N | Ajouter une entrée depuis Accueil ou Entrées et Sorties |
| Ctrl+H | Afficher ou masquer les montants sur l’accueil et dans le journal. Les formulaires de modification les affichent toujours. |
| F1 | Aide, export, import et exemple |
| Échap | Annuler le formulaire ouvert |

## Développement

Après extraction des [sources](https://github.com/j-pirate/patrimoine), exécutez ces commandes à la racine du projet. Utilisez le Python du système pour charger les modules fournis par APT.

```sh
sudo apt install python3 python3-pyqt5 python3-pyqt5.qtsvg qttranslations5-l10n fonts-open-sans dpkg
/usr/bin/python3 -m patrimoine
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 tools/build_deb.py
```

Les tests utilisent une base temporaire et le mode Qt hors écran. La construction produit le paquet et `SHA256SUMS` dans `dist/`. La commande `/usr/bin/python3 -m tools.screenshots` régénère les captures de l’accueil, du journal et des formulaires sous X11. Le code source et le paquet installé utilisent la même base. Pour un essai isolé, lancez `XDG_DATA_HOME="$(mktemp -d)" /usr/bin/python3 -m patrimoine`.

| Emplacement | Rôle |
| --- | --- |
| `patrimoine/ledger.py` | Schéma SQLite, validations, calculs et sauvegarde |
| `patrimoine/transfer.py` | Validation, compatibilité et restauration des sauvegardes |
| `patrimoine/spreadsheet.py` | Création du tableur OpenDocument |
| `patrimoine/movements.py` | Rapprochement des sorties, soldes et tri du journal |
| `patrimoine/window.py`, `forms.py` | Pages, navigation et saisie |
| `patrimoine/widgets.py`, `art.py` | Composants Qt, diagrammes, icônes et paysage |
| `patrimoine/example.py` | Données fictives en mémoire |
| `tests/`, `packaging/`, `tools/` | Tests, intégration Linux et construction du paquet |

Licence [GNU GPL version 3](LICENSE).
