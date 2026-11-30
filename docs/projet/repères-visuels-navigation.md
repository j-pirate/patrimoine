# Repères visuels et navigation dans Patrimoine

Rapport établi le 30 novembre 2026 avant modification du programme. La revue porte sur l’AppImage 0.2.1 publiée et sur le dépôt au commit `6070193`. Les parcours ont été rejoués hors ligne dans la fenêtre Tauri sous Ubuntu 22.04 avec un coffre vide, un coffre contenant un seul membre et un coffre synthétique de qualification. Le coffre renseigné a été observé à la date du 21 novembre 2026 et à la séquence de connaissance 120, sur une fenêtre de 900 × 650. [AppImage de référence](../../distribution/0.2.1-popos22.04/README.md)

## Tableau de bord

| Observation | Décision |
| --- | --- |
| Trois blocs se succèdent avant les chiffres ou les graphiques, avec des indications répétées sur le périmètre et la date. Sur la fenêtre de 900 × 650, le graphique de répartition commençait à 883 pixels du haut. | Rassembler l’en-tête de résultat, réduire la place prise par les alertes repliées et placer les graphiques juste après les montants et leur avertissement. La date, le périmètre, le nombre d’alertes et leurs motifs restent consultables. |
| La répartition actuelle combine graduations, légende et infobulles. Les montants exacts demandent un survol ou l’ouverture du tableau. Les catégories longues sont serrées sur l’axe. | Afficher des barres horizontales avec le nom complet et le montant exact à côté. Regrouper les biens et les dettes. Utiliser une même échelle de comparaison et rendre le signe d’une position négative visible par rapport à zéro. Conserver le tableau détaillé de toutes les catégories et de leurs valeurs inconnues. |
| L’évolution est repliée. En l’ouvrant sur le coffre renseigné, la sélection initiale du net complet ne donnait aucune courbe, alors que les sous-totaux étaient disponibles. Au jour du test, le moteur donnait 355 949,88 EUR de biens connus et 100 242,00 EUR de dettes connues. | Afficher l’évolution dès le tableau de bord. Utiliser le net complet par défaut si au moins deux dates permettent de le tracer. Sinon, proposer les montants connus en distinguant les biens et les dettes, avec accès au net complet et aux valeurs exactes par date. |
| Les invitations de départ disparaissent dès l’ajout du premier membre, même s’il n’existe encore aucun bien ou compte à représenter. | Dans le tableau de bord familial et individuel, donner une explication utile lorsque les chiffres ne suffisent pas à tracer le graphique. Pour les premières saisies, conserver les raccourcis de départ tant qu’un membre seul n’a encore aucun bien ni aucune position à consulter. Orienter vers l’immobilier ou les comptes. |

La répartition utilisera les positions et regroupements du rapport existant. Une catégorie sans montant connu aura son indication dans le détail. Pour l’évolution, une date sans montant utilisable restera une lacune. Un zéro établi pourra être affiché. Comme l’historique ne fournit pas de compteurs séparés pour les biens et les dettes, un sous-total nul sera écarté de la courbe lorsque le total de ce côté est indéterminé. Les chaînes décimales du moteur resteront la référence pour les montants écrits, les infobulles et les tableaux.

Les répartitions par pays et devise, la comparaison des membres, les indicateurs locatifs, la vue société, l’export et le détail des calculs conservent leur intérêt pour approfondir. Les graphiques utiliseront le même rapport familial ou individuel, y compris ses filtres, sa date économique et sa séquence de connaissance. [Tableau de bord de référence](https://github.com/j-pirate/patrimoine/blob/6070193dca7b161605eb64aa6809ef19189ea060/src/features/dashboard.tsx#L118-L179) · [Graphiques de référence](https://github.com/j-pirate/patrimoine/blob/6070193dca7b161605eb64aa6809ef19189ea060/src/features/dashboard-charts.tsx#L36-L111)

## Navigation

Le menu donne déjà un accès direct à la famille, à l’immobilier, aux comptes, à la sauvegarde et à l’aide. Les autres rubriques restent accessibles en ouvrant leur groupe. La recherche annonce qu’elle ouvre une rubrique, et l’aide contextuelle propose un chemin depuis la rubrique consultée. La revue conserve cette organisation.

- **Revenir au bon onglet immobilier.** Dans la fenêtre de test, **Baux et échéances → Ouvrir la liste des personnes → Retour à Immobilier et loyers** a ouvert **Biens et unités**. Le bouton Retour doit rétablir l’onglet de la page précédente. Le clic direct sur l’immobilier depuis le menu doit continuer à ouvrir **Biens et unités**, et le lien depuis l’aide des loyers doit continuer à ouvrir **Baux et échéances**.
- **Rendre la portée de la sauvegarde explicite.** Sur **Sauvegarde et export**, le sélecteur de membre, de date et d’historique était présent. Une phrase visible indiquera que ces opérations portent sur le coffre entier. Le sélecteur restera disponible dans les vues patrimoniales, avec le contexte retrouvé au retour. Les paramètres conservent leurs indications de consultation historique.

[Navigation de référence](https://github.com/j-pirate/patrimoine/blob/6070193dca7b161605eb64aa6809ef19189ea060/src/App.tsx#L209-L283) · [Onglets immobiliers](https://github.com/j-pirate/patrimoine/blob/6070193dca7b161605eb64aa6809ef19189ea060/src/features/real-estate.tsx#L177-L213)

## Livraison et critères de vérification

- Rejouer les vues du coffre vide, du membre seul et du coffre renseigné. Vérifier la lecture à 900 × 650 et 1280 × 860, les libellés longs, les montants exacts, les zéros connus, les valeurs négatives et les dates manquantes.
- Vérifier le changement de membre, les dates, les états historiques, l’actualisation des filtres et l’export, ainsi que les accès à la société et au détail des calculs. Comparer les résultats de référence du moteur Rust et les montants affichés.
- Rejouer au clavier les raccourcis de départ et le retour à l’onglet des baux. Vérifier la portée annoncée de la sauvegarde et la conservation du contexte de consultation au retour.
- Mettre à jour le guide du tableau de bord et le premier tutoriel. Refaire sa capture à partir d’un coffre de démonstration, avec les repères visibles dans le programme.
- Préparer Patrimoine 0.3.0 pour Pop!_OS 22.04 et Ubuntu 22.04. Vérifier l’AppImage hors ligne et l’ouverture d’un coffre de test 0.2.1. Les nouveaux repères et la navigation s’appuient sur les calculs, les archives et le schéma SQLite 6 existants.
