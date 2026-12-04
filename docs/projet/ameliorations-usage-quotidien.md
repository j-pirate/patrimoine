# Améliorations de la saisie et de la consultation

Revue du **4 décembre 2026** sur Patrimoine 0.3.0, commit `7a85c63117c5c0c81e06565d96c1b09a427e5f59`. L’examen a utilisé l’AppImage publiée sous Ubuntu 22.04 hors ligne, avec un coffre vide et un coffre synthétique contenant des baux, des échéances et des paiements. [Version de référence](../../distribution/0.3.0-popos22.04/README.md)

## 1. Distinguer une valeur absente d’un zéro

Dans le coffre vide et sans déclaration de couverture, les trois cartes indiquent **Non calculable**, puis un sous-total ou une différence connue de **0,00 EUR**. Le tableau d’évolution affiche également deux zéros dans les colonnes des biens et des dettes alors que la courbe ne trace aucun montant. Le moteur calcule ces sous-totaux en additionnant les positions disponibles, ce qui donne zéro quand il n’y en a aucune.

Les cartes indiqueront l’absence de montant connu quand aucune position valorisée ne fournit de sous-total de ce côté. La différence connue n’apparaîtra que si au moins une position valorisée entre dans le bilan. Un zéro issu d’une position valorisée ou d’une couverture confirmée reste visible. Le tableau d’évolution suivra la même règle que la courbe. Lorsqu’un côté est incomplet, un zéro historique non établi sera indiqué comme non calculable. Les montants exacts exportés et les calculs du moteur restent accessibles. [Cartes d’origine](https://github.com/j-pirate/patrimoine/blob/7a85c63117c5c0c81e06565d96c1b09a427e5f59/src/features/dashboard.tsx#L205-L210) · [Historique d’origine](https://github.com/j-pirate/patrimoine/blob/7a85c63117c5c0c81e06565d96c1b09a427e5f59/src/features/dashboard-charts.tsx#L37-L102)

## 2. Afficher la date de prise d’effet dans la saisie guidée

Avec la consultation au **15 janvier 2025**, **Ajouter un compte bancaire** initialise le solde d’ouverture à cette date. Le champ est dans **Options avancées**, replié à l’ouverture. Une personne peut valider sa saisie sans voir la date du solde. Les autres formulaires guidés reprennent aussi la date de consultation.

Placer le champ parmi les données du formulaire, avec un libellé adapté à l’opération. Il reste modifiable et reprend la même date par défaut. La devise de suivi des métaux et les options d’associés gardent leurs accès. La protection des formulaires en lecture historique, les brouillons et les commandes de saisie gardent leur fonctionnement. [Saisie guidée d’origine](https://github.com/j-pirate/patrimoine/blob/7a85c63117c5c0c81e06565d96c1b09a427e5f59/src/features/guided-entry.tsx#L381-L393)

## 3. Ouvrir le bon onglet depuis la recherche

La recherche trouve les fiches et écritures immobilières, mais son action ouvre **Immobilier et loyers** sans préciser l’onglet. Quand on vient d’une autre rubrique, le module démarre sur **Biens et unités**, y compris pour un bail ou un paiement. Avec une recherche lancée depuis la rubrique déjà active, le bouton de résultat disparaît à l’ouverture et le focus clavier ne rejoint pas le titre.

Indiquer l’onglet dans l’action de recherche et l’ouvrir directement. Les fiches, unités et événements de biens ouvrent **Biens et unités**, les baux et échéances ouvrent **Baux et échéances**, et les paiements, affectations et dépenses ouvrent **Paiements et dépenses**. Après activation, le focus rejoint le titre de la rubrique, y compris si elle était déjà ouverte. Le menu principal et les autres destinations de recherche gardent leurs accès. [Routage d’origine](https://github.com/j-pirate/patrimoine/blob/7a85c63117c5c0c81e06565d96c1b09a427e5f59/src/features/global-search.tsx#L13-L24) · [Onglets immobiliers](https://github.com/j-pirate/patrimoine/blob/7a85c63117c5c0c81e06565d96c1b09a427e5f59/src/features/real-estate.tsx#L211-L235)

## Vérifications prévues

- Comparer un coffre vide, un zéro valorisé et un zéro établi par couverture. Vérifier l’accord entre le tableau de l’évolution et la courbe, la conservation des valeurs chiffrées disponibles et le comportement de la vue filtrée.
- Rejouer l’ajout d’un compte avec une date de consultation différente du jour. Vérifier la visibilité du champ, sa valeur initiale, la date transmise après modification et la présentation des autres types de saisie.
- Chercher un bail, une échéance, un paiement, une dépense et une unité par identifiant. Activer les résultats au clavier, contrôler les onglets et le focus, puis vérifier un accès direct par le menu.
- Mettre à jour les guides concernés et vérifier Patrimoine 0.3.1 dans une AppImage x86_64 construite sous Ubuntu 22.04. Rejouer l’ouverture d’un coffre de test 0.3.0 avec le schéma SQLite 6.

## Résultats de la version 0.3.1

- **Montants.** Le coffre vide affiche l’absence de montant connu dans les cartes. Le tableau d’évolution indique **Non calculable** pour les mêmes dates que les lacunes de la courbe. Après confirmation de la couverture, les zéros restent visibles. Un solde d’ouverture enregistré à zéro reste aussi un montant connu. Sur le coffre renseigné, le filtre Or restitue **1 707,58 EUR**.
- **Saisie.** À la date de consultation du **15 janvier 2025**, le formulaire bancaire affichait le 15 janvier à l’ouverture. Après modification au **11 janvier 2025**, le compte et l’écriture d’ouverture vérifiés portent la date du 11. Les six types de formulaires sont couverts par les tests d’interface.
- **Recherche.** Les cinq résultats essayés au clavier ont ouvert l’onglet attendu. Le titre a repris le focus à chaque activation, y compris depuis l’immobilier déjà ouvert. Le menu ouvre toujours **Biens et unités**, et la consultation s’est déroulée sans mutation du coffre fictif. [Mesures et parcours natifs](../../distribution/0.3.1-popos22.04/preuves/usage-quotidien.json)

Le paquet final a été construit et testé hors ligne sous Ubuntu 22.04.5 avec glibc 2.35. Le passage de 0.3.0 à 0.3.1 et le retour à 0.3.0 ont conservé les données et les documents originaux du coffre de test. [Installation et récupération](../../distribution/0.3.1-popos22.04/README.md) · [Qualification](../../distribution/0.3.1-popos22.04/validation-popos22.04.json)
