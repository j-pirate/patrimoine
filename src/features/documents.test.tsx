import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../services/api';
import type { DocumentLibrarySnapshot, DocumentRecord } from '../services/documents-types';
import type { ViewContext } from './registry-ui';
import DocumentsPage from './documents';

vi.mock('../services/api', async importOriginal => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return { ...actual, api: Object.fromEntries(Object.keys(actual.api).map(key => [key, vi.fn()])) };
});
const current: DocumentRecord = { id: 'document', revision_id: 'document-r2', original_name: 'Contrat.pdf', mime_type: 'application/pdf', description: 'Pièce signée du bail', status: 'active' as const, sha256: 'current-sha', size_bytes: 1250, added_at: '2026-01-02T10:00:00Z', recorded_at: '2026-02-02T10:00:00Z' };
const old: DocumentRecord = { ...current, revision_id: 'document-r1', original_name: 'Ancien.pdf', description: 'Ancien original conservé', sha256: 'old-sha', recorded_at: '2026-01-02T10:00:00Z' };
const library: DocumentLibrarySnapshot = {
  documents: [current], versions: [old, current], knowledge_sequence: 42,
  targets: [{ id: 'lease', kind: 'lease', label: 'Bail des Lilas', retired: false }, { id: 'asset', kind: 'asset', label: 'Appartement des Lilas', retired: false }, { id: 'person', kind: 'entity', label: 'Alice', retired: false }, { id: 'retired', kind: 'debt_contract', label: 'Ancien prêt', retired: true }],
  links: [{ id: 'link-lease', revision_id: 'link-lease-r', document_id: current.id, target_object_id: 'lease', role: 'Contrat de location', valid_from: '2026-01-01', valid_to: null }, { id: 'link-asset', revision_id: 'link-asset-r', document_id: current.id, target_object_id: 'asset', role: 'Justificatif du bien', valid_from: '2026-04-01', valid_to: null }],
};
const context: ViewContext = { personId: null, date: '2026-03-31', knowledgeSequence: null };
const empty: DocumentLibrarySnapshot = { documents: [], versions: [], links: [], targets: [], knowledge_sequence: 0 };
function props(view = context) { return { context: view, onChanged: vi.fn().mockResolvedValue(undefined), onBusyChange: vi.fn() }; }
async function open(view = context) {
  const p = props(view); const result = render(<DocumentsPage {...p} />); const user = userEvent.setup();
  await screen.findByRole('heading', { name: 'Documents du coffre' });
  return { user, ...result, p };
}
const documentCard = () => screen.getByRole('region', { name: 'Document Contrat.pdf' });
const reason = () => screen.getByLabelText('Motif de la modification documentaire');
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.listDocumentLibraryAt).mockResolvedValue(library);
  vi.mocked(api.importDocument).mockResolvedValue({ id: current.id, original_name: current.original_name, mime_type: current.mime_type, size_bytes: current.size_bytes, sha256: current.sha256, added_at: current.added_at });
  vi.mocked(api.saveDocumentMetadata).mockResolvedValue(current);
  vi.mocked(api.replaceDocument).mockResolvedValue(current);
  vi.mocked(api.saveDocumentLink).mockResolvedValue(library.links[0]);
  vi.mocked(api.removeDocumentLink).mockResolvedValue(undefined);
  vi.mocked(api.openDocumentRevision).mockResolvedValue(undefined);
  vi.mocked(api.exportDocumentRevision).mockResolvedValue(undefined);
});

