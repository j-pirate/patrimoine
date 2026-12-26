# Patrimoine pour Android

[APK signé 1.3](https://github.com/j-pirate/patrimoine/releases/download/android-v1.3/Patrimoine-1.3.apk) · [APK d’essai 1.3.1](https://github.com/j-pirate/patrimoine/releases/download/v1.3.1/Patrimoine-1.3.1-essai.apk) · [Version Linux](../README.md)

## Installer

Android 8.0 ou plus récent, avec Android System WebView à jour. L’APK universel couvre ARM 64 bits, ARM 32 bits et x86_64. Patrimoine fonctionne hors ligne, sans compte ni autorisation Internet.

**Mise à jour depuis une version 1.x.** Faites une sauvegarde via le dossier en haut à droite puis installez l’APK 1.3 sans désinstaller Patrimoine. La base est reprise automatiquement.

1. Téléchargez `Patrimoine-1.3.apk` sur le téléphone. Ouvrez-le depuis **Téléchargements** et touchez **Installer**.
2. Si Android le demande, autorisez l’installation pour l’application qui ouvre le fichier. Vous pouvez retirer cette autorisation après l’installation.
3. Créez un profil, importez votre base ou découvrez l’exemple. Les essais avec Alice et Bob disparaissent en quittant l’exemple.

**Essayer la 1.3.1.** L’APK d’essai installe **Patrimoine (essai)** à côté de la 1.3, avec une base séparée. Pour reprendre vos écritures dans cette copie, exportez un `.sqlite3` depuis la 1.3 et importez-le dans l’application d’essai. La signature de la version distribuée est nécessaire pour mettre à jour l’installation 1.3.

## Transférer ses données

**L’import remplace tous les profils de l’appareil de destination.** Les deux bases sont indépendantes. Terminez vos saisies sur un appareil, sauvegardez et transférez la base avant de poursuivre sur l’autre. En cas de modifications des deux côtés, conservez les deux sauvegardes. Il n’y a pas de fusion automatique.

| Sens | Étapes |
| --- | --- |
| Linux → Android | Dans Patrimoine sur Linux, ouvrez **? → Exporter les données**. Copiez le `.sqlite3` sur le téléphone, par exemple par USB dans **Téléchargements**. |
| Sur le téléphone | Ouvrez **Importer une sauvegarde** au premier lancement ou via le dossier en haut à droite. Touchez le nom du `.sqlite3`, évitez l’icône d’aperçu. Vérifiez les nombres affichés puis touchez **Remplacer les données**. |
| Android → Linux | Touchez le dossier puis **Sauvegarder la base**. Copiez le `.sqlite3` sur l’ordinateur et ouvrez **? → Importer une sauvegarde** dans Patrimoine sur Linux. |
| Annuler un import sur Android | Dans le dossier, ouvrez **Copies de sécurité** et sélectionnez la copie datée d’avant l’import. Vérifiez le récapitulatif avant de restaurer. |

La sauvegarde `.sqlite3` comprend toutes les données, dont les lieux de stockage, les opérations et les loyers. **Exporter le classeur** produit un `.ods` avec le journal et le patrimoine par lieu. **Exporter les loyers** limite le classeur aux locations du profil ou du groupe actif. Utilisez le `.sqlite3` pour restaurer.

Les sauvegardes des versions 1.3 et 1.3.1 utilisent le même format. Pour restaurer dans la version 1.2, utilisez une sauvegarde créée avant la 1.3.

**Confidentialité.** L’œil masque les montants à la consultation. Les formulaires et les fichiers exportés restent lisibles. Gardez les sauvegardes sur un support protégé. Désinstaller Patrimoine ou effacer son stockage supprime la base et les copies internes. Exportez d’abord une sauvegarde.

## Utilisation

<p>
  <img src="docs/accueil.png" width="31%" alt="Patrimoine d’Alice et répartition en dollars">
  <img src="docs/journal.png" width="31%" alt="Opérations d’Alice dans l’ordre des dates">
  <img src="docs/loyers.png" width="31%" alt="Fiche de location et règlements de Camille">
</p>

- **Accueil** — Touchez le profil pour en changer et un diagramme pour filtrer le journal. Les valeurs suivent le coût d’achat. Les opérations futures déjà saisies comptent dans le solde.
- **Profils** — Touchez un nom pour l’activer ou le modifier. Un groupe additionne les patrimoines de ses membres en lecture seule.
- **Devises** — Indiquez la valeur en dollars de 1 unité. Changer le taux recalcule la valorisation en dollars et les pourcentages. Le journal conserve les montants d’origine. Un taux manquant empêche l’affichage d’un total incomplet.
- **Journal** — Touchez une ligne pour ouvrir sa fiche. Les numéros suivent les dates, puis l’ordre de saisie du profil. Recherchez un lieu par son nom ou une opération avec `n° 2`.
- **Sorties** — Saisissez le montant en positif. Le numéraire utilise les entrées les plus anciennes de la devise et du lieu indiqués. Pour les autres actifs, choisissez le lot et la quantité à retirer. Pour un lot immobilier mixte, précisez le coût des biens retirés.
- **Loyers** — Sélectionnez un ou plusieurs biens, renseignez le locataire, les dates, le loyer HT et le montant de TVA. Touchez un mois pour enregistrer un règlement, sa date facultative ou décocher le paiement. Le premier jour libre termine le bail et conserve l’historique. Après une vente partielle, précisez les numéros conservés dans la liste des biens. Les loyers ne créent aucune opération dans le journal.

### Lieux de stockage

Dans **Accueil**, touchez **Gérer les lieux** pour créer ou renommer un lieu. Le formulaire d’entrée comporte aussi **Ajouter un lieu**. Choisissez un lieu ou **Sans lieu** pour le numéraire, les métaux et les cryptos. Les anciennes écritures sont classées sous **Sans lieu**.

Les soldes par lieu apparaissent dans **Accueil** pour le profil ou le groupe actif. Une sortie de numéraire débite uniquement le lieu et la devise sélectionnés. Pour déplacer un solde d’un lieu à un autre, enregistrez une sortie puis une entrée du même montant.

Un lieu nommé « Sans lieu » est affiché comme **Sans lieu (lieu enregistré)** dans la 1.3.1.

<img src="docs/stockage.png" width="360" alt="Valeurs et quantités du patrimoine par lieu de stockage">

### Évolution du patrimoine

Dans **Accueil**, descendez jusqu’à **Évolution du patrimoine**. Le graphique apparaît dès la première opération du profil ou du groupe. L’œil le masque avec les montants.

**1 an** montre les 12 fins de mois de l’année en cours. **5 ans** et **10 ans** montrent les fins d’année. Changez l’année de fin avec les flèches ou saisissez-la. Touchez une colonne ou son anneau pour lire le total et les pourcentages à cette date. Les métaux et cryptomonnaies sont regroupés par nom.

La courbe reprend le journal au coût d’achat et aux **taux actuels**. Un taux manquant interrompt la ligne aux dates concernées. Les pointillés indiquent les dates à venir selon les opérations déjà saisies.

Le total d’accueil inclut aussi les opérations saisies après la dernière date du graphique.

<img src="docs/evolution.png" width="360" alt="Courbe sur cinq ans et détail du 31 décembre 2025">

### Modifier ou supprimer une location

Dans la 1.3.1, le formulaire de nouvelle location affiche la disponibilité des biens aux dates saisies. Si vous repoussez la date d’achat d’un bien, Patrimoine signale les baux qui commenceraient avant cette date.

Modifier le montant d’une location met à jour celui associé à tous ses mois dans le classeur, y compris les mois payés. Pour appliquer un tarif à partir d’une date précise, terminez la fiche puis créez-en une autre.

Avec le profil du propriétaire, ouvrez **Loyers** et touchez la fiche, y compris dans **Historique**. Descendez sous les douze mois et choisissez **[Supprimer la location](docs/suppression.png)**. Confirmer efface définitivement cette fiche et tous ses règlements. Les biens et le journal restent intacts. **Terminer la location** conserve l’historique.

Pour supprimer ensuite le profil, ouvrez **Profils → nom du profil → Supprimer**. Il doit être sans location, sans opération et hors de tout groupe.

## Construire et vérifier

Depuis la racine du dépôt, avec un JDK 17 ou 21, le SDK Android 35, les Build Tools 35.0.0 et `ANDROID_HOME` configuré, exécutez les commandes suivantes. Le premier téléchargement des dépendances nécessite Internet.

```sh
cd android
./gradlew :app:assembleDebug :app:lintRelease
export PYTHONPATH=..:app/src/main/python
python3 -m unittest discover -s tests -v
```

Le fichier `app/build/outputs/apk/debug/app-debug.apk` installe **Patrimoine (essai)** avec une base isolée. Les tests requièrent Python 3.10 ou plus récent. Le test tactile facultatif s’exécute avec `CHROMIUM=/usr/bin/chromium python3 tests/interface.py` après installation du module Python Playwright.

Pour signer, fournissez `PATRIMOINE_KEYSTORE` (chemin absolu du magasin PKCS12, alias `patrimoine`) et `PATRIMOINE_PASSWORD` dans l’environnement, puis lancez `./gradlew :app:assembleRelease`. Gardez la clé et son mot de passe hors du dépôt. Une mise à jour nécessite la même signature et un `versionCode` supérieur.

`MainActivity.java` héberge l’interface locale, le sélecteur de documents Android et le registre sur un fil dédié. `app/src/main/python/mobile.py` réutilise les modules Python de [Patrimoine](../patrimoine/) via [Chaquopy](https://chaquo.com/chaquopy/). `app/src/main/assets/` contient les écrans et le paysage issu de `patrimoine/art.py`.

[Licence GNU GPL v3](../LICENSE).
