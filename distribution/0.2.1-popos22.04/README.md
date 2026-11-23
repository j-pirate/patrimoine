# Patrimoine 0.2.1 pour Pop!_OS 22.04 et Ubuntu 22.04

Cette version met à jour l’aide intégrée et les guides. Le tutoriel des espèces ouvre le bon onglet, celui des loyers indique comment créer la fiche du locataire, et l’aide à la sauvegarde précise le sort des brouillons de l’assistant. Les conseils de saisie décrivent les signes, les devises et les droits utilisés par le programme.

## Télécharger et lancer

- [AppImage 0.2.1 complète pour x86_64](https://github.com/j-pirate/patrimoine/raw/refs/heads/main/distribution/0.2.1-popos22.04/Patrimoine_0.2.1_amd64.AppImage)
- [Empreintes SHA-256](SHA256SUMS)
- [Kit de récupération pour le schéma SQLite 6](../0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip)
- [Notices et licences de cette AppImage](notices-ubuntu22.04.zip)

Depuis le dossier de téléchargement, vérifiez l’empreinte puis lancez l’AppImage en mode extraction, qui fonctionne sans montage FUSE.

```bash
sha256sum --check --ignore-missing SHA256SUMS
chmod u+x Patrimoine_0.2.1_amd64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 ./Patrimoine_0.2.1_amd64.AppImage
```

Le contrôle doit afficher `Patrimoine_0.2.1_amd64.AppImage: OK`. Si vous mettez à jour Patrimoine, sauvegardez votre coffre et fermez l’ancienne version avant de lancer la nouvelle depuis le même compte Linux. [Installation et dépannage](../../docs/utilisateur/installation-linux.md) · [Premiers pas](../../docs/utilisateur/premiers-pas.md)

## Vérifications

L’AppImage pèse **85 293 560 octets**. Elle a été construite et testée hors ligne sous Ubuntu 22.04.5 avec Xvfb, en mode extraction. Les 175 fichiers binaires contrôlés passent avec glibc 2.35. [Sources du paquet](https://github.com/j-pirate/patrimoine/tree/f8199f47b94a09843a4c5439a8de76dc617fd465) · [Contrôle des bibliothèques](preuves/ubuntu22-abi.json)

- 273 tests d’interface et 101 contrats Tauri vérifiés. [Vérifications des sources](preuves/sources.json)
- 5 contrôles de l’aide corrigée, avec navigation des espèces, fiche du locataire, brouillon local et vérification des archives ZIP et CSV. [Essais de l’aide](preuves/aide-corrigee.json)
- 6 scénarios de l’assistant et 4 du tour illustré, avec les 8 images hors ligne. [Assistant](preuves/assistant-appimage.json) · [Tour illustré](preuves/tour-appimage.json)
- 6 contrôles de mise à jour et de retour en 0.2.0. Le coffre de test, ses deux documents originaux et les rapports métier ont été retrouvés. [Mise à jour et retour](preuves/mise-a-jour-appimage.json)
- [Manifeste de construction](build-manifest.json)
- [Résultats de qualification de l’AppImage](validation-popos22.04.json)
- [Versions précédentes](../README.md)