describe('Bibliothèque documentaire et versions', () => {
  it('isole la fiche archivée et retrouve les filtres et le brouillon en revenant à la bibliothèque', async () => {
    const archived: DocumentRecord = { ...current, id: 'archive', original_name: 'Bail archivé.pdf', status: 'archived' };
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, documents: [current, archived] });
    const { user, rerender, p } = await open();
    await user.click(screen.getByRole('button', { name: 'Modifier la description ou le statut' }));
    await user.clear(screen.getByLabelText('Description du document'));
    await user.type(screen.getByLabelText('Description du document'), 'Brouillon à reprendre');
    await user.type(screen.getByRole('searchbox', { name: 'Rechercher dans les noms et descriptions' }), 'Contrat');

    const onClearDocument = () => rerender(<DocumentsPage {...p} />);
    rerender(<DocumentsPage {...p} selectedDocumentId={archived.id} onClearDocument={onClearDocument} />);
    const card = screen.getByRole('region', { name: `Document ${archived.original_name}` });
    expect(within(card).getByText('Archivé')).toBeVisible();
    expect(screen.queryByRole('region', { name: `Document ${current.original_name}` })).not.toBeInTheDocument();
    expect(api.openDocumentRevision).not.toHaveBeenCalled();
    expect(screen.queryByLabelText('Description du document')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Afficher la bibliothèque' }));
    expect(screen.getByRole('searchbox', { name: 'Rechercher dans les noms et descriptions' })).toHaveValue('Contrat');
    expect(documentCard()).toBeVisible();
    expect(screen.queryByRole('region', { name: `Document ${archived.original_name}` })).not.toBeInTheDocument();
    expect(screen.getByLabelText('Description du document')).toHaveValue('Brouillon à reprendre');
  });

  it('consulte la révision retirée à K, permet la copie et signale son absence à K=0', async () => {
    const historical: DocumentRecord = { ...old, status: 'deleted' };
    vi.mocked(api.listDocumentLibraryAt).mockImplementation(async k => k === 0 ? empty : {
      ...library, knowledge_sequence: 4, documents: [historical], versions: [historical],
    });
    vi.mocked(api.chooseDocumentDestination).mockResolvedValue('/test/copie.pdf');
    const p = props({ ...context, knowledgeSequence: 4 });
    const user = userEvent.setup();
    const onClearDocument = vi.fn();
    const { rerender } = render(<DocumentsPage {...p} selectedDocumentId={historical.id} onClearDocument={onClearDocument} />);
    const card = await screen.findByRole('region', { name: `Document ${historical.original_name}` });
    expect(within(card).getByText('Retiré du classement')).toBeVisible();
    expect(within(card).getByRole('button', { name: 'Rétablir le document' })).toBeDisabled();
    await user.click(within(card).getByRole('button', { name: `Exporter une copie de ${historical.original_name}` }));
    expect(api.exportDocumentRevision).toHaveBeenCalledExactlyOnceWith(historical.id, historical.revision_id, '/test/copie.pdf');

    rerender(<DocumentsPage {...p} context={{ ...context, knowledgeSequence: 0 }} selectedDocumentId={historical.id} onClearDocument={onClearDocument} />);
    expect(await screen.findByText('Ce document est absent de l’état du coffre consulté.')).toBeVisible();
    expect(card).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Afficher la bibliothèque' }));
    expect(onClearDocument).toHaveBeenCalledOnce();
    expect(api.saveDocumentMetadata).not.toHaveBeenCalled();
  });

  it('retrouve la confirmation de retrait liée à une autre pièce au retour dans la bibliothèque', async () => {
    const archived: DocumentRecord = { ...current, id: 'archive', original_name: 'Bail archivé.pdf', status: 'archived' };
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, documents: [current, archived] });
    const { user, rerender, p } = await open();
    const link = screen.getByRole('row', { name: /Bail des Lilas/ });
    await user.click(within(link).getByRole('button', { name: 'Retirer l’association' }));
    await user.type(screen.getByLabelText('Motif du retrait de l’association'), 'Motif à reprendre');

    const onClearDocument = () => rerender(<DocumentsPage {...p} />);
    rerender(<DocumentsPage {...p} selectedDocumentId={archived.id} onClearDocument={onClearDocument} />);
    expect(screen.queryByRole('region', { name: 'Retirer une association documentaire' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Afficher la bibliothèque' }));
    expect(screen.getByLabelText('Motif du retrait de l’association')).toHaveValue('Motif à reprendre');
    expect(api.removeDocumentLink).not.toHaveBeenCalled();
  });

  it('importe les octets choisis avec leur description puis relit la bibliothèque', async () => {
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValueOnce(empty).mockResolvedValue(library);
    vi.mocked(api.chooseDocumentImport).mockResolvedValue('/test/source.pdf');
    const { user, p } = await open();
    await screen.findByText('Votre espace documentaire est vide');
    await user.click(screen.getByText('Ajouter une description à l’import'));
    await user.type(screen.getByLabelText('Description du document à importer (facultative)'), 'Document signé et original');
    await user.click(screen.getByRole('button', { name: 'Importer un document' }));
    await screen.findByRole('heading', { name: current.original_name });
    expect(api.importDocument).toHaveBeenCalledExactlyOnceWith('/test/source.pdf', 'Document signé et original');
    expect(p.onChanged).toHaveBeenCalledOnce();
    expect(screen.getByLabelText('Description du document à importer (facultative)')).toHaveValue('');
    expect(screen.getByText('Le document a été importé dans le coffre.')).toBeVisible();
  });

  it('conserve le chemin natif direct pour un import sans description et respecte une annulation', async () => {
    vi.mocked(api.chooseDocumentImport).mockResolvedValueOnce(null).mockResolvedValue('/test/source.pdf');
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Importer un document' }));
    await screen.findByText('Choix de fichier annulé ; la saisie est conservée.');
    expect(api.importDocument).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Importer un document' }));
    await waitFor(() => expect(api.importDocument).toHaveBeenCalledExactlyOnceWith('/test/source.pdf'));
  });

  it('ouvre uniquement la révision demandée et exporte les octets d’une ancienne version', async () => {
    vi.mocked(api.chooseDocumentDestination).mockResolvedValue('/test/ancien-original.pdf');
    const { user } = await open();
    await user.click(within(documentCard()).getByRole('button', { name: 'Ouvrir le document' }));
    await screen.findByText('L’ouverture a été demandée à l’application par défaut.');
    expect(api.openDocumentRevision).toHaveBeenCalledExactlyOnceWith('document', 'document-r2');
    await user.click(screen.getByText('Versions antérieures de ce document'));
    await user.click(screen.getByRole('button', { name: 'Exporter cette version' }));
    await screen.findByText('Une copie de « Ancien.pdf » a été exportée.');
    expect(api.chooseDocumentDestination).toHaveBeenCalledWith('Ancien.pdf');
    expect(api.exportDocumentRevision).toHaveBeenCalledExactlyOnceWith('document', 'document-r1', '/test/ancien-original.pdf');
  });

  it('exporte la version courante avec le libellé natif conservé', async () => {
    vi.mocked(api.chooseDocumentDestination).mockResolvedValue('/test/copie.pdf');
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Exporter une copie de Contrat.pdf' }));
    await screen.findByText('Une copie de « Contrat.pdf » a été exportée.');
    expect(api.exportDocumentRevision).toHaveBeenCalledExactlyOnceWith('document', 'document-r2', '/test/copie.pdf');
  });

  it('remplace l’original avec la révision attendue et garde la saisie après conflit', async () => {
    vi.mocked(api.chooseDocumentReplacement).mockResolvedValue('/test/nouveau.pdf');
    vi.mocked(api.replaceDocument).mockRejectedValue({ message: 'Cette révision a déjà été remplacée.' });
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Remplacer l’original' }));
    await user.clear(screen.getByLabelText('Description du document'));
    await user.type(screen.getByLabelText('Description du document'), 'Nouvelle pièce signée');
    await user.type(reason(), 'Remplacement avec signature finale');
    await user.click(screen.getByRole('button', { name: 'Choisir et enregistrer le nouvel original' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Cette révision a déjà été remplacée.');
    expect(api.replaceDocument).toHaveBeenCalledExactlyOnceWith({ id: 'document', expected_revision_id: 'document-r2', reason: 'Remplacement avec signature finale', description: 'Nouvelle pièce signée' }, '/test/nouveau.pdf');
    expect(screen.getByLabelText('Description du document')).toHaveValue('Nouvelle pièce signée');
    expect(reason()).toHaveValue('Remplacement avec signature finale');
    expect(api.saveDocumentMetadata).not.toHaveBeenCalled();
  });

  it('DOCU-04 compare les versions puis actualise volontairement la source sans perdre la saisie', async () => {
    const updated = { ...current, revision_id: 'document-r3', description: 'Description corrigée ailleurs', status: 'archived' as const };
    vi.mocked(api.saveDocumentMetadata).mockRejectedValueOnce({ code: 'conflict', message: 'Révision périmée.' }).mockResolvedValue(updated);
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Modifier la description ou le statut' }));
    await user.clear(screen.getByLabelText('Description du document'));
    await user.type(screen.getByLabelText('Description du document'), 'Mon brouillon conservé');
    await user.type(reason(), 'Correction après comparaison');
    await user.click(screen.getByRole('button', { name: 'Enregistrer la description et le statut' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Révision périmée.');
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, documents: [updated] });
    await user.click(screen.getByRole('button', { name: 'Recharger la bibliothèque' }));
    const comparison = await screen.findByRole('region', { name: 'Comparer les versions documentaires' });
    expect(within(comparison).getByText('document-r2')).toBeVisible();
    expect(within(comparison).getByText('document-r3')).toBeVisible();
    expect(within(comparison).getByText('Description corrigée ailleurs')).toBeVisible();
    expect(within(comparison).getByText('Mon brouillon conservé')).toBeVisible();
    expect(screen.getByLabelText('Description du document')).toHaveValue('Mon brouillon conservé');
    expect(reason()).toHaveValue('Correction après comparaison');
    expect(screen.getByRole('button', { name: 'Enregistrer la description et le statut' })).toBeDisabled();
    expect(api.saveDocumentMetadata).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole('button', { name: 'Reprendre sur cette version en conservant ma saisie' }));
    expect(screen.queryByRole('region', { name: 'Comparer les versions documentaires' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Enregistrer la description et le statut' }));
    await waitFor(() => expect(api.saveDocumentMetadata).toHaveBeenLastCalledWith({ id: current.id, expected_revision_id: 'document-r3', description: 'Mon brouillon conservé', status: 'active' as const, reason: 'Correction après comparaison', confirmed: false }));
  });

  it('DOCU-04 compare l’empreinte remplacée et adopte sa révision seulement après choix explicite', async () => {
    const updated = { ...current, revision_id: 'document-r3', original_name: 'Original-actualisé.pdf', sha256: 'new-sha' };
    vi.mocked(api.chooseDocumentReplacement).mockResolvedValue('/test/remplacement.pdf');
    vi.mocked(api.replaceDocument).mockRejectedValueOnce({ code: 'conflict', message: 'Original périmé.' }).mockResolvedValue(updated);
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Remplacer l’original' }));
    await user.type(reason(), 'Remplacement motivé');
    await user.click(screen.getByRole('button', { name: 'Choisir et enregistrer le nouvel original' }));
    await screen.findByRole('alert');
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, documents: [updated] });
    await user.click(screen.getByRole('button', { name: 'Recharger la bibliothèque' }));
    const comparison = await screen.findByRole('region', { name: 'Comparer les versions documentaires' });
    expect(within(comparison).getByText('current-sha')).toBeVisible();
    expect(within(comparison).getByText('new-sha')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Choisir et enregistrer le nouvel original' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Reprendre sur cette version en conservant ma saisie' }));
    await user.click(screen.getByRole('button', { name: 'Choisir et enregistrer le nouvel original' }));
    await waitFor(() => expect(api.replaceDocument).toHaveBeenLastCalledWith({ id: current.id, expected_revision_id: 'document-r3', description: current.description, reason: 'Remplacement motivé' }, '/test/remplacement.pdf'));
  });

  it('DOCU-04 compare aussi la source d’une association et conserve rôle, dates et motif', async () => {
    const updated = { ...library.links[0], revision_id: 'link-r2', role: 'Rôle corrigé ailleurs', valid_to: '2027-01-01' };
    vi.mocked(api.saveDocumentLink).mockRejectedValueOnce({ code: 'conflict', message: 'Association périmée.' }).mockResolvedValue(updated);
    const { user } = await open();
    await user.click(within(screen.getByRole('row', { name: /Bail des Lilas/ })).getByRole('button', { name: 'Modifier l’association' }));
    await user.clear(screen.getByLabelText('Rôle de l’association (facultatif)'));
    await user.type(screen.getByLabelText('Rôle de l’association (facultatif)'), 'Mon rôle conservé');
    await user.type(reason(), 'Qualification contrôlée');
    await user.click(screen.getByRole('button', { name: 'Enregistrer l’association documentaire' }));
    await screen.findByRole('alert');
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, links: [updated] });
    await user.click(screen.getByRole('button', { name: 'Recharger la bibliothèque' }));
    const comparison = await screen.findByRole('region', { name: 'Comparer les versions documentaires' });
    expect(within(comparison).getByText('link-lease-r')).toBeVisible();
    expect(within(comparison).getByText('link-r2')).toBeVisible();
    expect(within(comparison).getByText('Rôle corrigé ailleurs')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Enregistrer l’association documentaire' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Reprendre sur cette version en conservant ma saisie' }));
    await user.click(screen.getByRole('button', { name: 'Enregistrer l’association documentaire' }));
    await waitFor(() => expect(api.saveDocumentLink).toHaveBeenLastCalledWith({ id: updated.id, expected_revision_id: 'link-r2', document_id: current.id, target_object_id: updated.target_object_id, role: 'Mon rôle conservé', valid_from: '2026-01-01', valid_to: null, reason: 'Qualification contrôlée' }));
  });

  it('annonce un échec différé du lecteur externe et désabonne l’écoute à la fermeture', async () => {
    let fail!: Parameters<typeof api.onDocumentOpenFailed>[0];
    const unlisten = vi.fn();
    vi.mocked(api.onDocumentOpenFailed).mockImplementation(async listener => { fail = listener; return unlisten; });
    const { user, unmount } = await open();
    await user.click(screen.getByRole('button', { name: 'Ouvrir le document' }));
    await screen.findByText('L’ouverture a été demandée à l’application par défaut.');
    act(() => fail({ code: 'external_app', message: 'Le lecteur a refusé le fichier.' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Le lecteur a refusé le fichier.');
    unmount();
    expect(unlisten).toHaveBeenCalledOnce();
  });

  it('REG-03 conserve l’import confirmé si la relecture échoue', async () => {
    vi.mocked(api.chooseDocumentImport).mockResolvedValue('/test/source.pdf');
    const { user, p } = await open();
    p.onChanged.mockRejectedValue(new Error('Lecture indisponible après écriture'));
    await user.click(screen.getByRole('button', { name: 'Importer un document' }));
    await screen.findByText(/Le document a été importé dans le coffre.*L’affichage n’a pas pu être actualisé/i);
    expect(api.importDocument).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Importer un document' })).toBeEnabled();
  });

  it('exige une confirmation pour retirer le document sans retirer ses autres associations', async () => {
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValueOnce(library).mockResolvedValue({ ...library, documents: [{ ...current, revision_id: 'document-r3', status: 'deleted' }] });
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Supprimer le document' }));
    await user.type(reason(), 'Pièce remplacée, conservation de son historique');
    const save = screen.getByRole('button', { name: 'Enregistrer la description et le statut' });
    expect(save).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: 'Confirmer le retrait du document du classement courant' }));
    await user.click(save);
    await screen.findByText('Aucun document ne correspond aux filtres.');
    expect(api.saveDocumentMetadata).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ id: 'document', expected_revision_id: 'document-r2', status: 'deleted', confirmed: true }));
    expect(api.removeDocumentLink).not.toHaveBeenCalled();
    await user.click(screen.getByText('Filtres d’association et de statut'));
    await user.selectOptions(screen.getByLabelText('Statut des documents'), '');
    await screen.findByRole('heading', { name: current.original_name });
    expect(screen.getByRole('button', { name: 'Rétablir le document' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Remplacer l’original' })).toBeDisabled();
    expect(screen.getByRole('row', { name: /Bail des Lilas/ })).toBeVisible();
  });

  it('archive par une révision motivée en gardant la description exacte', async () => {
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Modifier la description ou le statut' }));
    await user.selectOptions(screen.getByLabelText('Nouveau statut du document'), 'archived');
    await user.type(reason(), 'Classement du dossier terminé');
    await user.click(screen.getByRole('button', { name: 'Enregistrer la description et le statut' }));
    await waitFor(() => expect(api.saveDocumentMetadata).toHaveBeenCalledExactlyOnceWith({ id: 'document', expected_revision_id: 'document-r2', reason: 'Classement du dossier terminé', description: current.description, status: 'archived', confirmed: false }));
  });

  it('associe la même pièce à un autre objet avec dates et valeurs nulles explicites', async () => {
    const { user } = await open();
    await user.click(screen.getByRole('button', { name: 'Associer un objet' }));
    expect(screen.getByLabelText('Début de l’association')).toBeRequired();
    expect(screen.getByLabelText('Début de l’association')).toHaveValue(context.date);
    const editor = screen.getByRole('region', { name: 'Association documentaire' });
    expect(within(editor).queryByRole('option', { name: /Ancien prêt/ })).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Objet métier à associer'), 'person');
    fireEvent.change(screen.getByLabelText('Début de l’association'), { target: { value: '2026-03-01' } });
    await user.type(reason(), 'Pièce partagée avec la personne');
    await user.click(screen.getByRole('button', { name: 'Enregistrer l’association documentaire' }));
    await waitFor(() => expect(api.saveDocumentLink).toHaveBeenCalledExactlyOnceWith({ id: null, expected_revision_id: null, reason: 'Pièce partagée avec la personne', document_id: 'document', target_object_id: 'person', role: null, valid_from: '2026-03-01', valid_to: null }));
    expect(api.importDocument).not.toHaveBeenCalled();
  });

  it('corrige un rôle sans déplacer une association vers un autre objet', async () => {
    const { user } = await open();
    await user.click(within(screen.getByRole('row', { name: /Bail des Lilas/ })).getByRole('button', { name: 'Modifier l’association' }));
    expect(screen.getByLabelText('Objet métier à associer')).toBeDisabled();
    await user.clear(screen.getByLabelText('Rôle de l’association (facultatif)'));
    await user.type(screen.getByLabelText('Rôle de l’association (facultatif)'), 'Annexe de bail signée');
    await user.type(reason(), 'Qualification du rôle');
    await user.click(screen.getByRole('button', { name: 'Enregistrer l’association documentaire' }));
    await waitFor(() => expect(api.saveDocumentLink).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ id: 'link-lease', expected_revision_id: 'link-lease-r', target_object_id: 'lease', role: 'Annexe de bail signée' })));
  });

  it('retire seulement l’association choisie avec son motif et sa révision', async () => {
    const { user } = await open();
    const trigger = within(screen.getByRole('row', { name: /Bail des Lilas/ })).getByRole('button', { name: 'Retirer l’association' });
    await user.click(trigger);
    expect(screen.getByRole('region', { name: 'Retirer une association documentaire' })).toHaveFocus();
    await user.type(screen.getByLabelText('Motif du retrait de l’association'), 'Association devenue inutile');
    await user.click(screen.getByRole('button', { name: 'Confirmer le retrait de l’association' }));
    await screen.findByText('L’association a été retirée ; le document et ses autres associations sont conservés.');
    expect(api.removeDocumentLink).toHaveBeenCalledExactlyOnceWith('link-lease', 'link-lease-r', 'Association devenue inutile');
    expect(api.saveDocumentMetadata).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Importer un document' })).toBeEnabled());
  });

  it('REG-05 restaure le focus après annulation et identifie une cible retirée', async () => {
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValue({ ...library, targets: library.targets.map(target => target.id === 'lease' ? { ...target, retired: true } : target) });
    const { user } = await open();
    const row = screen.getByRole('row', { name: /Bail des Lilas · retiré/ });
    const trigger = within(row).getByRole('button', { name: 'Retirer l’association' });
    await user.click(trigger);
    expect(screen.getByRole('region', { name: 'Retirer une association documentaire' })).toHaveFocus();
    await user.click(screen.getByRole('button', { name: 'Conserver l’association' }));
    await waitFor(() => expect(trigger).toHaveFocus());
    expect(api.removeDocumentLink).not.toHaveBeenCalled();
  });

  it('filtre les associations sur leur période civile sans masquer leur source dans la bibliothèque', async () => {
    const { user, rerender, p } = await open();
    expect(screen.getByText('Hors de la période choisie')).toBeVisible();
    await user.click(screen.getByText('Filtres d’association et de statut'));
    await user.selectOptions(screen.getByLabelText('Type d’objet associé à la date'), 'asset');
    await screen.findByText('Aucun document ne correspond aux filtres.');
    rerender(<DocumentsPage {...p} context={{ ...context, date: '2026-05-01' }} />);
    await screen.findByRole('heading', { name: current.original_name });
    expect(api.listDocumentLibraryAt).toHaveBeenCalledTimes(1);
  });

  it('garde K=0 en lecture seule et permet l’export d’une version connue en consultation historique', async () => {
    vi.mocked(api.listDocumentLibraryAt).mockResolvedValueOnce(empty);
    vi.mocked(api.chooseDocumentDestination).mockResolvedValue('/test/copie.pdf');
    const { user, rerender, p } = await open({ ...context, knowledgeSequence: 0 });
    expect(api.listDocumentLibraryAt).toHaveBeenCalledExactlyOnceWith(0);
    expect(screen.getByRole('button', { name: 'Importer un document' })).toBeDisabled();
    expect(screen.getByText('Votre espace documentaire est vide')).toBeVisible();
    rerender(<DocumentsPage {...p} context={{ ...context, knowledgeSequence: 42 }} />);
    await screen.findByRole('heading', { name: current.original_name });
    expect(screen.getByRole('button', { name: 'Supprimer le document' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Associer un objet' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Exporter une copie de Contrat.pdf' }));
    await waitFor(() => expect(api.exportDocumentRevision).toHaveBeenCalledExactlyOnceWith('document', 'document-r2', '/test/copie.pdf'));
    expect(api.saveDocumentMetadata).not.toHaveBeenCalled();
  });

  it('efface le snapshot courant si le chargement d’un autre K échoue', async () => {
    const { rerender, p } = await open();
    expect(screen.getByRole('heading', { name: current.original_name })).toBeVisible();
    vi.mocked(api.listDocumentLibraryAt).mockRejectedValue({ message: 'Connaissances indisponibles.' });
    rerender(<DocumentsPage {...p} context={{ ...context, knowledgeSequence: 99 }} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Connaissances indisponibles.');
    expect(screen.queryByRole('heading', { name: current.original_name })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Importer un document' })).not.toBeInTheDocument();
  });

  it('ignore une ancienne réponse documentaire arrivée après le snapshot demandé ensuite', async () => {
    const { rerender, p } = await open();
    let resolveOld!: (value: DocumentLibrarySnapshot) => void;
    vi.mocked(api.listDocumentLibraryAt).mockImplementation(k => k === 1 ? new Promise(resolve => { resolveOld = resolve; }) : Promise.resolve({ ...empty, knowledge_sequence: k ?? 0 }));
    rerender(<DocumentsPage {...p} context={{ ...context, knowledgeSequence: 1 }} />);
    await waitFor(() => expect(api.listDocumentLibraryAt).toHaveBeenCalledWith(1));
    rerender(<DocumentsPage {...p} context={{ ...context, knowledgeSequence: 2 }} />);
    await screen.findByText('Votre espace documentaire est vide');
    await act(async () => { resolveOld(library); });
    expect(screen.queryByRole('heading', { name: current.original_name })).not.toBeInTheDocument();
  });
});
