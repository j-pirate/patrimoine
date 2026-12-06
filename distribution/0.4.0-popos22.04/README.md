# Patrimoine 0.4.0 pour Pop!_OS 22.04 et Ubuntu 22.04

Le tableau de bord propose **Cette année**, **12 mois** et **3 ans** à partir de la date de consultation. Le journal des comptes et des caisses combine le compte choisi, une recherche par libellé ou référence et des bornes de date. [Comparatif et résultats](../../docs/projet/comparatif-periodes-journaux.md)

## Télécharger et lancer

- [AppImage 0.4.0 complète pour x86_64](https://github.com/j-pirate/patrimoine/raw/refs/heads/main/distribution/0.4.0-popos22.04/Patrimoine_0.4.0_amd64.AppImage)
- [Empreintes SHA-256](SHA256SUMS)
- [Kit de récupération pour le schéma SQLite 6](../0.2.0-popos22.04/Patrimoine_0.2.0_recuperation.zip)
- [Notices et licences de cette AppImage](notices-ubuntu22.04.zip)

Dans le dossier de téléchargement, vérifiez l’empreinte et lancez l’application en mode extraction.

```bash
sha256sum --check --ignore-missing SHA256SUMS
chmod u+x Patrimoine_0.4.0_amd64.AppImage
APPIMAGE_EXTRACT_AND_RUN=1 ./Patrimoine_0.4.0_amd64.AppImage
```

Le contrôle doit afficher `Patrimoine_0.4.0_amd64.AppImage: OK`. Avant la mise à jour, sauvegardez votre coffre et fermez votre ancienne version. Lancez la nouvelle depuis le même compte Linux. [Installation et dépannage](../../docs/utilisateur/installation-linux.md) · [Guide du tableau de bord](../../docs/utilisateur/tableaux-de-bord.md) · [Guide du journal](../../docs/utilisateur/comptes-et-financements.md)

## Vérifications

L’AppImage pèse **85 314 040 octets**. Elle a été testée hors ligne dans la fenêtre Tauri sous Ubuntu 22.04.5, via Xvfb et en mode extraction. Les 175 fichiers binaires contrôlés passent avec glibc 2.35. [Sources du paquet](https://github.com/j-pirate/patrimoine/tree/3c74d01c25596df2002e1c0c2f2acb709218485e) · [Contrôle des bibliothèques](preuves/ubuntu22-abi.json)

- 304 tests d’interface et 101 contrats Tauri vérifiés. [Vérifications des sources](preuves/sources.json)
- Essais des périodes rapides, de l’export du rapport et des filtres du journal. [Parcours ciblés](preuves/comparatif.json)
- Parcours métier et dialogues de sauvegarde et de restauration. [Parcours de l’application](preuves/parcours-desktop.json)
- Mise à jour d’un coffre de test 0.3.2 et retour à cette version. [Mise à jour et retour](preuves/mise-a-jour-appimage.json)
- [Manifeste de construction](build-manifest.json) · [Qualification complète](validation-popos22.04.json) · [Versions précédentes](../README.md)
