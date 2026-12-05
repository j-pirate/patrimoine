# Accès direct aux documents et aux opérations de financement

Revue du **5 décembre 2026** sur Patrimoine 0.3.1 au commit `9c8be5f0e03573468dfb9b6007e2d3ba1f07f4a6`. Les parcours ont été rejoués dans l’AppImage publiée sous Ubuntu 22.04 hors ligne, avec une copie fictive du coffre de qualification. [Version de référence](../../distribution/0.3.1-popos22.04/README.md)

## 1. Retrouver la pièce indiquée par la recherche

**Rechercher dans le coffre** trouve les pièces actives, archivées ou retirées à la séquence de connaissance choisie. Le résultat ouvre la rubrique **Documents** et laisse la liste dans son filtre courant. Les pièces archivées et retirées n’apparaissent pas dans la liste active. Un filtre de recherche déjà appliqué dans la bibliothèque peut également masquer une pièce active.

Ouvrir la fiche qui correspond à l’identifiant du résultat, avec son statut, ses associations et ses versions. Le focus rejoint le titre de la rubrique. L’action **Afficher la bibliothèque** retrouve les filtres locaux encore en cours. Si l’état historique choisi ne contient plus cette pièce, indiquer son absence et proposer le retour à la bibliothèque.

La recherche reste une action de consultation. Ouvrir ou exporter un fichier continue à demander une action explicite sur la fiche. La lecture historique conserve ses restrictions d’écriture. Les brouillons en cours dans la rubrique restent disponibles. [Recherche d’origine](https://github.com/j-pirate/patrimoine/blob/9c8be5f0e03573468dfb9b6007e2d3ba1f07f4a6/src/features/global-search.tsx#L87-L108) · [Filtres documentaires d’origine](https://github.com/j-pirate/patrimoine/blob/9c8be5f0e03573468dfb9b6007e2d3ba1f07f4a6/src/features/documents.tsx#L122-L150)

## 2. Atteindre la saisie liée depuis un financement

Dans **Dettes et financements → Mouvements et échéances**, **Rapprocher les mouvements dans les comptes** ouvre **Comptes suivis**. L’action décrite par le guide se trouve dans **Loyers et dépôts**. Le parcours demande un onglet de plus et le libellé de l’onglet aide peu à le trouver.

Renommer le raccourci **Enregistrer ou rapprocher un financement** et ouvrir directement **Loyers et dépôts**. La commande **Enregistrer un financement en trésorerie** y permet de choisir la saisie liée, le rapprochement avec une ligne existante ou la correction d’un lien. Le choix reste à l’utilisateur. L’entrée **Comptes bancaires** du menu garde l’onglet **Comptes**, et **Rapprocher une source** reste accessible pour une source et une ligne déjà enregistrées. [Raccourci d’origine](https://github.com/j-pirate/patrimoine/blob/9c8be5f0e03573468dfb9b6007e2d3ba1f07f4a6/src/features/debts.tsx#L132-L141) · [Guide du financement](../utilisateur/comptes-et-financements.md#séparer-principal-intérêts-frais-et-prévisions)

## Vérifications prévues

- Ouvrir les résultats de pièces actives, archivées et retirées, y compris depuis la rubrique Documents. Vérifier la fiche exacte, la reprise des filtres, le focus clavier, la lecture historique et le cas d’une pièce absente à l’état choisi.
- Activer le raccourci du financement au clavier et vérifier la commande proposée, l’entrée directe par le menu et l’absence de mutation pendant la navigation.
- Mettre les deux guides en accord avec l’interface. Construire Patrimoine 0.3.2 en AppImage x86_64 sous Ubuntu 22.04. Vérifier la reprise d’un coffre de test 0.3.1, au schéma SQLite 6.

## Résultats de la version 0.3.2

- **Recherche documentaire.** Les essais hors ligne ont ouvert une pièce archivée et une pièce retirée par identifiant, puis une pièce active dans l’état historique à K=120. Chaque résultat a affiché sa fiche et rendu le focus au titre. La bibliothèque a retrouvé son filtre de statut et son texte de recherche. À K=0, l’interface a indiqué l’absence de la pièce et proposé de revenir à la bibliothèque.
- **Financements.** L’activation du raccourci a ouvert l’onglet **Loyers et dépôts** et rendu visible **Enregistrer un financement en trésorerie**. Une entrée par le menu **Comptes bancaires** a retrouvé **Comptes**. Ces parcours ont conservé la génération et le nombre de modifications du coffre fictif. [Mesures avant et après](../../distribution/0.3.2-popos22.04/preuves/acces-direct.json)

La qualification de l’AppImage finale a été effectuée hors ligne sous Ubuntu 22.04.5 avec glibc 2.35. La mise à jour depuis 0.3.1 et le retour à 0.3.1 ont conservé les données et les documents originaux du coffre de test. [Installation et récupération](../../distribution/0.3.2-popos22.04/README.md) · [Qualification](../../distribution/0.3.2-popos22.04/validation-popos22.04.json)
