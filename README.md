# Patrimoine

Application de bureau en français pour suivre un patrimoine individuel ou familial sur **Pop!_OS 22.04 LTS x86_64**. Elle fonctionne hors ligne et enregistre les données sur cet ordinateur.

**Android** · [Installation et transfert de la base](android/README.md)

## Installation Linux de la version 1.3.1

[Télécharger le paquet .deb](https://github.com/j-pirate/patrimoine/releases/download/v1.3.1/patrimoine_1.3.1_all.deb) · [Notes de version](https://github.com/j-pirate/patrimoine/releases/tag/v1.3.1) · [SHA256SUMS](https://github.com/j-pirate/patrimoine/releases/download/v1.3.1/SHA256SUMS)

**Mise à jour depuis une version 1.x.** Sauvegardez vos données avec **? → Exporter les données**, fermez Patrimoine puis installez le nouveau paquet. La 1.3.1 reprend la base existante sans réimportation. Pour les versions antérieures à la 0.1.4, utilisez **? → Sauvegarder la base**.

Si vous venez d’une version antérieure à la 0.1.3, la première ouverture recalcule les numéros dans l’ordre des dates. Pour les anciennes opérations d’un même jour, les entrées précèdent les sorties car ces versions ne mémorisaient pas l’ordre commun de saisie.

Ouvrez le fichier avec l’installateur de Pop!_OS ou exécutez cette commande depuis le dossier du téléchargement.

```sh
sudo apt install ./patrimoine_1.3.1_all.deb
```

Le suffixe `all` désigne un paquet indépendant de l’architecture. APT installe les bibliothèques adaptées à votre machine. Si vous avez aussi téléchargé `SHA256SUMS`, vérifiez le paquet avec `sha256sum -c SHA256SUMS` avant l’installation.

Ouvrez **Patrimoine** depuis le menu des applications ou lancez `patrimoine` sans sudo. Si APT ne trouve pas les dépendances, vérifiez que le dépôt Ubuntu *universe* est actif, puis lancez `sudo apt update` et réessayez.

Chaque base s’ouvre dans une seule fenêtre. Un deuxième lancement réactive la fenêtre existante. Si une autre application modifie la base, Patrimoine bloque les opérations périmées. Rouvrez la page et vérifiez le profil avant de recommencer.

## Premiers pas

1. Dans **Accueil**, créez un profil par personne. Ouvrez le sélecteur pour changer de profil ou de groupe. La [ligne survolée](docs/profils.png) passe en vert clair. L’application rouvre toujours l’accueil avec la dernière sélection.
2. Dans **Devises**, ajoutez les devises voulues. Le dollar américain est déjà disponible.
3. Sélectionnez un profil individuel, puis **Ajouter un actif**. Les [exemples en gris](docs/exemples.png) disparaissent dès la saisie. Chaque validation enregistre immédiatement la fiche.
4. Cliquez sur un diagramme pour afficher les actifs correspondants. Dans **Entrées et Sorties**, utilisez le crayon pour corriger une opération et la corbeille pour la supprimer après confirmation.

**Découvrir un exemple** ouvre des données fictives en mémoire, accessibles aussi par **?**. Sélectionnez Alice Martin pour essayer les sorties. Quitter l’exemple efface les essais et réaffiche vos données.

![Accueil d’un groupe fictif avec deux devises et trois catégories](docs/accueil.png)

## Évolution du patrimoine

Dans **Accueil**, cliquez sur **Évolution** ou descendez sous les lieux de stockage. La courbe apparaît dès la première opération du profil ou du groupe. L’œil permet de la masquer.

- **1 an** affiche les 12 soldes de fin de mois de l’année en cours. Utilisez les flèches autour de l’année ou saisissez une année passée.
- **5 ans** et **10 ans** affichent un point par 31 décembre, jusqu’à l’année choisie incluse.
- Chaque anneau montre la répartition à cette date. Survolez un point ou un anneau pour voir le total et les pourcentages. Après un clic sur la courbe, les touches ← et → changent la sélection.

![Évolution du groupe de 2022 à 2026 avec la répartition du 31 décembre 2025](docs/evolution.png)

Dans l’exemple de la Famille Martin, la part de l’or passe de **10,1 % fin 2024** à **5,9 % fin 2025**. Les métaux et cryptomonnaies sont regroupés par nom, sans distinction de majuscules.

Le calcul reprend les entrées et sorties jusqu’à chaque date, au coût d’achat et aux **taux de change actuels**. Corriger une opération ou modifier un taux recalcule la courbe. Un taux manquant interrompt la ligne aux dates concernées. Les pointillés prolongent le solde aux dates à venir avec les seules opérations déjà saisies. Les loyers restent indépendants.

Le total d’accueil inclut aussi les opérations déjà saisies après la dernière date du graphique.

## Entrées et Sorties

Chaque profil a **une suite chronologique unique** pour les entrées et les sorties, toutes catégories confondues. La plus ancienne opération porte le n° 1. Les nouvelles opérations du même jour sont départagées par ordre de saisie.

Si A du 03/02/2026 est seule, elle porte le n° 1. En ajoutant B du 02/02/2026, B prend le n° 1 et A passe au n° 2. Une suppression ou une correction de date recalcule aussi les numéros. Les liens entre les opérations utilisent des identifiants internes stables.

Le journal s’ouvre en **Date croissante**. Au-delà de 24 opérations, utilisez les flèches ou saisissez un numéro de page. Recherchez un lieu par son nom, une opération avec `n° 2` ou les sorties d’un lot de métaux, de cryptos ou d’immobilier avec `origine n° 2`.

Dans l’exemple d’Alice, **Or** du 18 juin 2024 porte le n° 2. **Épargne** du 2 novembre 2025 porte le n° 4. Après **Vacances**, une sortie de 500 €, le récapitulatif indique 14 500 € à la Banque HSBC.

![Journal d’Alice dans l’ordre chronologique](docs/mouvements.png)

**Nouvelle entrée** enregistre un achat ou une somme reçue. **Nouvelle sortie** permet de choisir la devise et le lieu pour le numéraire ou le lot pour les autres actifs. **Sortir** présélectionne ces choix depuis une entrée. Saisissez une date et une valeur positive. Les sorties apparaissent en rouge avec un signe moins.

### Numéraire

Le champ **Nom ou descriptif** est facultatif pour les entrées et les sorties. La recherche retrouve ces libellés, par exemple « Salaire » ou « Courses ».

Une dépense utilise les entrées les plus anciennes du profil dans la devise et le lieu choisis. Le journal affiche chaque entrée et sortie avec son montant d’origine. Le solde disponible se consulte par lieu dans **Accueil**.

### Lieux de stockage

Depuis **Accueil → Lieux de stockage → Gérer les lieux**, ajoutez, renommez ou supprimez un lieu. Vous pouvez aussi en créer un avec **+** dans le formulaire d’entrée. Le champ **Lieu de stockage (facultatif)** concerne le numéraire, les métaux et les cryptos. Les anciennes écritures sont classées sous **Sans lieu**.

Un lieu nommé « Sans lieu » apparaît comme **Sans lieu (lieu enregistré)** dans les sélecteurs, le récapitulatif et le classeur.

![Récapitulatif des soldes et quantités par lieu](docs/stockage.png)

Le récapitulatif affiche les soldes du profil ou du groupe dans les devises d’origine, avec les quantités et les coûts d’achat des métaux et cryptos. Les profils partagent la liste des lieux. La suppression est réservée aux lieux inutilisés.

Pour corriger le lieu d’une entrée, utilisez son crayon. Ses sorties associées suivent le même lieu. Si une sortie de numéraire utilise plusieurs entrées, déplacez le solde en enregistrant une sortie au lieu de départ puis une entrée du même montant au lieu d’arrivée.

### Autres actifs

- **Métaux et cryptomonnaies** — Retirez une quantité dans l’unité d’origine. La valeur déduite suit la proportion du prix d’achat.
- **Immobilier** — Le lot AB de trois garages en France achetés 45 000 € garde deux garages et 30 000 € après une sortie. Le pays et le type proviennent de l’entrée. Pour un lot de plusieurs types, indiquez la part du prix d’achat des biens retirés. Le dernier retrait solde le lot.

**Dates.** Une sortie peut avoir lieu le jour de l’entrée ou après. Toutes les opérations enregistrées comptent immédiatement dans le solde, quelle que soit leur date.

**Limites.** Le disponible tient compte des sorties futures déjà saisies. Une entrée à venir ne peut pas financer une dépense antérieure. Pour les biens, les limites s’appliquent séparément par lot et par type, même si deux lots ont le même nom. **Tout retirer** utilise le solde disponible. S’il dépasse 15 chiffres entiers, fractionnez le retrait. Une entrée soldée reste consultable.

![Sortie d’un garage parmi les deux encore disponibles](docs/sortie.png)

**Corrections.** Modifiez ou supprimez une sortie pour recalculer les soldes. Pour changer la devise, le lieu ou le lot d’une sortie, supprimez-la puis recréez-la. Une entrée utilisée par une sortie est protégée contre la suppression. Vous pouvez modifier sa date, son prix et ses quantités si elle couvre les sorties.

Une sortie retire une valeur du patrimoine. Pour enregistrer une vente, ajoutez séparément le montant encaissé en numéraire.

## Loyers

Dans **Loyers** (Ctrl+5), sélectionnez un profil individuel. **Biens** reprend les biens immobiliers encore détenus. Un groupe permet de consulter et d’exporter les locations de ses membres en lecture seule.

**Le suivi est indépendant du patrimoine.** Cocher un loyer ne crée aucune entrée de numéraire et ne modifie ni les soldes, ni les numéros du journal. Pour comptabiliser un encaissement, saisissez-le séparément dans **Entrées et Sorties**.

### Mettre un ou plusieurs biens en location

1. Cliquez sur **Nouvelle location** ou sur **Louer** à côté d’un [bien libre](docs/biens.png).
2. Indiquez le locataire, le début de location, le loyer mensuel HT, le **montant** de TVA (vide si nul) et la devise. Pour 120 € HT et 24 € de TVA, le TTC est de 144 €. Le code de la devise peut être saisi librement sur trois lettres et ne change aucun taux.
3. [Cochez les biens](docs/location.png), même sur plusieurs pages ou dans plusieurs lots. Cliquez sur **Créer la location**. La fiche comporte un seul loyer pour l’ensemble. Pour des paiements séparés, créez des fiches distinctes.

Les numéros distinguent les biens d’un même type dans un lot. Ainsi, vous pouvez louer les garages 1 et 3 du lot AB et laisser le 2 libre. Un même bien ne peut pas être loué deux fois aux mêmes dates. La location commence au plus tôt à l’achat.

Si une correction de la date d’achat place un bail avant l’acquisition, Patrimoine indique les locations concernées avant de demander confirmation.

### Suivre les paiements

Dans **Locations**, **Fiche** affiche les douze mois de l’année choisie. Utilisez les flèches pour changer d’année. Les mois hors location sont grisés. Un mois commencé apparaît dans le suivi, sans prorata automatique.

- Cochez le mois réglé, puis **Ajouter une date** si vous connaissez la date du versement. Vous pouvez enregistrer en février le paiement d’un loyer de janvier sur la case **Janvier**.
- Cliquez sur la date pour la corriger ou la retirer. Décochez le mois pour le marquer non payé. Chaque changement est enregistré immédiatement.

![Suivi de deux biens loués ensemble, avec les dates de paiement](docs/loyers.png)

### Libérer les biens et conserver l’historique

**Fiche → Terminer** permet d’indiquer le **premier jour libre**. Pour un départ le 31 mars au soir, choisissez le 1er avril. Les biens peuvent être reloués dès ce jour. La fiche reste dans **Historique**, où vous pouvez encore enregistrer un règlement tardif. Vous pouvez aussi fixer cette date dès la création.

**Modifier** corrige la fiche entière, y compris le montant associé aux mois payés. Pour appliquer un nouveau tarif à partir d’une date précise ou changer de locataire ou de biens, terminez la location et créez-en une autre. Une correction des dates qui exclurait un mois déjà payé est refusée.

### Supprimer une location

Avec le profil du propriétaire, ouvrez **Loyers**, choisissez **Locations** ou **Historique**, puis **Fiche**. Cliquez sur **Supprimer la location** en bas à gauche, puis confirmez. La fiche et tous ses règlements sont définitivement effacés, même si le bien a déjà quitté le patrimoine. Les biens, les opérations et les autres locations restent intacts. Pour conserver les règlements, utilisez **Terminer**.

### Après une sortie immobilière

Une sortie ne clôture aucun bail. **Biens** reprend le solde du journal, sorties futures comprises. Vérifiez le premier jour libre des biens sortis. Les fiches gardent leurs noms, leurs types et l’identifiant du lot. Le numéro de l’entrée suit le classement chronologique du journal.

Le journal indique combien de biens ont été retirés. Après une sortie partielle, Patrimoine privilégie les numéros des biens loués ou réservés. Le départ d’un locataire ne renumérote plus les biens. Si le choix proposé ne correspond pas à la vente, ouvrez **Loyers → Biens → [Numéros conservés](docs/numeros.png)**. Sélectionnez le lot et indiquez les numéros qui restent. Pour trois garages dont le n° 2 a été vendu, saisissez `1, 3`. Ce choix ne modifie aucune opération.

Si un bien est **À vérifier**, contrôlez les quantités, les types et les dates des baux en cours ou à venir. Une réservation qui chevauche le bail proposé bloque la location du même bien. En cas de changement de type, rétablissez le type d’origine ou vérifiez la fin de la location concernée.

### Exporter les loyers

**Exporter les loyers** crée un tableur `.ods` pour le profil ou le groupe sélectionné, historique compris. Il contient **Locations** (une ligne par fiche), **Biens loués** (une ligne par bien et par location) et **Loyers** (une ligne par mois avec le statut et la date du paiement). Pour les locations sans fin prévue, le suivi exporté va jusqu’en décembre de la dernière année concernée, au minimum l’année en cours. Les autres données patrimoniales restent exclues.

Pour tout restaurer, utilisez la [sauvegarde complète](#exporter-et-restaurer-ses-données).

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

Un profil peut être supprimé si ses historiques d’opérations et de locations sont vides et s’il n’appartient à aucun groupe. Une entrée soldée ou une location terminée compte encore. Vérifiez aussi les [fiches de l’historique](#supprimer-une-location). Pour retirer un membre d’un groupe de deux, ajoutez un autre profil ou supprimez le groupe.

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
| `.sqlite3` | **À conserver pour tout restaurer.** Patrimoine compare les tables et contrôle l’intégrité de la copie. |
| `.ods` | Consultation dans LibreOffice Calc. Décochez l’option pour créer uniquement la sauvegarde. |

La sauvegarde inclut **tous les profils**, les groupes, les devises, les taux, les lieux de stockage et les entrées et sorties avec leurs dates, descriptifs, montants, quantités, unités, pays et types de biens. Elle conserve aussi les locations et leurs règlements, les liens, les identifiants, les compteurs, l’ordre de saisie et la dernière sélection.

**Confidentialité.** Les filtres et le bouton œil ne limitent pas l’export. La base et les exports contiennent les montants et les noms des locataires en clair. Gardez une copie du `.sqlite3` sur un support protégé. En mode exemple, l’export contient uniquement les données fictives.

![Choix de la sauvegarde et du tableur dans l’aide](docs/sauvegarde.png)

### Lire le tableur

- **Journal** contient une ligne par opération avec le numéro, la date, le montant signé et le lieu de stockage. **Soldes** et **Origines** détaillent les lots de métaux, de cryptos et d’immobilier.
- **Lieux de stockage** liste les lieux créés, même inutilisés. **Patrimoine par lieu** indique les valeurs et quantités par profil et par groupe.
- **Immobilier** détaille les types et numéros de biens conservés. Pour distinguer deux lots de même nom, utilisez la colonne **Identifiant du lot** commune à **Immobilier** et **Biens loués**. **Totaux** récapitule les soldes par devise et les conversions par profil et par groupe. Additionner les groupes à leurs membres compterait les mêmes biens deux fois.
- **Profils**, **Groupes** et **Devises** recensent les personnes, les appartenances et les taux. Les valeurs dépassant la précision de Calc sont écrites en texte pour conserver tous les chiffres.
- Les trois onglets du [suivi des loyers](#exporter-les-loyers) couvrent ici tous les profils.

Les modifications du tableur restent dans celui-ci. Si sa création échoue après la vérification de la sauvegarde, le fichier `.sqlite3` reste utilisable.

### Restaurer une sauvegarde

1. Quittez l’exemple et fermez toute ancienne version de Patrimoine. Dans **? → Importer une sauvegarde**, sélectionnez le fichier `.sqlite3` créé par Patrimoine, y compris avec une version antérieure depuis la 0.1.0.
2. Après vérification du fichier, [comparez les deux récapitulatifs](docs/import.png). **Annuler** conserve l’état actuel.
3. **Remplacer les données** crée une copie de sécurité et restaure toute la base, y compris les lieux de stockage. Importer une sauvegarde de la 1.2 ou d’une version antérieure classe ses entrées sous **Sans lieu**.

Importer une sauvegarde antérieure à la 0.1.5 remplace aussi les locations actuelles par un historique vide.

Les sauvegardes des versions 1.3 et 1.3.1 utilisent le même format. Utilisez une sauvegarde antérieure à la 1.3 pour restaurer des données dans la version 1.2.

**Pour annuler un import**, réimportez le fichier `avant-import-…sqlite3` dont le chemin s’affiche à la fin de l’opération. Il se trouve dans le dossier `sauvegardes/` à côté de la base.

### Retrouver la base locale

**?** indique le chemin exact de la base, généralement `~/.local/share/patrimoine/patrimoine.sqlite3` ou `$XDG_DATA_HOME/patrimoine/patrimoine.sqlite3`. Les profils d’un même compte Linux partagent cette base.

Si l’application ne démarre plus, fermez-la, renommez le dossier `patrimoine` pour le conserver, puis relancez l’application et importez votre sauvegarde depuis la base vide. La commande `sudo apt remove patrimoine` désinstalle l’application et conserve les données personnelles.

## Raccourcis

| Touches | Action |
| --- | --- |
| Ctrl+1 à Ctrl+5 | Accueil, Entrées et Sorties, Profils et groupes, Devises, Loyers |
| Ctrl+N | Ajouter une entrée depuis Accueil ou Entrées et Sorties |
| Ctrl+H | Afficher ou masquer les montants sur l’accueil, dans le journal et dans les loyers. Les formulaires de modification les affichent toujours. |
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
| `patrimoine/__main__.py` | Démarrage et activation de la fenêtre existante |
| `patrimoine/ledger.py` | Schéma SQLite, validations, calculs et sauvegarde |
| `patrimoine/rentals.py`, `rent_ui.py` | Biens, locations et règlements mensuels |
| `patrimoine/transfer.py` | Validation, compatibilité et restauration des sauvegardes |
| `patrimoine/spreadsheet.py` | Création du tableur OpenDocument |
| `patrimoine/movements.py` | Rapprochement des sorties, soldes et tri du journal |
| `patrimoine/storage.py` | Montants et quantités par lieu de stockage |
| `patrimoine/window.py`, `forms.py` | Pages, navigation et saisie |
| `patrimoine/widgets.py`, `art.py` | Composants Qt, diagrammes, icônes et paysage |
| `patrimoine/example.py` | Données fictives en mémoire |
| `tests/`, `packaging/`, `tools/` | Tests, intégration Linux et construction du paquet |

Licence [GNU GPL version 3](LICENSE).
