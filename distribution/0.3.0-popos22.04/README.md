# Patrimoine 0.3.0 pour Pop!_OS 22.04 et Ubuntu 22.04

Le tableau de bord présente la répartition des biens et des dettes et leur évolution sous les indicateurs principaux. Les premières saisies restent accessibles depuis le tableau de bord après l’ajout d’un membre. Le bouton **Retour** retrouve l’onglet immobilier quitté, et **Sauvegarde et export** précise que ses opérations concernent le coffre entier. Le tutoriel du tableau de bord illustre les deux graphiques. [Rapport d’audit et changements réalisés](../../docs/projet/repères-visuels-navigation.md)

## Télécharger et lancer

- [AppImage 0.3.0 complète pour x86_64](https://github.com/j-pirate/patrimoine/raw/refs/heads/main/distribution/0.3.0-popos22.04/Patrimoine_0.3.0_amd64.AppImage)
- [Empreintes SHA-256](SHA256SUMS)
- [Kit de récupération pour le schéma SQLite 6](../0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip)
- [Notices et licences de cette AppImage](notices-ubuntu22.04.zip)

Dans le dossier de téléchargement, vérifiez l’empreinte et lancez l’application en mode extraction.

```bash
sha256sum --check --ignore-missing SHA256SUMS
chmod u+x Patrimoine_0.3.0_amd64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 ./Patrimoine_0.3.0_amd64.AppImage
```

Le contrôle doit afficher `Patrimoine_0.3.0_amd64.AppImage: OK`. Si vous mettez à jour Patrimoine, sauvegardez votre coffre et fermez l’ancienne version avant de lancer la nouvelle depuis le même compte Linux. [Installation et dépannage](../../docs/utilisateur/installation-linux.md) · [Lecture du tableau de bord](../../docs/utilisateur/tableaux-de-bord.md)

## Vérifications

L’AppImage pèse **85 309 944 octets**. Elle a été testée hors ligne dans la fenêtre Tauri sous Ubuntu 22.04.5, via Xvfb et en mode extraction. Les 175 fichiers binaires contrôlés passent avec glibc 2.35. [Sources du paquet](https://github.com/j-pirate/patrimoine/tree/4d9cc6c51701fa269be14f60d34384c9a3477c56) · [Contrôle des bibliothèques](preuves/ubuntu22-abi.json)

- 283 tests d’interface, 13 tests du moteur du tableau de bord et 101 contrats Tauri vérifiés. [Vérifications des sources](preuves/sources.json)
- Essais des graphiques à 900 × 650 et 1280 × 860 et des parcours de navigation, de consultation et d’export. [Résultats détaillés](preuves/repères-visuels.json)
- Parcours métier, dialogues de sauvegarde et de restauration, et tutoriels disponibles hors ligne. [Parcours de l’application](preuves/parcours-desktop.json) · [Tour illustré](preuves/tour-appimage.json)
- Mise à jour d’un coffre de test 0.2.1, puis retour à cette version. Contrôle des données source et des originaux du coffre. [Mise à jour et retour](preuves/mise-a-jour-appimage.json)
- [Manifeste de construction](build-manifest.json) · [Qualification complète](validation-popos22.04.json) · [Versions précédentes](../README.md)
