# Licences et notices tierces

Le code de Patrimoine est sous GPL version 3. Les termes applicables aux composants tiers figurent dans les notices de chaque paquet, embarquées par Tauri. Les archives historiques conservent les notices de leur construction. [Licence de Patrimoine](../../LICENSE) · [Notices Ubuntu de l’AppImage 0.3.1](../../distribution/0.3.1-popos22.04/notices-ubuntu22.04.zip) · [Notices Debian de référence du dépôt](../../resources/notices/NOTICE.txt)

## Périmètre collecté

| Ensemble | AppImage Ubuntu 0.2.0 | Inventaire Debian du dépôt | Méthode |
|---|---:|---:|---|
| Cargo | 301 | 301 | Graphe Linux de production, de compilation et des macros procédurales résolu depuis le verrou. |
| npm | 46 | 46 | Dépendances de production retrouvées dans `package-lock.json`, y compris les paquets de types de cet ensemble. |
| Paquets système | 113 | 127 | Bibliothèques partagées de l’AppDir identifiées par GNU build-id ou par comparaison des octets. |
| Runtime et lanceur AppImage | 8 | 8 | Type-2 runtime, musl, libfuse, squashfuse, zstd, zlib, mimalloc et AppRun. |
| **Total** | **468** | **482** | |

Le manifeste embarqué associe l’inventaire aux empreintes des deux lockfiles et des textes copiés. Le contrôle d’extraction de 0.2.0 a vérifié les 734 fichiers de notices du paquet Ubuntu. Pour vérifier un paquet téléchargé, utiliser le manifeste et le contrôle associés à sa version. [Manifeste de construction 0.2.0](../../distribution/0.2.0-popos22.04/build-manifest.json) · [Contrôle d’extraction 0.2.0](../../distribution/0.2.0-popos22.04/preuves/extraction-check.json) · [Manifeste Debian du dépôt](../../resources/notices/manifest.json) · [Contrôle historique Debian 0.1.1](../historique/preuves.md#preuve-060)

Les licences principales comprennent notamment MIT et Apache-2.0, BSD, Zlib, MPL-2.0 et les familles LGPL/GPL décrites dans les copyrights des paquets système. Pour identifier les termes d’un composant, consultez son fichier de licence dans les notices du paquet.

## Sources et limites de provenance

Chaque crate dispose de son URL d’archive versionnée. Les quelques textes absents des archives publiées sont conservés sous `resources/licence-sources/` ; le [manifeste des sources de licence](../../resources/licence-sources/manifest.json) enregistre leur URL amont et leur SHA-256. Le texte générique MPL-2.0 manquant de `selectors` est copié sans modification depuis le fichier de licence de `cssparser` ; cette origine est indiquée. Aucun correctif local n’est appliqué au code de ces crates.

Pour les paquets natifs, le manifeste conserve le nom et la version **du paquet source** ainsi qu’un lien vers Debian Sources ou Launchpad selon la distribution. Les copyrights complets des paquets et les textes de licence communs sont copiés. Ces références permettent de retrouver les sources du paquet.

Le runtime officiel est épinglé par [fetch-appimage-runtime.sh](../../scripts/fetch-appimage-runtime.sh) au SHA-256 `617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46`. Son identifiant embarqué renvoie au commit `fedfad51acc2860b2916a1eef32ba4a500ff31ef` de `AppImage/type2-runtime`. Son Makefile, son environnement Alpine 3.21, ses téléchargements de dépendances et son patch libfuse sont conservés parmi les preuves. Le runtime annonce cinq bibliothèques dans sa licence ; `mimalloc`, également présent dans le Makefile et les chaînes du binaire, est ajouté explicitement.

Les sources de construction épinglent libfuse **3.15.0**, avec le patch amont du runtime, et squashfuse **0.5.2**, avec les SHA-256 de leurs archives. Les chaînes du binaire identifient zstd **1.5.6** et zlib **1.3.2**, sans établir la révision du paquet Alpine. Les versions exactes liées de **musl et mimalloc ne sont pas récupérées**. Leurs textes de licence sont référencés à musl `v1.2.5` et mimalloc `v2.1.7` ; ces références de textes ne prouvent pas les versions du code lié. Cette limite reste visible dans le manifeste.

`AppRun.wrapped` est identique octet pour octet au téléchargement Tauri `apprun-old` et au lanceur AppImageKit examiné, SHA-256 `f30140a43a0a59e46db21bdefdf749b9e9f2c6946e92afabbacf98b8ae73fb4f`. Son avis MIT conserve les copyrights Simon Peter et RazZziel, à partir d’un fichier source AppImageKit épinglé. Le commit historique de construction du binaire n’est pas connu ; le commit du texte de licence est une preuve distincte.

## Obligations de redistribution

Les notices constituent un dossier de **qualification locale**, sans certification juridique de conformité. Elles ne contiennent ni l’ensemble des sources correspondantes ni une offre écrite de fourniture de sources. Avant une redistribution externe, le distributeur doit préparer les sources ou l’offre permise par chaque licence applicable, avec les versions correspondantes, les patchs Debian et les modifications amont ou locales concernées.

GTK, GLib, WebKitGTK et les autres bibliothèques LGPL du programme restent liées dynamiquement. L’extraction de l’AppImage permet de remplacer leurs fichiers ; les textes et obligations propres à ces licences restent applicables. **Libfuse est liée statiquement au runtime AppImage** : son obligation de permettre la modification et la réédition de liens doit aussi être satisfaite selon la LGPL applicable. La seule extraction de l’AppImage ne suffit pas à cette obligation. Ce dossier n’annonce pas la disponibilité d’un jeu complet d’objets relogeables ou de sources de reconstruction déjà qualifié.

## Régénération hors réseau

Après installation des dépendances correspondant aux lockfiles et préparation de l’AppDir :

```bash
python3 scripts/collect-third-party-licences.py --appdir /chemin/squashfs-root
```

Le collecteur travaille sans réseau, vérifie les empreintes des textes supplémentaires et contrôle l’identité du lanceur et du runtime épinglé. Produire l’inventaire sur la base Linux qui a fourni les bibliothèques du paquet. `scripts/build-ubuntu.sh` effectue cette collecte pendant la construction. Les contrôles d’avis de sécurité suivent leur propre calendrier. [Collecteur](../../scripts/collect-third-party-licences.py) · [Construction Ubuntu 22.04](developpement-linux.md#lancer-lapplication) · [Revue de sécurité](revue-securite.md)
