import { useEffect, useState } from 'react';
import { Loader2, AlertCircle } from 'lucide-react';
import { DetaineeDraft, Disp, Establishment, RulesNational } from './types';
import { ActiveView, TopBar } from './components/TopBar';
import { Footer } from './components/Footer';
import { EstablishmentsView } from './components/EstablishmentsView';
import { DispView } from './components/DispView';
import { RulesView } from './components/RulesView';

export default function App() {
  const [activeView, setActiveView] = useState<ActiveView>('etablissements');
  const [establishments, setEstablishments] = useState<Establishment[]>([]);
  const [disps, setDisps] = useState<Disp[]>([]);
  const [rules, setRules] = useState<RulesNational | null>(null);
  const [selectedDisp, setSelectedDisp] = useState('ALL');
  const [draft, setDraft] = useState<DetaineeDraft>({ nom: '', prenom: '', ecrou: '' });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function loadData() {
      try {
        const [estRes, dispRes, rulesRes] = await Promise.all([
          fetch('./data/establishments.json'),
          fetch('./data/disps.json'),
          fetch('./data/rules_national.json'),
        ]);

        if (!estRes.ok || !dispRes.ok || !rulesRes.ok) {
          throw new Error('Impossible de charger les données open data locales.');
        }

        const [estData, dispData, rulesData] = (await Promise.all([
          estRes.json(),
          dispRes.json(),
          rulesRes.json(),
        ])) as [Establishment[], Disp[], RulesNational];

        if (!cancelled) {
          setEstablishments(estData);
          setDisps(dispData);
          setRules(rulesData);
          setLoading(false);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Erreur de chargement inconnue.');
          setLoading(false);
        }
      }
    }
    loadData();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleFilterByDisp = (dispCode: string) => {
    setSelectedDisp(dispCode);
    setActiveView('etablissements');
  };

  const isSplitViewport = activeView === 'etablissements';

  return (
    <div
      className={`flex flex-col bg-canvas text-ink ${
        isSplitViewport ? 'min-h-screen lg:h-screen lg:overflow-hidden' : 'min-h-screen'
      }`}
    >
      <TopBar
        activeView={activeView}
        onChangeView={setActiveView}
        totalCount={establishments.length}
        dispCount={disps.length}
      />

      <main className={`flex-1 ${isSplitViewport ? 'min-h-0 flex flex-col lg:overflow-hidden' : ''}`}>
        {loading ? (
          <div className="flex h-full min-h-[50vh] items-center justify-center gap-2 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin text-slateaccent" />
            <span>Chargement de l&apos;annuaire officiel…</span>
          </div>
        ) : error ? (
          <div className="mx-auto mt-12 max-w-md rounded-xl border border-red-200 bg-red-50 p-4 text-center">
            <AlertCircle className="mx-auto h-5 w-5 text-red-600" />
            <p className="mt-2 text-sm font-medium text-red-900">{error}</p>
            <p className="mt-1 text-xs text-red-700">
              Vérifiez que les fichiers JSON sont présents dans <code>public/data/</code>.
            </p>
          </div>
        ) : activeView === 'etablissements' ? (
          <div className="min-h-0 flex-1 lg:overflow-hidden">
            <EstablishmentsView
              establishments={establishments}
              disps={disps}
              selectedDisp={selectedDisp}
              onChangeDisp={setSelectedDisp}
              draft={draft}
              onChangeDraft={setDraft}
            />
          </div>
        ) : activeView === 'disp' ? (
          <DispView
            disps={disps}
            establishments={establishments}
            onFilterByDisp={handleFilterByDisp}
          />
        ) : (
          <RulesView rules={rules} />
        )}
      </main>

      <Footer updatedAt={rules?.updated_at} />
    </div>
  );
}
