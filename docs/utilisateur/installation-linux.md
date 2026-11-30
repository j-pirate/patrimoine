# Installation, mise à jour et récupération Linux

La version **0.3.0** pour **Pop!_OS 22.04 et Ubuntu 22.04, x86_64** est construite sur Ubuntu 22.04. Sa page réunit l’AppImage, les empreintes et le kit de récupération. [Téléchargements 0.3.0](../../distribution/0.3.0-popos22.04/README.md)

Vérifiez votre distribution avant de choisir un paquet. [Toutes les versions, y compris 0.2.1 et 0.2.0](../../distribution/README.md)

## Choisir le paquet

Les commandes ci-dessous utilisent `Patrimoine_0.3.0_amd64.AppImage`, qui cible une session graphique Linux sur processeur x86_64. Pour Debian 13, la page des versions indique le paquet disponible et son mode de téléchargement. [Paquets Linux par distribution](../../distribution/README.md)

L’AppImage contient le programme et son interface. Node, npm, Rust, un serveur et un compte externe ne sont pas nécessaires pour l’utiliser. Les outils de développement du [guide technique](../technique/developpement-linux.md) servent uniquement à construire ou vérifier les sources. Les lecteurs de documents et outils bureautiques sont séparés : l’export d’un original ne dépend pas de la présence d’un lecteur associé.

Téléchargez le fichier `SHA256SUMS` avec l’AppImage. L’empreinte SHA‑256 permet de vérifier que le contenu téléchargé correspond au contenu annoncé sur la page de la version.

Dans le dossier contenant les fichiers livrés :

```bash
sha256sum --check --ignore-missing SHA256SUMS
```

Vérifiez que `Patrimoine_0.3.0_amd64.AppImage` figure parmi les fichiers marqués `OK`. En cas d’échec, téléchargez de nouveau l’AppImage et le fichier d’empreintes depuis la même page de version. Les notices des composants tiers accompagnent le paquet. [Inventaire des licences](../technique/licences-tierces.md)

## Installer pour son compte Linux

Un fichier AppImage peut être conservé dans un dossier personnel. Par exemple, depuis le dossier du paquet :

```bash
mkdir -p "$HOME/.local/opt/patrimoine"
install -m 755 Patrimoine_0.3.0_amd64.AppImage "$HOME/.local/opt/patrimoine/Patrimoine_0.3.0_amd64.AppImage"
"$HOME/.local/opt/patrimoine/Patrimoine_0.3.0_amd64.AppImage"
```

Cette copie du programme ne demande pas de privilèges administrateur. L’installation des bibliothèques système éventuellement manquantes dépend de l’administration du poste ; elle n’est pas effectuée automatiquement par Patrimoine.

Si le système ne permet pas le montage FUSE utilisé par le format AppImage, le mode d’extraction du paquet permet un lancement sans ce montage :

```bash
APPIMAGE_EXTRACT_AND_RUN=1 "$HOME/.local/opt/patrimoine/Patrimoine_0.3.0_amd64.AppImage"
```

Ce mode décompresse le programme dans un espace temporaire pour l’exécuter. Il utilise le même emplacement de données que le lancement ordinaire.

Dans un coffre neuf, choisissez **Commencer la configuration** ou **Passer et accéder à l’application**. Chaque étape de saisie peut être ignorée. Vous pouvez la reprendre depuis **Aide → Reprendre la configuration**. **Aide → Découvrir Patrimoine** ouvre les tutoriels avec des illustrations intégrées à l’application. [Premiers pas](premiers-pas.md) · [Lecture du tableau de bord](tableaux-de-bord.md)

## Dépanner le lancement

Si le double-clic échoue, lancez l’AppImage depuis un terminal pour lire le message. Si vous êtes dans le dossier de téléchargement, utilisez `./Patrimoine_0.3.0_amd64.AppImage`.

| Message ou symptôme | Vérification |
| --- | --- |
| Erreur mentionnant FUSE ou le montage | Relancez avec `APPIMAGE_EXTRACT_AND_RUN=1` devant la commande. Le mode par extraction utilise votre coffre habituel. |
| `Permission refusée` | Rendez le fichier exécutable avec `chmod u+x Patrimoine_0.3.0_amd64.AppImage`. Si son dossier interdit l’exécution, installez-le dans votre dossier personnel comme indiqué plus haut. |
| `GLIBC_… not found`, `GLIBCXX_… not found` ou `CXXABI_… not found` | Comparez le nom du paquet à votre système. Sur Pop!_OS 22.04, prenez l’AppImage Pop!_OS / Ubuntu 22.04. L’extraction ne change pas les bibliothèques requises. Conservez les bibliothèques gérées par votre distribution. |
| Fichier absent ou empreinte incorrecte | Vérifiez le nom dans le terminal avec `ls -l`. Téléchargez le fichier AppImage complet depuis la page de version et faites la vérification SHA-256 avant de le relancer. |

