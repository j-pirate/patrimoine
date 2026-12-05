import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { UserEvent } from '@testing-library/user-event';
import App from './App';
import { api } from './services/api';
import type { RestoreInspection, VaultStatus } from './services/api';
import type { DocumentLibrarySnapshot } from './services/documents-types';
import type { PropertySnapshot } from './services/property-types';
import type { RentalSnapshot } from './services/rental-types';
import { emptyRegistry } from './services/registry-types';
import { openModule } from './test/navigation';

vi.mock('./services/api', async importOriginal => {
  const actual = await importOriginal<typeof import('./services/api')>();
  return { ...actual, api: Object.fromEntries(Object.keys(actual.api).map(key => [key, vi.fn()])) };
});

const status: VaultStatus = {
  generation_id: 'current', data_dir: '/test/coffre', schema_version: 1, app_version: '0.1.0',
  document_count: 0, mutation_sequence: 1, country_count: 4, currency_count: 5, recovery_required: false, recovery_message: null,
  settings: { workspace_name: 'Famille de test', display_currency: 'EUR' },
};
const inspection: RestoreInspection = {
  token: 'validated-token', archive_sha256: 'abc123', created_at: '2026-11-04T10:00:00Z',
  schema_version: 1, app_version: '0.1.0', document_count: 2, blob_count: 1,
  settings: { workspace_name: 'Espace restauré', display_currency: 'CHF' },
  source_generation_id: 'source', current_generation_id: 'current', mutation_sequence: 1,
};
const emptyDocuments: DocumentLibrarySnapshot = { documents: [], versions: [], links: [], targets: [], knowledge_sequence: 0 };
const alice = { id: 'alice', revision_id: 'alice-r1', kind: 'person' as const, display_name: 'Alice Martin', first_name: 'Alice', last_name: 'Martin', birth_date: null, residence_country: 'FR', preferred_currency: 'EUR', activity: '', notes: '', archived: false };

async function openPage(name: string) {
  const user = userEvent.setup();
  render(<App />);
  await screen.findByText('Famille de test');
  await openModule(user, name);
  return user;
}

async function inspectBackup(user: UserEvent) {
  await user.click(await screen.findByRole('button', { name: 'Choisir une sauvegarde à analyser' }));
  await screen.findByRole('heading', { name: 'Vérifier avant de restaurer' });
}

async function prepareRestore() {
  const user = await openPage('Sauvegarde et export');
  await inspectBackup(user);
  return user;
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.getStatus).mockResolvedValue(status);
  vi.mocked(api.getSettings).mockResolvedValue(status.settings);
  vi.mocked(api.listDocuments).mockResolvedValue([]);
  vi.mocked(api.listDocumentLibraryAt).mockResolvedValue(emptyDocuments);
  vi.mocked(api.listRegistry).mockResolvedValue(emptyRegistry);
  vi.mocked(api.chooseRestoreArchive).mockResolvedValue('/test/archive.zip');
  vi.mocked(api.inspectRestore).mockResolvedValue(inspection);
  vi.mocked(api.activateRestore).mockResolvedValue(status);
});

