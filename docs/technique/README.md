# Architecture et développement

## Repères du code actuel

- L’interface React porte la navigation, les écrans et l’aide embarquée. Ses appels typés passent par les commandes de l’application desktop. [Interface React](../../src/App.tsx) · [Client TypeScript](../../src/services/api.ts) · [Commandes Tauri](../../src-tauri/src/main.rs)
- Les contrats de service relient le moteur de calcul Rust à SQLite et au stockage des documents. [Services](../../crates/application/src/lib.rs) · [Domaine](../../crates/domain/src/lib.rs) · [Persistance du coffre](../../crates/infrastructure/src/lib.rs)
- [Développement, construction et vérifications Linux](developpement-linux.md)
- [Schéma SQLite livré, migrations et saisies guidées](schema-livre.md)
- [Licences et inventaire du paquet](licences-tierces.md)
- [Revue de sécurité et dates des contrôles](revue-securite.md)

## Conception et décisions

- [Décisions d'architecture](decisions-architecture.md)
- [Plan d’architecture initial](architecture.md)
- [Catalogue relationnel initial](modele-relationnel.md)
- [Règles métier et exemples de calcul](regles-metier.md)
- [Conception initiale des documents et de la portabilité](conception-documents-portabilite.md)

[Retour à l'index de la documentation](../README.md)
