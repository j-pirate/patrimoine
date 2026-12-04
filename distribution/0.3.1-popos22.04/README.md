# Patrimoine 0.3.1 pour Pop!_OS 22.04 et Ubuntu 22.04

Le tableau de bord distingue les montants inconnus des zéros établis. La date de prise d’effet est visible dans les formulaires guidés. Les résultats immobiliers de la recherche ouvrent leur onglet et placent le focus sur le titre de la rubrique. [Rapport des améliorations](../../docs/projet/ameliorations-usage-quotidien.md)

## Télécharger et lancer

- [AppImage 0.3.1 complète pour x86_64](https://github.com/j-pirate/patrimoine/raw/refs/heads/main/distribution/0.3.1-popos22.04/Patrimoine_0.3.1_amd64.AppImage)
- [Empreintes SHA-256](SHA256SUMS)
- [Kit de récupération pour le schéma SQLite 6](../0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip)
- [Notices et licences de cette AppImage](notices-ubuntu22.04.zip)

Dans le dossier de téléchargement, vérifiez l’empreinte et lancez l’application en mode extraction.

```bash
sha256sum --check --ignore-missing SHA256SUMS
chmod u+x Patrimoine_0.3.1_amd64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 ./Patrimoine_0.3.1_amd64.AppImage
```

Le contrôle doit afficher `Patrimoine_0.3.1_amd64.AppImage: OK`. Avant la mise à jour, sauvegardez votre coffre et fermez votre ancienne version. Lancez la nouvelle depuis le même compte Linux. [Installation et dépannage](../../docs/utilisateur/installation-linux.md) · [Premiers pas](../../docs/utilisateur/premiers-pas.md)

## Vérifications

L’AppImage pèse **85 314 040 octets**. Elle a été testée hors ligne dans la fenêtre Tauri sous Ubuntu 22.04.5, via Xvfb et en mode extraction. Les 175 fichiers binaires contrôlés passent avec glibc 2.35. [Sources du paquet](https://github.com/j-pirate/patrimoine/tree/61f90362139dabcb2cb35db775f173382d19135c) · [Contrôle des bibliothèques](preuves/ubuntu22-abi.json)

- 292 tests d’interface, 13 tests du moteur du tableau de bord et 101 contrats Tauri vérifiés. [Vérifications des sources](preuves/sources.json)
- Essais des montants inconnus et établis, de la date de saisie d’un compte et de la recherche immobilière au clavier. [Essais des améliorations](preuves/usage-quotidien.json)
- Parcours de sauvegarde et de restauration, et configuration guidée. [Parcours de l’application](preuves/parcours-desktop.json) · [Assistant](preuves/assistant-appimage.json)
- Mise à jour d’un coffre de test 0.3.0 et retour à cette version. [Mise à jour et retour](preuves/mise-a-jour-appimage.json)
- [Manifeste de construction](build-manifest.json) · [Qualification complète](validation-popos22.04.json) · [Versions précédentes](../README.md)