describe('Sauvegarde et restauration', () => {
  it('présente le résumé sans modifier le coffre et permet d’annuler avant confirmation', async () => {
    const user = await prepareRestore();
    expect(api.inspectRestore).toHaveBeenCalledWith('/test/archive.zip');
    expect(api.activateRestore).not.toHaveBeenCalled();
    expect(screen.getByRole('checkbox', { name: /Créer une sauvegarde de mon état actuel/ })).toBeChecked();
    expect(screen.getByText(/remplacera l’intégralité du coffre actuel/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Annuler' }));
    expect(screen.queryByRole('heading', { name: 'Vérifier avant de restaurer' })).not.toBeInTheDocument();
    expect(api.activateRestore).not.toHaveBeenCalled();
  });

  it('n’active pas la restauration si le dialogue de sauvegarde préalable est annulé', async () => {
    vi.mocked(api.chooseBackupDestination).mockResolvedValue(null);
    const user = await prepareRestore();
    await user.click(screen.getByRole('button', { name: 'Confirmer le remplacement du coffre' }));
    await screen.findByText(/Restauration annulée/);
    expect(api.chooseBackupDestination).toHaveBeenCalledWith(true);
    expect(api.activateRestore).not.toHaveBeenCalled();
  });

  it('transmet le jeton validé et le chemin de sauvegarde après confirmation explicite', async () => {
    vi.mocked(api.chooseBackupDestination).mockResolvedValue('/test/avant-restauration.zip');
    const user = await prepareRestore();
    await user.click(screen.getByRole('button', { name: 'Confirmer le remplacement du coffre' }));
    await screen.findByText(/La sauvegarde a été restaurée/);
    expect(api.activateRestore).toHaveBeenCalledExactlyOnceWith('validated-token', '/test/avant-restauration.zip');
    expect(api.createBackup).not.toHaveBeenCalled(); // Le backend réalise la sauvegarde et la bascule sous le même verrou.
    expect(api.getStatus).toHaveBeenCalledTimes(2);
  });

  it('respecte le choix explicite de ne pas exporter de sauvegarde préalable', async () => {
    const user = await prepareRestore();
    await user.click(screen.getByRole('checkbox', { name: /Créer une sauvegarde de mon état actuel/ }));
    expect(screen.getByText(/Vous avez choisi de ne pas exporter/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Confirmer le remplacement du coffre' }));
    await screen.findByText(/La sauvegarde a été restaurée/);
    expect(api.activateRestore).toHaveBeenCalledWith('validated-token', null);
    expect(api.chooseBackupDestination).not.toHaveBeenCalled();
  });

  it('affiche un refus de restauration sans annoncer de réussite', async () => {
    vi.mocked(api.chooseBackupDestination).mockResolvedValue('/test/avant.zip');
    vi.mocked(api.activateRestore).mockRejectedValue({ code: 'STALE_TOKEN', message: 'Le coffre a changé. Analysez de nouveau la sauvegarde.' });
    const user = await prepareRestore();
    await user.click(screen.getByRole('button', { name: 'Confirmer le remplacement du coffre' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Le coffre a changé');
    expect(screen.queryByText(/La sauvegarde a été restaurée/)).not.toBeInTheDocument();
    expect(api.getStatus).toHaveBeenCalledTimes(1);
  });
});

describe('Paramètres locaux', () => {
  it('enregistre les valeurs saisies avec la devise de consolidation toujours en EUR', async () => {
    vi.mocked(api.saveSettings).mockImplementation(async settings => settings);
    const user = await openPage('Paramètres');
    const input = await screen.findByRole('textbox', { name: 'Nom de l’espace familial' });
    await user.clear(input); await user.type(input, '  Notre espace  ');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Devise d’affichage préférée' }), 'TND');
    await user.click(screen.getByRole('button', { name: 'Enregistrer les paramètres' }));
    await screen.findByText(/Les paramètres ont été enregistrés/);
    expect(api.saveSettings).toHaveBeenCalledWith({ workspace_name: 'Notre espace', display_currency: 'TND' });
    expect(screen.getByText('Devise de consolidation').nextElementSibling).toHaveTextContent('EUR');
  });

  it('ne propose pas de valeurs fictives à enregistrer après un échec de lecture', async () => {
    vi.mocked(api.getSettings).mockRejectedValue({ code: 'READ_ERROR', message: 'Lecture des paramètres impossible.' });
    await openPage('Paramètres');
    expect(await screen.findByRole('alert')).toHaveTextContent('Lecture des paramètres impossible');
    expect(screen.queryByRole('button', { name: 'Enregistrer les paramètres' })).not.toBeInTheDocument();
    expect(api.saveSettings).not.toHaveBeenCalled();
  });

  it('conserve les deux champs lorsque les changements sont traités dans le même lot', async () => {
    vi.mocked(api.saveSettings).mockImplementation(async settings => settings);
    const user = await openPage('Paramètres');
    const input = await screen.findByRole('textbox', { name: 'Nom de l’espace familial' });
    const currency = screen.getByRole('combobox', { name: 'Devise d’affichage préférée' });
    act(() => {
      fireEvent.change(input, { target: { value: 'Nom et devise modifiés' } });
      fireEvent.change(currency, { target: { value: 'CHF' } });
    });
    await user.click(screen.getByRole('button', { name: 'Enregistrer les paramètres' }));
    await screen.findByText(/Les paramètres ont été enregistrés/);
    expect(api.saveSettings).toHaveBeenCalledWith({ workspace_name: 'Nom et devise modifiés', display_currency: 'CHF' });
  });

  it('limite le nom saisi à la longueur acceptée par le coffre', async () => {
    vi.mocked(api.saveSettings).mockImplementation(async settings => settings);
    const user = await openPage('Paramètres');
    const input = await screen.findByRole('textbox', { name: 'Nom de l’espace familial' });
    await user.clear(input);
    await user.type(input, 'a'.repeat(105));
    await user.click(screen.getByRole('button', { name: 'Enregistrer les paramètres' }));
    await screen.findByText(/Les paramètres ont été enregistrés/);
    expect(api.saveSettings).toHaveBeenCalledWith({ workspace_name: 'a'.repeat(100), display_currency: 'EUR' });
  });
});

describe('Documents', () => {
  it('ouvre au clavier la fiche archivée et retrouve les filtres locaux au retour', async () => {
    const archived = {
      id: 'doc-archive', revision_id: 'doc-r2', original_name: 'Acte archivé.pdf', mime_type: 'application/pdf',
      description: 'Pièce conservée', status: 'archived' as const, size_bytes: 1200, sha256: 'sha',
      added_at: '2026-11-04T10:00:00Z', recorded_at: '2026-11-05T10:00:00Z',
    };
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...emptyDocuments, documents: [archived], versions: [archived] });
    vi.mocked(api.listTreasuryAt).mockResolvedValue({ accounts: [], transactions: [], reconciliations: [], cash_links: [], deposits: [], knowledge_sequence: 0 });
    const user = await openPage('Documents');
    const localSearch = await screen.findByRole('searchbox', { name: 'Rechercher dans les noms et descriptions' });
    await user.type(localSearch, 'Autre pièce');
    expect(screen.queryByRole('region', { name: 'Document Acte archivé.pdf' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Rechercher dans le coffre' }));
    await user.type(screen.getByRole('searchbox', { name: 'Nom, description documentaire ou identifiant' }), archived.id);
    const result = await screen.findByRole('button', { name: 'Afficher la fiche du document' });
    result.focus();
    await user.keyboard('{Enter}');
    expect(await screen.findByRole('region', { name: 'Document Acte archivé.pdf' })).toBeVisible();
    const heading = screen.getByRole('heading', { name: 'Documents', level: 1 });
    expect(heading).toHaveFocus();
    expect(api.openDocumentRevision).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Afficher la bibliothèque' }));
    expect(heading).toHaveFocus();
    expect(screen.getByRole('searchbox', { name: 'Rechercher dans les noms et descriptions' })).toHaveValue('Autre pièce');
  });

  it('importe un original puis exporte une copie avec les chemins choisis', async () => {
    const document = { id: 'doc-1', original_name: 'Acte.pdf', mime_type: 'application/pdf', size_bytes: 1200, sha256: 'sha', added_at: '2026-11-04T10:00:00Z' };
    vi.mocked(api.chooseDocumentImport).mockResolvedValue('/test/source.pdf');
    vi.mocked(api.importDocument).mockResolvedValue(document);
    vi.mocked(api.listDocuments).mockResolvedValueOnce([]).mockResolvedValue([document]);
    const record = { ...document, revision_id: 'doc-r1', description: '', status: 'active' as const, recorded_at: document.added_at };
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValueOnce(emptyDocuments).mockResolvedValue({ ...emptyDocuments, documents: [record], versions: [record], knowledge_sequence: 1 });
    vi.mocked(api.chooseDocumentDestination).mockResolvedValue('/test/copie.pdf');
    vi.mocked(api.exportDocument).mockResolvedValue(undefined);
    vi.mocked(api.exportDocumentRevision).mockResolvedValue(undefined);
    const user = await openPage('Documents');
    await screen.findByText('Votre espace documentaire est vide');
    await user.click(screen.getByRole('button', { name: 'Importer un document' }));
    await screen.findByText('Acte.pdf');
    const exportButton = await screen.findByRole('button', { name: 'Exporter une copie de Acte.pdf' });
    await waitFor(() => expect(exportButton).toBeEnabled());
    await user.click(exportButton);
    await screen.findByText(/Une copie de « Acte.pdf » a été exportée/);
    expect(api.importDocument).toHaveBeenCalledWith('/test/source.pdf');
    expect(api.exportDocumentRevision).toHaveBeenCalledWith('doc-1', 'doc-r1', '/test/copie.pdf');
  });
});

describe('Contexte familial du registre', () => {
  it('masque les contrôles sur la sauvegarde et conserve le contexte de consultation au retour', async () => {
    vi.mocked(api.listRegistry).mockResolvedValue({ ...emptyRegistry, knowledge_sequence: 1, entities: [alice] });
    vi.mocked(api.listRegistryAt).mockResolvedValue({ ...emptyRegistry, entities: [alice] });
    const user = await openPage('Famille');
    await user.selectOptions(screen.getByLabelText('Périmètre de consultation'), alice.id);
    await user.click(screen.getByText('Date et historique', { selector: 'summary' }));
    fireEvent.change(screen.getByLabelText('Date de référence'), { target: { value: '2025-06-30' } });
    await user.selectOptions(screen.getByLabelText('Connaissances disponibles'), '0');
    await waitFor(() => expect(screen.getByLabelText('Connaissances disponibles')).toBeEnabled());

    await openModule(user, 'Sauvegarde et export');
    expect(screen.getByText('La sauvegarde et les exports portent sur l’ensemble du coffre actuel.')).toBeVisible();
    expect(screen.queryByRole('region', { name: 'Contexte patrimonial' })).not.toBeInTheDocument();
    expect(screen.getByText(/Lecture seule historique · séquence 0/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Retour à Famille' }));
    expect(screen.getByLabelText('Périmètre de consultation')).toHaveValue(alice.id);
    expect(screen.getByLabelText('Date de référence')).toHaveValue('2025-06-30');
    expect(screen.getByLabelText('Connaissances disponibles')).toHaveValue('0');

    await openModule(user, 'Paramètres');
    expect(screen.getByRole('region', { name: 'Contexte patrimonial' })).toBeVisible();
    expect(screen.getByText(/Lecture seule historique · séquence 0/)).toBeVisible();
  });

  it('revient aux connaissances actuelles et au périmètre familial si le coffre restauré ne contient pas le membre sélectionné', async () => {
    vi.mocked(api.listRegistry).mockResolvedValueOnce({ ...emptyRegistry, entities: [alice] }).mockResolvedValue(emptyRegistry);
    vi.mocked(api.listRegistryAt).mockResolvedValue({ ...emptyRegistry, entities: [alice] });
    const user = await openPage('Famille');
    await user.selectOptions(screen.getByLabelText('Périmètre de consultation'), alice.id);
    await user.click(screen.getByText('Date et historique', { selector: 'summary' }));
    await user.selectOptions(screen.getByLabelText('Connaissances disponibles'), '0');
    await waitFor(() => expect(screen.getByLabelText('Connaissances disponibles')).toBeEnabled());
    await openModule(user, 'Sauvegarde et export');
    await inspectBackup(user);
    await user.click(screen.getByRole('checkbox', { name: /Créer une sauvegarde de mon état actuel/ }));
    await user.click(screen.getByRole('button', { name: 'Confirmer le remplacement du coffre' }));
    await screen.findByText(/La sauvegarde a été restaurée/);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Retour à Famille' })).toBeEnabled());
    await user.click(screen.getByRole('button', { name: 'Retour à Famille' }));
    expect(screen.getByLabelText('Périmètre de consultation')).toHaveValue('family');
    expect(screen.getByLabelText('Connaissances disponibles')).toHaveValue('current');
    expect(screen.queryByRole('option', { name: alice.display_name })).not.toBeInTheDocument();
  });

  it('transmet le membre et la date globaux au contrôle des attributions', async () => {
    const person = { id: 'alice', revision_id: 'alice-r1', kind: 'person' as const, display_name: 'Alice Martin', first_name: 'Alice', last_name: 'Martin', birth_date: null, residence_country: 'FR', preferred_currency: 'EUR', activity: '', notes: '', archived: false };
    vi.mocked(api.listRegistry).mockResolvedValue({ ...emptyRegistry, entities: [person], knowledge_sequence: 4 });
    vi.mocked(api.getConsolidation).mockResolvedValue({
      context: 'person', person_id: person.id, date: '2025-06-30', knowledge_sequence: 4, engine_version: 'test', status: 'partial',
      gross_eur: '200000.00', debt_eur: '0.00', net_eur: '200000.00', exact_gross: { num: '200000', den: '1' },
      exact_debt: { num: '0', den: '1' }, exact_net: { num: '200000', den: '1' }, global_equity_eur: '0.00',
      gross_is_underlying_complete: false, contributions: [], warnings: [],
    });
    const user = await openPage('Patrimoine');
    await user.selectOptions(screen.getByLabelText('Périmètre de consultation'), person.id);
    await user.click(screen.getByText('Date et historique', { selector: 'summary' }));
    fireEvent.change(screen.getByLabelText('Date de référence'), { target: { value: '2025-06-30' } });
    await user.click(screen.getByRole('button', { name: 'Contrôler les attributions' }));
    await screen.findByText('200000.00 EUR');
    expect(api.getConsolidation).toHaveBeenCalledWith({ context: 'person', person_id: 'alice', date: '2025-06-30', knowledge_sequence: null });
  });

  it('annonce un échec de lecture du registre sans proposer de données fictives à enregistrer', async () => {
    vi.mocked(api.listRegistry).mockRejectedValue({ code: 'database', message: 'Le registre local ne peut pas être lu.' });
    await openPage('Famille');
    expect(await screen.findByRole('alert')).toHaveTextContent('Le registre local ne peut pas être lu');
    expect(screen.queryByRole('button', { name: 'Créer une personne' })).not.toBeInTheDocument();
  });
});

describe('Navigation de l’immobilier', () => {
  const tabs = ['Biens et unités', 'Baux et échéances', 'Paiements et dépenses', 'Indicateurs locatifs'] as const;
  const emptyProperties: PropertySnapshot = { properties: [], units: [], events: [], knowledge_sequence: 0 };
  const emptyRentals: RentalSnapshot = { leases: [], lease_terms: [], lease_term_revisions: [], dues: [], payments: [], allocations: [], expenses: [], knowledge_sequence: 0 };
  const tabButton = (name: (typeof tabs)[number]) => within(screen.getByRole('group', { name: 'Sections immobilières' })).getByRole('button', { name });

  beforeEach(() => {
    vi.mocked(api.listPropertiesAt).mockResolvedValue(emptyProperties);
    vi.mocked(api.listRentalsAt).mockResolvedValue(emptyRentals);
  });

  it.each(tabs)('revient à %s et ouvre Biens et unités depuis le menu', async tab => {
    const user = await openPage('Immobilier et loyers');
    await waitFor(() => expect(tabButton(tab)).toBeEnabled());
    await user.click(tabButton(tab));
    expect(tabButton(tab)).toHaveAttribute('aria-pressed', 'true');
    if (tab === 'Baux et échéances') {
      await user.click(screen.getByRole('button', { name: 'Ouvrir la liste des personnes' }));
    } else {
      await openModule(user, 'Famille');
    }
    await user.click(screen.getByRole('button', { name: 'Retour à Immobilier et loyers' }));
    expect(tabButton(tab)).toHaveAttribute('aria-pressed', 'true');
    await waitFor(() => expect(tabButton(tab)).toBeEnabled());
    await openModule(user, 'Famille');
    await openModule(user, 'Immobilier et loyers');
    expect(tabButton('Biens et unités')).toHaveAttribute('aria-pressed', 'true');
  });

  it('ouvre au clavier l’onglet trouvé et place le focus sur le titre, même dans la rubrique active', async () => {
    const records = [
      ['lease', 'Baux et échéances'], ['lease_terms', 'Baux et échéances'], ['rent_due', 'Baux et échéances'],
      ['rent_payment', 'Paiements et dépenses'], ['rent_allocation', 'Paiements et dépenses'], ['rental_expense', 'Paiements et dépenses'],
      ['rental_unit', 'Biens et unités'], ['property', 'Biens et unités'], ['property_event', 'Biens et unités'],
    ] as const;
    const targets = records.map(([kind], index) => ({ id: `ref-${index}-locative`, label: kind, kind, retired: false }));
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...emptyDocuments, targets });
    vi.mocked(api.listTreasuryAt).mockResolvedValue({ knowledge_sequence: 0, accounts: [], transactions: [], reconciliations: [], cash_links: [], deposits: [] });
    const user = await openPage('Famille');

    for (const [index, [, tab]] of records.entries()) {
      const toggle = screen.getByRole('button', { name: 'Rechercher dans le coffre' });
      await waitFor(() => expect(toggle).toBeEnabled());
      await user.click(toggle);
      const query = screen.getByRole('searchbox', { name: 'Nom, description documentaire ou identifiant' });
      await user.type(query, targets[index].id);
      const result = await screen.findByRole('button', { name: `Ouvrir l’onglet ${tab}` });
      await user.tab();
      expect(result).toHaveFocus();
      await user.keyboard('{Enter}');
      expect(screen.getByRole('heading', { name: 'Immobilier et loyers', level: 1 })).toHaveFocus();
      expect(tabButton(tab)).toHaveAttribute('aria-pressed', 'true');
    }
    expect(screen.getByRole('button', { name: 'Retour à Famille' })).toBeVisible();
  });

  it('ouvre les onglets attendus depuis les deux aides immobilières', async () => {
    const user = await openPage('Immobilier et loyers');
    await waitFor(() => expect(tabButton('Paiements et dépenses')).toBeEnabled());
    await user.click(tabButton('Paiements et dépenses'));
    await user.click(screen.getByRole('button', { name: 'Aide sur les baux et loyers' }));
    let tour = within(await screen.findByRole('dialog', { name: 'Découvrir Patrimoine' }));
    await user.click(tour.getByRole('button', { name: 'Ouvrir les baux et échéances' }));
    expect(tabButton('Baux et échéances')).toHaveAttribute('aria-pressed', 'true');
    await waitFor(() => expect(tabButton('Baux et échéances')).toBeEnabled());
    await user.click(screen.getByRole('button', { name: 'Aide sur cette rubrique' }));
    tour = within(await screen.findByRole('dialog', { name: 'Découvrir Patrimoine' }));
    await user.click(tour.getByRole('button', { name: 'Ouvrir l’immobilier' }));
    expect(tabButton('Biens et unités')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Retour à Tableau de bord' })).toBeInTheDocument();
  });
});

describe('Compatibilité des sauvegardes', () => {
  it('annonce la mise à niveau d’une ancienne archive avant confirmation', async () => {
    vi.mocked(api.getStatus).mockResolvedValue({ ...status, schema_version: 2 });
    await prepareRestore();
    expect(screen.getByText(/Cette archive utilise le schéma/)).toHaveTextContent('schéma 1');
    expect(screen.getByText(/Cette archive utilise le schéma/)).toHaveTextContent('schéma 2');
    expect(api.activateRestore).not.toHaveBeenCalled();
  });
});