Pour identifier votre système et la version de glibc, utilisez `cat /etc/os-release`, `uname -m` et `getconf GNU_LIBC_VERSION`.

## Où résident les données

Par défaut, l’application utilise `${XDG_DATA_HOME:-$HOME/.local/share}/patrimoine`. Une valeur XDG relative est ignorée. Le programme et les données sont donc dans des dossiers distincts : remplacer une AppImage ne remplace pas les fichiers du coffre.

Le dossier de données comprend le pointeur `CURRENT`, les générations SQLite et documentaires, les zones de préparation et les informations de reprise. Les fichiers originaux sont copiés dans le coffre ; leur conservation ne dépend plus du chemin importé. Deux documents logiques peuvent partager les mêmes octets sans fusionner leurs descriptions ou associations.

Une seule instance peut ouvrir un coffre. Fermer complètement l’application avant de copier manuellement son dossier ou de lancer un autre paquet sur ce même coffre. Un fichier `.lock` présent n’est pas, à lui seul, la preuve qu’une autre instance fonctionne ; ne pas modifier le coffre pour contourner un refus d’ouverture.

Ne pas synchroniser une base SQLite active entre postes par un dossier de fichiers partagé. Pour déplacer les données, employer une sauvegarde complète, puis l’analyser et la restaurer sur le poste destinataire. Une copie manuelle de secours doit conserver tout le dossier après fermeture, y compris les générations et documents ; copier uniquement le fichier SQLite principal d’une base ouverte peut perdre des données encore dans le WAL.

Les archives et documents ne sont pas chiffrés par l’application. Utiliser les protections du compte Linux, du disque et du support de sauvegarde adaptées à ces données.

## Préparer une mise à jour

Avant de changer de paquet :

1. Dans **Sauvegarde et export**, choisir **Créer une sauvegarde complète** et conserver le ZIP sur un autre support approprié.
2. Vérifier que le fichier a été créé, puis conserver aussi la version actuelle de l’AppImage et son empreinte.
3. Fermer Patrimoine. Vérifier le nouveau paquet, le copier sous son nom versionné et le lancer sur le même compte Linux avec le même emplacement de données.
4. Vérifier le nom de l’espace, les documents et quelques sources connues avant de poursuivre la saisie.

Le paquet ne se met pas à jour automatiquement. Garder des noms versionnés permet de choisir explicitement le programme à lancer ; un raccourci éventuel doit viser le paquet choisi.

Les versions 0.1.2, 0.2.0, 0.2.1 et 0.3.0 utilisent le schéma SQLite 6. Lors d’une mise à jour sur un coffre déjà renseigné, vos données s’ouvrent directement. La configuration guidée reste disponible depuis **Aide**.

## Revenir à la version précédente

Fermer la version courante avant de relancer la précédente. Le retour direct sur le même coffre n’est possible que si cette version sait lire son schéma et ses formats. L’application refuse un schéma trop récent plutôt que de réinitialiser silencieusement les données.

Une future migration peut rendre le retour direct incompatible. Dans ce cas, garder le coffre récent intact et restaurer, dans un emplacement séparé, une sauvegarde antérieure compatible avec l’ancien programme. Ne pas remplacer quelques tables ni modifier manuellement le numéro de schéma pour forcer l’ouverture. Le retour au paquet précédent et la restauration d’une sauvegarde sont deux opérations différentes.

Pour ouvrir explicitement un coffre séparé, le programme accepte `PATRIMOINE_DATA_DIR` avec un chemin absolu. Exemple à adapter à un dossier personnel durable et neuf :

```bash
PATRIMOINE_DATA_DIR=/chemin/absolu/coffre-recuperation ./Patrimoine_0.3.0_amd64.AppImage
```

Cette option permet un essai de récupération sans sélectionner le coffre habituel. Ne pas utiliser un dossier temporaire pour y conserver les seules données réelles.

## Restaurer avec l’application

La voie habituelle est l’analyse d’une archive depuis **Sauvegarde et export** :

- **Choisir une sauvegarde à analyser** pour un ZIP SQLite complet.
- **Choisir une archive CSV à analyser** pour le CSV intégral avec ses originaux.

Vérifier le résumé, le schéma, les compteurs, le nom de l’espace et la date de l’archive. L’analyse seule et son annulation laissent le coffre actif intact. La confirmation remplace l’espace entier ; elle ne fusionne pas deux familles ni quelques lignes sélectionnées. La sauvegarde préalable de l’état courant est cochée par défaut.

Après confirmation, l’application active une nouvelle génération et conserve la précédente. Une interruption de cette opération est traitée par la reprise prévue à l’ouverture ; ne pas éditer `CURRENT` ou le journal d’activation pour choisir arbitrairement un mélange de fichiers. Les anciens coffres et archives SQLite des schémas 1 à 5 sont migrés dans une copie vers le schéma 6, sans modifier leur source. Le premier format CSV pris en charge concerne le schéma 6.

Une archive incomplète, altérée, trop volumineuse ou d’un format futur est refusée. Conserver sa source et le message exact pour le diagnostic. Ne pas retirer des originaux ou corriger le manifeste à la main afin de forcer l’activation.

