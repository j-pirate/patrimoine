# Patrimoine 0.3.2 pour Pop!_OS 22.04 et Ubuntu 22.04

La recherche ouvre la fiche exacte d’une pièce active, archivée ou retirée. Depuis les mouvements d’un financement, le raccourci mène directement à l’onglet de saisie liée en trésorerie. [Rapport des améliorations](../../docs/projet/acces-direct-documents-financements.md)

## Télécharger et lancer

- [AppImage 0.3.2 complète pour x86_64](https://github.com/j-pirate/patrimoine/raw/refs/heads/main/distribution/0.3.2-popos22.04/Patrimoine_0.3.2_amd64.AppImage)
- [Empreintes SHA-256](SHA256SUMS)
- [Kit de récupération pour le schéma SQLite 6](../0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip)
- [Notices et licences de cette AppImage](notices-ubuntu22.04.zip)

Dans le dossier de téléchargement, vérifiez l’empreinte et lancez l’application en mode extraction.

```bash
sha256sum --check --ignore-missing SHA256SUMS
chmod u+x Patrimoine_0.3.2_amd64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 ./Patrimoine_0.3.2_amd64.AppImage
```

Le contrôle doit afficher `Patrimoine_0.3.2_amd64.AppImage: OK`. Avant la mise à jour, sauvegardez votre coffre et fermez votre ancienne version. Lancez la nouvelle depuis le même compte Linux. [Installation et dépannage](../../docs/utilisateur/installation-linux.md) · [Guide des documents](../../docs/utilisateur/documents-et-portabilite.md) · [Guide des financements](../../docs/utilisateur/comptes-et-financements.md)

## Vérifications

L’AppImage pèse **85 309 944 octets**. Elle a été testée hors ligne dans la fenêtre Tauri sous Ubuntu 22.04.5, via Xvfb et en mode extraction. Les 175 fichiers binaires contrôlés passent avec glibc 2.35. [Sources du paquet](https://github.com/j-pirate/patrimoine/tree/b4cdb61ce2e82d8c8aa991409979de0d915344f8) · [Contrôle des bibliothèques](preuves/ubuntu22-abi.json)

- 300 tests d’interface et 101 contrats Tauri vérifiés. [Vérifications des sources](preuves/sources.json)
- Essais des fiches documentaires, de la consultation historique et du raccourci de financement. [Parcours ciblés](preuves/acces-direct.json)
- Parcours métier et dialogues de sauvegarde et de restauration. [Parcours de l’application](preuves/parcours-desktop.json)
- Mise à jour d’un coffre de test 0.3.1 et retour à cette version. [Mise à jour et retour](preuves/mise-a-jour-appimage.json)
- [Manifeste de construction](build-manifest.json) · [Qualification complète](validation-popos22.04.json) · [Versions précédentes](../README.md)