### Limites des archives de cette version

Les sauvegardes SQLite et archives CSV restent bornées pendant l’écriture et la lecture :

| Élément | Limite |
|---|---|
| Entrées du ZIP, manifeste et fichiers annexes compris | 11 000 |
| Manifeste | 4 Mio |
| Base SQLite canonique `data/patrimoine.sqlite3` d’une sauvegarde | 256 Mio |
| Un autre fichier, notamment un original ou une table CSV | 128 Mio |
| Total décompressé | 512 Mio |
| Table CSV | Deux millions de cellules |
| Cellule CSV | 1 Mio |

La capacité de 256 Mio concerne uniquement l’entrée SQLite canonique ; elle ne relève pas la taille autorisée d’un document. Les fichiers de dictionnaire, de notice et de table comptent dans le nombre d’entrées. Dépasser une de ces bornes provoque un refus sans troncature ni remplacement partiel. Un ancien lecteur peut avoir un budget plus faible et refuser une archive volumineuse même si son numéro de schéma est identique ; conserver une sauvegarde compatible avec le programme utilisé pour la récupération.

## Lire une sauvegarde SQLite sans Patrimoine

Une sauvegarde complète contient `data/patrimoine.sqlite3`, les originaux sous `documents/`, le manifeste, le dictionnaire et `recovery/LISEZMOI.md`. Sur une copie de confiance extraite dans un dossier neuf, ouvrir la base avec un outil SQLite standard, de préférence en lecture seule.

```bash
sqlite3 -readonly recuperation/data/patrimoine.sqlite3 \
  'PRAGMA integrity_check; PRAGMA foreign_key_check;'
```

Le premier contrôle doit répondre `ok` ; le contrôle des clés étrangères ne doit retourner aucune ligne. Ils ne remplacent pas la validation applicative des règles financières. Les montants restent des textes décimaux et les droits des fractions : les convertir implicitement en flottants peut perdre de la précision.

Pour retrouver un original, joindre `document_versions.blob_sha256` à `document_blobs.sha256`. Le nom logique se trouve dans `original_name`, le contenu physique dans le chemin documentaire référencé. Vérifier tailles et SHA-256 avant d’exporter une copie nommée à convenance. Une suppression documentaire est logique : les versions historiques et leurs originaux restent dans les archives.

## Reconstruire le CSV sans binaire applicatif

Le kit publié avec la version 0.2.0 sert aux coffres au schéma 6, y compris ceux de la version 0.3.0. Il contient le lecteur et ses six migrations. Il utilise Python 3.10 ou plus récent et SQLite 3.37 ou plus récent. [Kit de récupération](../../distribution/0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip) · [Source de recover-csv.py](../../scripts/recover-csv.py)

Décompressez le kit, ouvrez son dossier et lancez les commandes suivantes en adaptant le chemin de l’archive CSV.

```bash
mkdir recuperation
python3 scripts/recover-csv.py /chemin/vers/patrimoine-csv.zip \
  --output recuperation/patrimoine.sqlite3 \
  --documents-dir recuperation/documents
```

Les destinations doivent être inexistantes. Le script utilise les six migrations SQL locales dont les empreintes sont épinglées ; `--schema-directory` permet d’en préciser le dossier. Il n’exécute aucun SQL reçu de l’archive. Il conserve toutes les lignes et le K source, sans ajouter l’événement technique de réimportation destiné au coffre applicatif.

Les documents extraits sont placés sous `sha256/` dans le dossier choisi. Les chemins enregistrés dans la base gardent leur préfixe `documents/` ; le retirer pour les résoudre depuis `--documents-dir`. Format, empreintes, types, nullité, références, intégrité SQLite et originaux sont contrôlés. Les invariants financiers Rust ne sont pas réexécutés par ce secours externe : utiliser l’analyse et le réimport applicatifs pour remettre les données en service dans Patrimoine.

Le [guide des documents et formats](documents-et-portabilite.md) détaille CSV, XLSX, versions et associations. Le XLSX et le rapport JSON filtré servent à la consultation ; ils ne remplacent pas une archive récupérable avec ses originaux.

## Portée de la qualification et signalement

Les essais de lancement, de mise à jour et d’utilisation sont décrits pour chaque AppImage. Les performances à très grand volume et les parcours d’accessibilité font l’objet de mesures distinctes. [Vérifications de la version 0.3.0](../../distribution/0.3.0-popos22.04/README.md#vérifications) · [Mesures historiques des volumes et de l’accessibilité](../historique/validation-phase-10.md)

Pour signaler un problème, conserver la version du paquet, la distribution et l’architecture, l’action effectuée, le message exact et les dates D/K pertinentes. Ne pas joindre un coffre ou des documents personnels à un signalement public. Les traces et fixtures de validation du dépôt sont synthétiques. L’application n’envoie pas de télémétrie et ne requiert ni service distant ni compte externe.
