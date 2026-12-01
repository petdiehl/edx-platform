import { useEffect, useState } from "react";

const codespacesApi = window.location.hostname.replace(
  /-5173(?=\.app\.github\.dev$)/,
  "-8000",
);
const API =
  import.meta.env.VITE_CORE_API_URL ??
  (codespacesApi.endsWith(".app.github.dev")
    ? `https://${codespacesApi}`
    : "http://localhost:8000");

type ModuleId = "overview" | "thermo" | "steel" | "forge" | "failure" | "governance";
type ApiError = { detail?: string; error?: string; limit?: string; allowed?: unknown };
type ThermalBatch = {
  batch_id: string;
  furnace_id: string;
  recipe_id: string;
  steel_grade: string;
  mass_kg: number;
  austenitizing_temperature_c: number;
  soak_time_min: number;
  energy_kwh: number;
  measured_hardness_hrc: number | null;
  quality_status: string;
};
type ThermalAnalysis = {
  batch_count: number;
  approved_batch_count: number;
  rework_or_scrap_rate_percent: number;
  specific_energy_kwh_kg: number;
  energy_cost_per_approved_kg_brl: number | null;
  average_soak_time_min: number;
  deviations: { batch_id: string; reasons: string[] }[];
  batch_metrics: { batch_id: string; specific_energy_kwh_kg: number }[];
};
type RecipeParameters = {
  austenitizing_temperature_k: number;
  soak_time_min: number;
  cooling_temperature_k: number;
  tempering_temperature_k: number;
  tempering_duration_s: number;
  celsius_constant: number;
  density_kg_m3: number;
  specific_heat_j_kg_k: number;
  conductivity_w_m_k: number;
  dx_m: number;
  dt_s: number;
  convection_coefficient_w_m2_k: number;
  ambient_temperature_k: number;
  emissivity: number;
  geometry: "plate" | "cylinder";
};
type SteelCandidate = {
  material_id: string;
  hardness_hrc: number | null;
  service_temperature_c: number | null;
  piece_mass_kg: number | null;
  cost_brl_kg: number | null;
  toughness_mpa_m05: number | null;
  conductivity_w_m_k: number | null;
  hot_hardness_hrc: number | null;
  restrictions: string[];
  score?: number | null;
  estimated_cost_per_piece_brl?: number | null;
  unknown_properties?: string[];
  rankable?: boolean;
  eligible?: boolean;
  exclusion_reasons?: string[];
};
type ForgeTool = {
  tool_id: string;
  material: string;
  hardness_hrc: number;
  hardness_pa: number;
  tool_cost_brl: number;
  billet_temperature_c: number;
  archard_coefficient: number;
  normal_load_n: number;
  sliding_distance_per_stroke_m: number;
  allowable_wear_volume_m3: number;
  hot_hardness_retention: number;
};
type GovernanceData = {
  models?: { model_id: string; version: string; name: string; reference: string }[];
  receipts?: Record<string, unknown>[];
  datasets?: Record<string, unknown>[];
};

const modules: { id: ModuleId; number: string; label: string }[] = [
  { id: "overview", number: "00", label: "Visão operacional" },
  { id: "thermo", number: "01", label: "ThermoAI · Energia" },
  { id: "steel", number: "02", label: "SteelAI · Materiais" },
  { id: "forge", number: "03", label: "ForgeAI · Ferramentas" },
  { id: "failure", number: "04", label: "FailureAI · Falhas" },
  { id: "governance", number: "05", label: "Governança do Core" },
];

async function apiRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API}${path}`, init);
  const body = await response.json().catch(() => ({} as ApiError));
  if (!response.ok) {
    const problem = body as ApiError;
    if (problem.error === "out_of_domain") {
      throw new Error(
        `Bloqueado — extrapolação: ${problem.detail ?? "fora do domínio"} · ${problem.limit ?? ""} · permitido: ${JSON.stringify(problem.allowed)}`,
      );
    }
    throw new Error(problem.detail ?? `Falha na API (${response.status})`);
  }
  return body as T;
}

function App() {
  const [active, setActive] = useState<ModuleId>("overview");
  const [tenantId, setTenantId] = useState("TENANT-DEMO");
  const [plantId, setPlantId] = useState("PLANTA-DEMO");
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let mounted = true;
    fetch(`${API}/v1/models`)
      .then((response) => {
        if (mounted) setApiOnline(response.ok);
      })
      .catch(() => {
        if (mounted) setApiOnline(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const selected = modules.find((item) => item.id === active) ?? modules[0];
  return (
    <div className="portal-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" onClick={() => setActive("overview")}>
          <span className="brand-mark">EDX</span>
          <span><strong>METALLURGICAL</strong><small>DECISION PLATFORM</small></span>
        </a>
        <div className="section-caption">PLATAFORMA INDUSTRIAL</div>
        <nav className="main-nav" aria-label="Módulos industriais">
          {modules.map((item) => (
            <button
              className={`nav-item ${active === item.id ? "active" : ""}`}
              key={item.id}
              onClick={() => setActive(item.id)}
            >
              <span className="nav-index">{item.number}</span><span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={`status-dot ${apiOnline ? "online" : apiOnline === false ? "offline" : ""}`} />
          <span>{apiOnline ? "Core API conectado" : apiOnline === false ? "Core API indisponível" : "Verificando Core API"}</span>
          <small>EDX CORE · REGISTRY CONTROLADO</small>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">EDX PLATFORM <span>/</span> {selected.label.toUpperCase()}</div>
          <div className="topbar-status"><span className={`status-dot ${apiOnline ? "online" : ""}`} />{apiOnline ? "SERVIÇO OPERACIONAL" : "MODO DE CONSULTA"}</div>
        </header>
        <div className="entity-bar">
          <label>CLIENTE / TENANT ID<input value={tenantId} onChange={(event) => setTenantId(event.target.value)} /></label>
          <label>PLANTA ID<input value={plantId} onChange={(event) => setPlantId(event.target.value)} /></label>
          <span className="entity-lock">ESCOPO DE DADOS · {tenantId || "NÃO DEFINIDO"}</span>
        </div>
        {active === "overview" && <Overview tenantId={tenantId} plantId={plantId} onNavigate={setActive} />}
        {active === "thermo" && <ThermoAI tenantId={tenantId} plantId={plantId} />}
        {active === "steel" && <SteelAI tenantId={tenantId} plantId={plantId} />}
        {active === "forge" && <ForgeAI tenantId={tenantId} plantId={plantId} />}
        {active === "failure" && <FailureAI tenantId={tenantId} plantId={plantId} />}
        {active === "governance" && <Governance tenantId={tenantId} plantId={plantId} />}
      </main>
    </div>
  );
}

function PageHeader({ eyebrow, title, description, status = "APOIO À DECISÃO" }: {
  eyebrow: string; title: string; description: string; status?: string;
}) {
  return (
    <div className="page-heading">
      <div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>
      <span className="status-tag">{status}</span>
    </div>
  );
}

function Overview({ tenantId, plantId, onNavigate }: { tenantId: string; plantId: string; onNavigate: (module: ModuleId) => void }) {
  return (
    <section className="page-content">
      <PageHeader eyebrow="CENTRO DE OPERAÇÕES · EDX CORE" title="Apoio à decisão metalúrgica" description="Visão rastreável de energia, materiais, ferramental e investigações. Cada resultado permanece condicionado ao domínio científico e à aprovação de engenharia." status="ENGENHARIA · SOMENTE LEITURA" />
      <div className="context-strip"><span>PLANTA <strong>{plantId || "—"}</strong></span><span>TENANT <strong>{tenantId || "—"}</strong></span><span>CONEXÃO CLP <strong>DESACOPLADA</strong></span></div>
      <div className="overview-grid">
        {modules.slice(1, 5).map((item) => (
          <button className="module-card" key={item.id} onClick={() => onNavigate(item.id)}>
            <small>MÓDULO {item.number}</small><strong>{item.label.split(" · ")[0]}</strong>
            <span>{item.id === "thermo" ? "Baseline energético e auditoria de ciclos térmicos" : item.id === "steel" ? "Triagem obrigatória e comparação multicritério" : item.id === "forge" ? "Campanhas, mecanismos de desgaste e custo por golpe" : "Evidências, hipóteses e parecer técnico revisável"}</span>
            <b>ABRIR MÓDULO →</b>
          </button>
        ))}
      </div>
      <div className="panel safety-panel">
        <div className="panel-title"><span className="safety-icon">!</span><div><h2>Barreira de segurança operacional</h2><p>Simulações não alteram CLP ou receita de produção. Toda recomendação exige registro do responsável técnico; extrapolações são bloqueadas pelo registry.</p></div></div>
        <div className="safety-rule"><span className="domain-valid">● Domínio validado</span><span className="domain-blocked">■ Bloqueado · extrapolação — requer validação experimental</span></div>
      </div>
    </section>
  );
}

function ThermoAI({ tenantId, plantId }: { tenantId: string; plantId: string }) {
  const [file, setFile] = useState<File | null>(null);
  const [analysis, setAnalysis] = useState<ThermalAnalysis | null>(null);
  const [batches, setBatches] = useState<ThermalBatch[]>([]);
  const [tariff, setTariff] = useState(0.72);
  const [monthlyVolume, setMonthlyVolume] = useState(20);
  const [minimumHardness, setMinimumHardness] = useState("");
  const [maximumTemperature, setMaximumTemperature] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [furnaceId, setFurnaceId] = useState("FORNO-01");
  const [heatId, setHeatId] = useState("HEAT-EXEMPLO-01");
  const [batchId, setBatchId] = useState("LOTE-EXEMPLO-01");
  const [recipeId, setRecipeId] = useState("QT-4140-A");
  const [steelGrade, setSteelGrade] = useState("AISI 4140");
  const [composition, setComposition] = useState({
    C: 0.42, Mn: 0.75, Si: 0.25, Cr: 1.05, Ni: 0, Mo: 0.2, V: 0, W: 0,
  });
  const [recipeParameters, setRecipeParameters] = useState<RecipeParameters>({
    austenitizing_temperature_k: 1123.15,
    soak_time_min: 90,
    cooling_temperature_k: 473.15,
    tempering_temperature_k: 773.15,
    tempering_duration_s: 3600,
    celsius_constant: 20,
    density_kg_m3: 7800,
    specific_heat_j_kg_k: 500,
    conductivity_w_m_k: 35,
    dx_m: 0.005,
    dt_s: 30,
    convection_coefficient_w_m2_k: 65,
    ambient_temperature_k: 303.15,
    emissivity: 0.65,
    geometry: "cylinder",
  });
  const [baselineKwh, setBaselineKwh] = useState(612);
  const [proposedKwh, setProposedKwh] = useState(590);
  const [recommendation, setRecommendation] = useState<Record<string, unknown> | null>(null);
  const [engineer, setEngineer] = useState("");
  const [registration, setRegistration] = useState("");
  const [approvalNote, setApprovalNote] = useState("");
  const [approved, setApproved] = useState(false);
  const updateRecipeParameter = <Key extends keyof RecipeParameters>(
    key: Key,
    value: RecipeParameters[Key],
  ) => setRecipeParameters((current) => ({ ...current, [key]: value }));

  const analyze = async () => {
    if (!file) return setMessage("Selecione um CSV de lotes e ciclos.");
    setBusy(true); setMessage("");
    try {
      const query = new URLSearchParams({
        tenant_id: tenantId,
        plant_id: plantId,
        energy_price_brl_kwh: String(tariff),
        batches_per_month: String(monthlyVolume),
      });
      if (minimumHardness !== "") query.set("minimum_hardness_hrc", minimumHardness);
      if (maximumTemperature !== "") query.set("maximum_temperature_c", maximumTemperature);
      const isSpreadsheet = file.name.toLowerCase().endsWith(".xlsx");
      const result = await apiRequest<{ analysis: ThermalAnalysis; batches: ThermalBatch[] }>(
        `/v1/thermo/batches/analyze?${query}`,
        {
          method: "POST",
          headers: {
            "Content-Type": isSpreadsheet
              ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              : "text/csv",
          },
          body: isSpreadsheet ? await file.arrayBuffer() : await file.text(),
        },
      );
      setAnalysis(result.analysis); setBatches(result.batches);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Falha na análise.");
      setAnalysis(null); setBatches([]);
    } finally { setBusy(false); }
  };

  const simulate = async () => {
    setBusy(true); setMessage(""); setRecommendation(null); setApproved(false);
    try {
      const result = await apiRequest<Record<string, unknown>>("/v1/thermo/recipes/simulate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenant_id: tenantId, plant_id: plantId, furnace_id: furnaceId, heat_id: heatId,
          batch_id: batchId, recipe_id: recipeId, steel_grade: steelGrade,
          composition,
          austenitizing_temperature_k: recipeParameters.austenitizing_temperature_k,
          soak_time_min: recipeParameters.soak_time_min,
          initial_temperature_k: Array(9).fill(recipeParameters.austenitizing_temperature_k),
          density_kg_m3: recipeParameters.density_kg_m3,
          specific_heat_j_kg_k: recipeParameters.specific_heat_j_kg_k,
          conductivity_w_m_k: recipeParameters.conductivity_w_m_k,
          dx_m: recipeParameters.dx_m, dt_s: recipeParameters.dt_s,
          steps: 30, geometry: recipeParameters.geometry,
          convection_coefficient_w_m2_k: recipeParameters.convection_coefficient_w_m2_k,
          ambient_temperature_k: recipeParameters.ambient_temperature_k,
          emissivity: recipeParameters.emissivity,
          cooling_temperature_k: recipeParameters.cooling_temperature_k,
          tempering_temperature_k: recipeParameters.tempering_temperature_k,
          tempering_duration_s: recipeParameters.tempering_duration_s,
          celsius_constant: recipeParameters.celsius_constant,
          baseline_energy_kwh: baselineKwh,
          proposed_energy_kwh: proposedKwh, energy_price_brl_kwh: tariff,
          batches_per_month: monthlyVolume,
        }),
      });
      setRecommendation(result);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Simulação bloqueada.");
    } finally { setBusy(false); }
  };

  const approve = async () => {
    const id = recommendation?.recommendation_id;
    if (typeof id !== "string") return;
    setBusy(true); setMessage("");
    try {
      const result = await apiRequest<Record<string, unknown>>(`/v1/thermo/recommendations/${id}/approve`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ responsible_engineer: engineer, professional_registration: registration, decision_note: approvalNote }),
      });
      setRecommendation(result); setApproved(true);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Aprovação não registrada."); }
    finally { setBusy(false); }
  };

  return (
    <section className="page-content">
      <PageHeader eyebrow="PRODUTO DE ENTRADA · EDX THERMOAI" title="Auditoria energética de tratamento térmico" description="Importe lotes sem conexão ao CLP; avalie custo energético, desvios de consumo, qualidade e uma hipótese de receita com cálculo rastreável." />
      <div className="context-strip"><span>TENANT <strong>{tenantId}</strong></span><span>PLANTA <strong>{plantId}</strong></span><span>FORNO <strong>{furnaceId}</strong></span><span>LOTE <strong>{batchId}</strong></span></div>
      <div className="two-panel">
        <section className="panel">
          <PanelHeading number="01" title="Ingestão de ciclos" tag="CSV · SEM ALTERAÇÃO DE CLP" />
          <p className="panel-description">Colunas: Lote, Forno, Receita, Aço, Massa_kg, Temp_Aust_C, Tempo_Patamar_min, Consumo_kWh, Dureza_Medida_HRC, Status_Qualidade.</p>
          <label className="upload-field">SELECIONAR ARQUIVO<input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /><span>{file?.name ?? "Escolha CSV ou XLSX para análise"}</span></label>
          <div className="button-row"><a className="secondary-button" href={`${API}/v1/thermo/batches/sample.csv`}>↓ Baixar exemplo · 25 lotes sintéticos</a><button className="primary-button" disabled={busy || !file} onClick={() => void analyze()}>{busy ? "Processando…" : "Analisar lotes"}</button></div>
          <div className="form-grid two-col">
            <NumberInput label="TARIFA DE ENERGIA" unit="R$/kWh" value={tariff} onChange={setTariff} step={0.01} />
            <NumberInput label="LOTES / MÊS" unit="lotes" value={monthlyVolume} onChange={setMonthlyVolume} />
            <OptionalNumberInput label="LIMITE DE DUREZA" unit="HRC" value={minimumHardness} onChange={setMinimumHardness} />
            <OptionalNumberInput label="LIMITE DE AUSTENITIZAÇÃO" unit="°C" value={maximumTemperature} onChange={setMaximumTemperature} />
          </div>
          {message && <Message>{message}</Message>}
        </section>
        <section className="panel">
          <PanelHeading number="02" title="Baseline industrial" tag="DADOS IMPORTADOS" />
          {analysis ? <>
            <div className="kpi-grid">
              <Kpi label="CUSTO / KG APROVADO" value={analysis.energy_cost_per_approved_kg_brl === null ? "N/D" : `${analysis.energy_cost_per_approved_kg_brl.toFixed(3)} R$/kg`} />
              <Kpi label="CONSUMO ESPECÍFICO" value={`${analysis.specific_energy_kwh_kg.toFixed(3)} kWh/kg`} />
              <Kpi label="RETRABALHO / REFUGO" value={`${analysis.rework_or_scrap_rate_percent.toFixed(1)}%`} />
              <Kpi label="TEMPO MÉDIO DE PATAMAR" value={`${analysis.average_soak_time_min.toFixed(1)} min`} />
            </div>
            <p className="small-note">{analysis.batch_count} lotes · {analysis.approved_batch_count} aprovados · custo total inclui energia de todos os lotes por kg aprovado.</p>
            <div className="table-scroll"><table><thead><tr><th>LOTE</th><th>FORNO</th><th>RECEITA</th><th>kWh/kg</th><th>STATUS</th></tr></thead><tbody>
              {batches.slice(0, 8).map((row) => {
                const flagged = analysis.deviations.some((item) => item.batch_id === row.batch_id);
                const specificEnergy = analysis.batch_metrics.find((item) => item.batch_id === row.batch_id)?.specific_energy_kwh_kg;
                return <tr key={row.batch_id} className={flagged ? "row-alert" : ""}><td>{row.batch_id}</td><td>{row.furnace_id}</td><td>{row.recipe_id}</td><td>{typeof specificEnergy === "number" ? specificEnergy.toFixed(3) : "N/D"}</td><td>{row.quality_status}{flagged && <small className="flag-label"> · DESVIO</small>}</td></tr>;
              })}
            </tbody></table></div>
          </> : <EmptyState>Carregue dados de produção para calcular a linha de base.</EmptyState>}
        </section>
      </div>
      <section className="panel section-gap">
        <PanelHeading number="03" title="Simulação térmica e hipótese de receita" tag="CRANK–NICOLSON · ANDREWS · HOLLOMON–JAFFE" />
        <p className="panel-description">O perfil térmico, temperaturas críticas, fração martensítica e parâmetro de revenimento são calculados no edx-core. A energia proposta é uma hipótese de engenharia informada abaixo, não uma otimização automática.</p>
        <div className="form-grid four-col">
          <TextInput label="FORNO / EQUIPAMENTO" value={furnaceId} onChange={setFurnaceId} />
          <TextInput label="CORRIDA · HEAT ID" value={heatId} onChange={setHeatId} />
          <TextInput label="LOTE / CARGA" value={batchId} onChange={setBatchId} />
          <TextInput label="RECEITA TÉRMICA" value={recipeId} onChange={setRecipeId} />
          <TextInput label="AÇO / GRAU" value={steelGrade} onChange={setSteelGrade} />
          <NumberInput label="ENERGIA BASELINE" unit="kWh/lote" value={baselineKwh} onChange={setBaselineKwh} />
          <NumberInput label="ENERGIA PROPOSTA" unit="kWh/lote" value={proposedKwh} onChange={setProposedKwh} />
        </div>
        <div className="composition-inputs">
          <h3>Composição da corrida · certificado de análise (% massa)</h3>
          <div className="form-grid four-col">{Object.entries(composition).map(([element, value]) => <NumberInput key={element} label={element} unit="wt.%" value={value} onChange={(next) => setComposition((current) => ({ ...current, [element]: next }))} step={0.01} />)}</div>
        </div>
        <div className="composition-inputs">
          <h3>Receita e parâmetros instrumentados · SI</h3>
          <p className="small-note">Pré-preenchimento demonstrativo. Substitua pelos dados medidos e parâmetros homologados do forno e do material.</p>
          <div className="form-grid four-col">
            <NumberInput label="AUSTENITIZAÇÃO" unit="K" value={recipeParameters.austenitizing_temperature_k} onChange={(value) => updateRecipeParameter("austenitizing_temperature_k", value)} />
            <NumberInput label="TEMPO DE PATAMAR" unit="min" value={recipeParameters.soak_time_min} onChange={(value) => updateRecipeParameter("soak_time_min", value)} />
            <NumberInput label="RESFRIAMENTO" unit="K" value={recipeParameters.cooling_temperature_k} onChange={(value) => updateRecipeParameter("cooling_temperature_k", value)} />
            <NumberInput label="REVENIMENTO" unit="K" value={recipeParameters.tempering_temperature_k} onChange={(value) => updateRecipeParameter("tempering_temperature_k", value)} />
            <NumberInput label="TEMPO DE REVENIMENTO" unit="s" value={recipeParameters.tempering_duration_s} onChange={(value) => updateRecipeParameter("tempering_duration_s", value)} />
            <NumberInput label="CONSTANTE HOLLOMON–JAFFE" unit="C" value={recipeParameters.celsius_constant} onChange={(value) => updateRecipeParameter("celsius_constant", value)} />
            <NumberInput label="DENSIDADE" unit="kg/m³" value={recipeParameters.density_kg_m3} onChange={(value) => updateRecipeParameter("density_kg_m3", value)} />
            <NumberInput label="CALOR ESPECÍFICO" unit="J/kg·K" value={recipeParameters.specific_heat_j_kg_k} onChange={(value) => updateRecipeParameter("specific_heat_j_kg_k", value)} />
            <NumberInput label="CONDUTIVIDADE" unit="W/m·K" value={recipeParameters.conductivity_w_m_k} onChange={(value) => updateRecipeParameter("conductivity_w_m_k", value)} />
            <NumberInput label="PASSO ESPACIAL" unit="m" value={recipeParameters.dx_m} onChange={(value) => updateRecipeParameter("dx_m", value)} step={0.001} />
            <NumberInput label="PASSO TEMPORAL" unit="s" value={recipeParameters.dt_s} onChange={(value) => updateRecipeParameter("dt_s", value)} />
            <NumberInput label="CONVECÇÃO" unit="W/m²·K" value={recipeParameters.convection_coefficient_w_m2_k} onChange={(value) => updateRecipeParameter("convection_coefficient_w_m2_k", value)} />
            <NumberInput label="AMBIENTE" unit="K" value={recipeParameters.ambient_temperature_k} onChange={(value) => updateRecipeParameter("ambient_temperature_k", value)} />
            <NumberInput label="EMISSIVIDADE" unit="0–1" value={recipeParameters.emissivity} onChange={(value) => updateRecipeParameter("emissivity", value)} step={0.01} />
            <label className="field-control">GEOMETRIA<select value={recipeParameters.geometry} onChange={(event) => updateRecipeParameter("geometry", event.target.value as RecipeParameters["geometry"])}><option value="cylinder">Cilindro</option><option value="plate">Placa</option></select></label>
          </div>
        </div>
        <button className="primary-button section-gap" disabled={busy || !tenantId || !furnaceId || !heatId || !batchId || !recipeId} onClick={() => void simulate()}>{busy ? "Calculando no edx-core…" : "Simular hipótese de receita"}</button>
        {message && <Message>{message}</Message>}
        {recommendation && <div className="recommendation-result">
          <div className="safety-row"><span className="domain-valid">● Domínio validado nos modelos executados</span><strong>{recommendation.safety_status === "approved_by_engineering" ? "APROVADA POR ENGENHARIA" : "AGUARDANDO APROVAÇÃO DE ENGENHARIA"}</strong></div>
          <div className="kpi-grid">
            <Kpi label="ECONOMIA PROJETADA / MÊS" value={`${Number((recommendation.projected_savings as Record<string, number>).projected_savings_brl_month).toFixed(2)} R$`} />
            <Kpi label="ECONOMIA PROJETADA / ANO" value={`${Number((recommendation.projected_savings as Record<string, number>).projected_savings_brl_year).toFixed(2)} R$`} />
            <Kpi label="FRAÇÃO MARTENSÍTICA" value={Number((recommendation.results as Record<string, number>).martensite_fraction).toFixed(4)} />
            <Kpi label="RECIBOS DE CÁLCULO" value={String((recommendation.calculation_receipts as unknown[]).length)} />
          </div>
          <details><summary>Memória de cálculo e hipóteses</summary><pre>{JSON.stringify({ results: recommendation.results, savings: recommendation.projected_savings, assumptions: recommendation.assumptions, receiptIds: (recommendation.calculation_receipts as { receipt_id: string }[]).map((item) => item.receipt_id) }, null, 2)}</pre></details>
          <div className="approval-form">
            <h3>Aprovar Recomendação (Engenharia)</h3>
            <div className="form-grid three-col"><TextInput label="RESPONSÁVEL TÉCNICO" value={engineer} onChange={setEngineer} /><TextInput label="REGISTRO PROFISSIONAL" value={registration} onChange={setRegistration} /><TextInput label="JUSTIFICATIVA DA DECISÃO" value={approvalNote} onChange={setApprovalNote} /></div>
            <button className="secondary-button" disabled={busy || approved || !engineer || !registration || approvalNote.length < 10} onClick={() => void approve()}>{approved ? "Aprovação registrada" : "Registrar aprovação técnica"}</button>
            <p className="small-note">Registro de aprovação não comanda CLP nem libera alteração automática de receita.</p>
          </div>
        </div>}
      </section>
    </section>
  );
}

function SteelAI({ tenantId, plantId }: { tenantId: string; plantId: string }) {
  const [applicationId, setApplicationId] = useState("APLICACAO-01");
  const [minHardness, setMinHardness] = useState(45);
  const [minTemp, setMinTemp] = useState(400);
  const [heatTreatment, setHeatTreatment] = useState("");
  const [supplyCondition, setSupplyCondition] = useState("");
  const [restrictions, setRestrictions] = useState("");
  const [weights, setWeights] = useState({ toughness_mpa_m05: 30, conductivity_w_m_k: 20, hot_hardness_hrc: 30, cost_brl_kg: 20 });
  const [candidates, setCandidates] = useState<SteelCandidate[]>([
    { material_id: "AISI H13", hardness_hrc: null, service_temperature_c: null, piece_mass_kg: null, cost_brl_kg: null, toughness_mpa_m05: null, conductivity_w_m_k: null, hot_hardness_hrc: null, restrictions: [] },
    { material_id: "H11 MODIFICADO ESR", hardness_hrc: null, service_temperature_c: null, piece_mass_kg: null, cost_brl_kg: null, toughness_mpa_m05: null, conductivity_w_m_k: null, hot_hardness_hrc: null, restrictions: [] },
  ]);
  const [ranking, setRanking] = useState<SteelCandidate[] | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const updateCandidate = (index: number, patch: Partial<SteelCandidate>) => setCandidates((current) => current.map((item, row) => row === index ? { ...item, ...patch } : item));
  const rank = async () => {
    setBusy(true); setMessage("");
    try {
      const result = await apiRequest<{ ranking: SteelCandidate[] }>("/v1/steel/rank", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant_id: tenantId, plant_id: plantId, application_id: applicationId, proposed_heat_treatment: heatTreatment, supply_condition: supplyCondition, candidates, weights, minimum_hardness_hrc: minHardness, minimum_service_temperature_c: minTemp, restrictions: restrictions.split(",").map((item) => item.trim()).filter(Boolean) }),
      });
      setRanking(result.ranking);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Falha no ranking."); setRanking(null); }
    finally { setBusy(false); }
  };
  return (
    <section className="page-content">
      <PageHeader eyebrow="SELEÇÃO MULTICRITÉRIO · EDX STEELAI" title="Materiais e custo total de utilização" description="Elimine opções que não atendem aos requisitos obrigatórios; ranqueie apenas dados medidos. Valores ausentes permanecem explicitamente desconhecidos." />
      <div className="context-strip"><span>TENANT <strong>{tenantId}</strong></span><span>PLANTA <strong>{plantId}</strong></span><span>APLICAÇÃO <strong>{applicationId}</strong></span></div>
      <section className="panel">
        <PanelHeading number="01" title="Requisitos mandatórios e aplicação" tag="FILTROS ELIMINATÓRIOS" />
        <div className="form-grid three-col"><TextInput label="ID DA APLICAÇÃO / PEÇA" value={applicationId} onChange={setApplicationId} /><NumberInput label="DUREZA MÍNIMA" unit="HRC" value={minHardness} onChange={setMinHardness} /><NumberInput label="TEMPERATURA DE SERVIÇO" unit="°C" value={minTemp} onChange={setMinTemp} /><TextInput label="TRATAMENTO TÉRMICO A VALIDAR" value={heatTreatment} onChange={setHeatTreatment} /><TextInput label="CONDIÇÃO DE FORNECIMENTO" value={supplyCondition} onChange={setSupplyCondition} /><TextInput label="RESTRIÇÕES ELIMINATÓRIAS (VÍRGULA)" value={restrictions} onChange={setRestrictions} /></div>
      </section>
      <section className="panel section-gap">
        <PanelHeading number="02" title="Candidatos · dados medidos" tag="SEM PROPRIEDADES SINTÉTICAS" />
        <div className="table-scroll"><table className="editable-table"><thead><tr><th>MATERIAL</th><th>DUREZA HRC</th><th>T. SERVIÇO °C</th><th>TENACIDADE</th><th>COND. W/mK</th><th>DUREZA QUENTE</th><th>R$/kg</th><th>kg/PEÇA</th></tr></thead><tbody>
          {candidates.map((item, index) => <tr key={`${item.material_id}-${index}`}>
            <td><input aria-label="Material" value={item.material_id} onChange={(event) => updateCandidate(index, { material_id: event.target.value })} /></td>
            {(["hardness_hrc", "service_temperature_c", "toughness_mpa_m05", "conductivity_w_m_k", "hot_hardness_hrc", "cost_brl_kg", "piece_mass_kg"] as const).map((key) => <td key={key}><input aria-label={key} type="number" value={item[key] ?? ""} onChange={(event) => updateCandidate(index, { [key]: event.target.value === "" ? null : Number(event.target.value) })} /></td>)}
          </tr>)}
        </tbody></table></div>
        <button className="secondary-button section-gap" onClick={() => setCandidates((current) => [...current, { ...current[0], material_id: `MATERIAL-${current.length + 1}` }])}>+ Adicionar candidato</button>
      </section>
      <section className="panel section-gap">
        <PanelHeading number="03" title="Pesos de decisão" tag="Sᵢ = Σ wⱼ Nᵢⱼ" />
        <div className="weights-grid">{Object.entries(weights).map(([key, value]) => <label key={key}>{key.replace(/_/g, " ").toUpperCase()}<input type="range" min="0" max="100" value={value} onChange={(event) => setWeights((current) => ({ ...current, [key]: Number(event.target.value) }))} /><output>{value}</output></label>)}</div>
        <button className="primary-button section-gap" disabled={busy || !tenantId || !heatTreatment || !supplyCondition} onClick={() => void rank()}>{busy ? "Calculando no edx-core…" : "Aplicar filtros e calcular ranking"}</button>
        {message && <Message>{message}</Message>}
        {ranking && <div className="table-scroll section-gap"><table><thead><tr><th>POS.</th><th>MATERIAL</th><th>TRIAGEM</th><th>SCORE</th><th>TCO / PEÇA</th><th>PROPRIEDADES DESCONHECIDAS</th></tr></thead><tbody>
          {ranking.map((item, index) => <tr key={item.material_id}><td>{item.rankable ? String(index + 1).padStart(2, "0") : "—"}</td><td>{item.material_id}</td><td>{item.eligible ? "ELEGÍVEL" : item.exclusion_reasons?.join("; ")}</td><td>{typeof item.score === "number" ? item.score.toFixed(3) : "NÃO RANQUEÁVEL"}</td><td>{typeof item.estimated_cost_per_piece_brl === "number" ? `${item.estimated_cost_per_piece_brl.toFixed(2)} R$` : "N/D"}</td><td>{item.unknown_properties?.join(", ") || "Nenhuma"}</td></tr>)}
        </tbody></table><p className="small-note">Validar condição de fornecimento e tratamento térmico por aplicação antes da seleção. Score é relativo ao conjunto informado; não substitui qualificação metalúrgica.</p></div>}
      </section>
    </section>
  );
}

function ForgeAI({ tenantId, plantId }: { tenantId: string; plantId: string }) {
  const [campaign, setCampaign] = useState("CAMPANHA-01");
  const [strokes, setStrokes] = useState(50000);
  const [mechanism, setMechanism] = useState("Fadiga Térmica");
  const [tools, setTools] = useState<ForgeTool[]>([
    { tool_id: "MATRIZ-ATUAL", material: "H13", hardness_hrc: 48, hardness_pa: 0, tool_cost_brl: 0, billet_temperature_c: 0, archard_coefficient: 0, normal_load_n: 0, sliding_distance_per_stroke_m: 0, allowable_wear_volume_m3: 0, hot_hardness_retention: 0.8 },
    { tool_id: "MATRIZ-ALTERNATIVA", material: "H11 modificado ESR", hardness_hrc: 48, hardness_pa: 0, tool_cost_brl: 0, billet_temperature_c: 0, archard_coefficient: 0, normal_load_n: 0, sliding_distance_per_stroke_m: 0, allowable_wear_volume_m3: 0, hot_hardness_retention: 0.8 },
  ]);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const updateTool = (index: number, patch: Partial<ForgeTool>) => setTools((current) => current.map((item, row) => row === index ? { ...item, ...patch } : item));
  const compare = async () => {
    setBusy(true); setMessage("");
    try {
      const response = await apiRequest<Record<string, unknown>>("/v1/forge/compare", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant_id: tenantId, plant_id: plantId, campaign_id: campaign, campaign_strokes: strokes, degradation_mechanism: mechanism, tools }),
      });
      setResult(response);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Comparação indisponível."); setResult(null); }
    finally { setBusy(false); }
  };
  const numericFields: { key: keyof ForgeTool; label: string; unit: string }[] = [
    { key: "hardness_hrc", label: "DUREZA", unit: "HRC" },
    { key: "hardness_pa", label: "DUREZA MEDIDA", unit: "Pa" },
    { key: "tool_cost_brl", label: "CUSTO FERRAMENTAL", unit: "R$" },
    { key: "billet_temperature_c", label: "TEMP. BILLET", unit: "°C" },
    { key: "archard_coefficient", label: "COEF. ARCHARD", unit: "k" },
    { key: "normal_load_n", label: "CARGA NORMAL", unit: "N" },
    { key: "sliding_distance_per_stroke_m", label: "DISTÂNCIA / GOLPE", unit: "m" },
    { key: "allowable_wear_volume_m3", label: "DESGASTE LIMITE", unit: "m³" },
    { key: "hot_hardness_retention", label: "RETENÇÃO A QUENTE", unit: "0–1" },
  ];
  return (
    <section className="page-content">
      <PageHeader eyebrow="GESTÃO DE VIDA ÚTIL · EDX FORGEAI" title="Campanhas de forjamento e custo por golpe" description="Compare matrizes com entradas rastreáveis. Vida útil pela lei de Archard exige dureza medida, parâmetros tribológicos calibrados e retenção de dureza a quente." />
      <div className="context-strip"><span>TENANT <strong>{tenantId}</strong></span><span>PLANTA <strong>{plantId}</strong></span><span>CAMPANHA <strong>{campaign}</strong></span></div>
      <section className="panel">
        <PanelHeading number="01" title="Campanha e mecanismo dominante" tag="MATRIZ / CORRIDA" />
        <div className="form-grid three-col"><TextInput label="ID DA CAMPANHA" value={campaign} onChange={setCampaign} /><NumberInput label="GOLPES PREVISTOS" unit="golpes" value={strokes} onChange={setStrokes} /><label className="field-control">MECANISMO DE RETIRADA<select value={mechanism} onChange={(event) => setMechanism(event.target.value)}><option>Fadiga Térmica</option><option>Desgaste Abrasivo</option><option>Deformação Plástica</option></select></label></div>
      </section>
      {tools.map((tool, index) => <section className="panel section-gap" key={tool.tool_id}>
        <PanelHeading number={`0${index + 2}`} title={`Ferramenta ${index === 0 ? "atual" : "alternativa"}`} tag="DADOS DE CAMPANHA" />
        <div className="form-grid three-col"><TextInput label="ID MATRIZ" value={tool.tool_id} onChange={(value) => updateTool(index, { tool_id: value })} /><TextInput label="MATERIAL" value={tool.material} onChange={(value) => updateTool(index, { material: value })} />
          {numericFields.map((field) => <NumberInput key={field.key} label={field.label} unit={field.unit} value={tool[field.key] as number} onChange={(value) => updateTool(index, { [field.key]: value })} step={field.key === "hardness_pa" || field.key === "allowable_wear_volume_m3" ? 0.000001 : 0.01} />)}
        </div>
      </section>)}
      <div className="inline-notice">HRC é registrado, mas não convertido automaticamente em Pa: a conversão depende do material/estado. Use dureza medida em Pa e coeficiente Archard calibrado para evitar estimativas sem base experimental.</div>
      <button className="primary-button section-gap" disabled={busy} onClick={() => void compare()}>{busy ? "Calculando no edx-core…" : "Comparar vida útil e custo por golpe"}</button>
      {message && <Message>{message}</Message>}
      {result && <div className="panel section-gap"><PanelHeading number="04" title="Comparação econômica" tag="ESTIMATIVA · REVISÃO NECESSÁRIA" /><div className="table-scroll"><table><thead><tr><th>MATRIZ</th><th>VIDA ESTIMADA</th><th>R$/GOLPE</th><th>CUSTO CAMPANHA</th><th>ECONOMIA VS. BASE</th></tr></thead><tbody>
        {(result.tools as Record<string, unknown>[]).map((item) => <tr key={String(item.tool_id)}><td>{String(item.tool_id)} · {String(item.material)}</td><td>{Number(item.estimated_life_strokes).toLocaleString("pt-BR")} golpes</td><td>{Number(item.cost_per_stroke_brl).toFixed(4)} R$</td><td>{Number(item.campaign_tool_cost_brl).toFixed(2)} R$</td><td>{Number(item.campaign_savings_brl_vs_baseline).toFixed(2)} R$</td></tr>)}
      </tbody></table></div><p className="small-note">Valide campanhas reais antes de especificar material, tratamento ou parâmetros de produção.</p></div>}
    </section>
  );
}

function FailureAI({ tenantId, plantId }: { tenantId: string; plantId: string }) {
  const [componentId, setComponentId] = useState("COMPONENTE-01");
  const [component, setComponent] = useState("Matriz");
  const [material, setMaterial] = useState("");
  const [expectedLife, setExpectedLife] = useState("");
  const [obtainedLife, setObtainedLife] = useState("");
  const [description, setDescription] = useState("");
  const [evidence, setEvidence] = useState<Record<string, boolean>>({});
  const [hypotheses, setHypotheses] = useState([
    { type: "Fadiga Térmica", favorable_evidence: "", contrary_evidence: "", complementary_tests: "" },
    { type: "Tratamento Térmico Inadequado", favorable_evidence: "", contrary_evidence: "", complementary_tests: "" },
    { type: "Concentração de Tensões", favorable_evidence: "", contrary_evidence: "", complementary_tests: "" },
    { type: "Defeito Metalúrgico", favorable_evidence: "", contrary_evidence: "", complementary_tests: "" },
  ]);
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [message, setMessage] = useState("");
  const evidenceTypes = ["Certificado de Corrida", "Perfil de Dureza", "Metalografia", "Fractografia", "Gráfico de Tratamento Térmico"];
  const updateHypothesis = (index: number, patch: Partial<typeof hypotheses[number]>) => setHypotheses((current) => current.map((item, row) => row === index ? { ...item, ...patch } : item));
  const submit = async () => {
    setMessage("");
    try {
      const result = await apiRequest<Record<string, unknown>>("/v1/failure/investigations", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenant_id: tenantId, plant_id: plantId, component_id: componentId, component, material,
          expected_life: expectedLife, obtained_life: obtainedLife, description,
          evidence,
          hypotheses,
        }),
      });
      setReport(result);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Não foi possível registrar a investigação."); }
  };
  return (
    <section className="page-content">
      <PageHeader eyebrow="INVESTIGAÇÃO RCA / FTA · EDX FAILUREAI" title="Registro de falha e parecer técnico revisável" description="Organize evidências e hipóteses sem automatizar a conclusão. Evidência incompleta mantém o parecer inconclusivo e identifica ensaios pendentes." />
      <div className="context-strip"><span>TENANT <strong>{tenantId}</strong></span><span>PLANTA <strong>{plantId}</strong></span><span>OCORRÊNCIA <strong>{componentId}</strong></span></div>
      <section className="panel"><PanelHeading number="01" title="Ocorrência industrial" tag="REGISTRO RASTREÁVEL" />
        <div className="form-grid three-col"><TextInput label="ID COMPONENTE" value={componentId} onChange={setComponentId} /><TextInput label="COMPONENTE" value={component} onChange={setComponent} /><TextInput label="MATERIAL" value={material} onChange={setMaterial} /><TextInput label="VIDA ESPERADA" value={expectedLife} onChange={setExpectedLife} /><TextInput label="VIDA OBTIDA" value={obtainedLife} onChange={setObtainedLife} /><TextInput label="DESCRIÇÃO DA OCORRÊNCIA" value={description} onChange={setDescription} /></div>
      </section>
      <section className="panel section-gap"><PanelHeading number="02" title="Checklist obrigatório de evidências" tag="ANEXOS CONTROLADOS" />
        <div className="evidence-grid">{evidenceTypes.map((name) => <label key={name}><input type="checkbox" checked={Boolean(evidence[name])} onChange={(event) => setEvidence((current) => ({ ...current, [name]: event.target.checked }))} /><span>{name}</span><small>{evidence[name] ? "RECEBIDA" : "PENDENTE"}</small></label>)}</div>
      </section>
      <section className="panel section-gap"><PanelHeading number="03" title="Matriz dinâmica de hipóteses" tag="EVIDÊNCIA FAVORÁVEL / CONTRÁRIA" />
        <div className="hypothesis-list">{hypotheses.map((item, index) => <div className="hypothesis-row" key={item.type}><strong>{item.type}</strong><TextArea label="EVIDÊNCIAS FAVORÁVEIS" value={item.favorable_evidence} onChange={(value) => updateHypothesis(index, { favorable_evidence: value })} /><TextArea label="EVIDÊNCIAS CONTRÁRIAS" value={item.contrary_evidence} onChange={(value) => updateHypothesis(index, { contrary_evidence: value })} /><TextArea label="ENSAIOS COMPLEMENTARES" value={item.complementary_tests} onChange={(value) => updateHypothesis(index, { complementary_tests: value })} /></div>)}</div>
        <button className="primary-button section-gap" disabled={!tenantId || !componentId || !material || !description} onClick={() => void submit()}>Registrar investigação para revisão</button>
        {message && <Message>{message}</Message>}
      </section>
      {report && <section className="panel section-gap"><PanelHeading number="04" title="Parecer rastreável" tag={String(report.status)} />
        <div className="safety-row"><strong>{String(report.status)}</strong><span>Investigação {String(report.investigation_id)}</span></div>
        <p className="panel-description">{(report.missing_evidence as string[]).length ? `Ensaios pendentes: ${(report.missing_evidence as string[]).join(", ")}` : "Checklist completo; revisão do especialista ainda necessária."}</p>
        <details><summary>Dados e recibo para revisão</summary><pre>{JSON.stringify(report, null, 2)}</pre></details>
      </section>}
    </section>
  );
}

function Governance({ tenantId, plantId }: { tenantId: string; plantId: string }) {
  const [data, setData] = useState<GovernanceData>({});
  const [datasetId, setDatasetId] = useState("");
  const [authorization, setAuthorization] = useState("");
  const [approvedBy, setApprovedBy] = useState("");
  const [recordCount, setRecordCount] = useState(1);
  const [message, setMessage] = useState("");
  const refresh = async () => {
    try {
      const [models, receipts, calibration] = await Promise.all([
        apiRequest<{ models: GovernanceData["models"] }>("/v1/models"),
        apiRequest<{ receipts: GovernanceData["receipts"] }>(`/v1/governance/receipts?tenant_id=${encodeURIComponent(tenantId)}&plant_id=${encodeURIComponent(plantId)}`),
        apiRequest<{ datasets: GovernanceData["datasets"] }>(`/v1/governance/calibration-data?tenant_id=${encodeURIComponent(tenantId)}&plant_id=${encodeURIComponent(plantId)}`),
      ]);
      setData({ models: models.models, receipts: receipts.receipts, datasets: calibration.datasets });
    } catch (error) { setMessage(error instanceof Error ? error.message : "Consulta de governança falhou."); }
  };
  useEffect(() => { void refresh(); }, [tenantId, plantId]);
  const authorize = async () => {
    setMessage("");
    try {
      await apiRequest("/v1/governance/calibration-data", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant_id: tenantId, plant_id: plantId, dataset_id: datasetId, authorization_reference: authorization, record_count: recordCount, approved_by: approvedBy }),
      });
      await refresh();
    } catch (error) { setMessage(error instanceof Error ? error.message : "Registro não efetuado."); }
  };
  return (
    <section className="page-content">
      <PageHeader eyebrow="GOVERNANÇA · EDX METALLURGICAL CORE" title="Registry, recibos e dados autorizados" description="Consulte versões e domínios dos modelos, histórico de cálculos desta instância e referências de autorização submetidas para revisão de calibração." status="ADMINISTRAÇÃO TÉCNICA" />
      <section className="panel"><PanelHeading number="01" title="Model Registry homologado" tag="FONTE: model_registry.yaml" />
        <div className="table-scroll"><table><thead><tr><th>MODELO</th><th>VERSÃO</th><th>DESCRIÇÃO</th><th>REFERÊNCIA</th></tr></thead><tbody>{data.models?.map((model) => <tr key={model.model_id}><td>{model.model_id}</td><td>{model.version}</td><td>{model.name}</td><td>{model.reference}</td></tr>)}</tbody></table></div>
      </section>
      <section className="panel section-gap"><PanelHeading number="02" title="CalculationReceipts" tag={`${data.receipts?.length ?? 0} NESTA INSTÂNCIA`} />
        <div className="table-scroll"><table><thead><tr><th>RECIBO</th><th>MODELO</th><th>VERSÃO</th><th>DOMÍNIO</th><th>DATA UTC</th></tr></thead><tbody>{data.receipts?.map((receipt) => <tr key={String(receipt.receipt_id)}><td>{String(receipt.receipt_id).slice(0, 12)}</td><td>{String(receipt.model_id)}</td><td>{String(receipt.model_version)}</td><td>{String(receipt.domain_status)}</td><td>{String(receipt.timestamp_utc)}</td></tr>)}</tbody></table></div>
        <p className="small-note">A API atual mantém recibos em memória de processo; configure persistência e autenticação corporativa antes de uso auditável em produção.</p>
      </section>
      <section className="panel section-gap"><PanelHeading number="03" title="Registro de dados para calibração" tag="CONSENTIMENTO / ORIGEM" />
        <p className="panel-description">Registre identificador, referência de autorização e responsável. O registro documenta uma declaração para revisão; não ativa treinamento ou calibração automaticamente.</p>
        <div className="form-grid four-col"><TextInput label="DATASET ID" value={datasetId} onChange={setDatasetId} /><TextInput label="REFERÊNCIA DE AUTORIZAÇÃO" value={authorization} onChange={setAuthorization} /><TextInput label="RESPONSÁVEL" value={approvedBy} onChange={setApprovedBy} /><NumberInput label="Nº DE REGISTROS" unit="linhas" value={recordCount} onChange={setRecordCount} /></div>
        <button className="secondary-button section-gap" disabled={!datasetId || !authorization || !approvedBy} onClick={() => void authorize()}>Registrar autorização para revisão</button>
        {data.datasets && data.datasets.length > 0 && <pre>{JSON.stringify(data.datasets, null, 2)}</pre>}
        {message && <Message>{message}</Message>}
      </section>
    </section>
  );
}

function PanelHeading({ number, title, tag }: { number: string; title: string; tag: string }) {
  return <div className="panel-heading"><div><span className="section-number">{number}</span><h2>{title}</h2></div><span className="unit-tag">{tag}</span></div>;
}
function Kpi({ label, value }: { label: string; value: string }) {
  return <div className="kpi-card"><span>{label}</span><strong>{value}</strong></div>;
}
function EmptyState({ children }: { children: string }) {
  return <div className="empty-state"><span>AGUARDANDO DADOS</span><p>{children}</p></div>;
}
function Message({ children }: { children: string }) {
  const blocked = children.toLowerCase().includes("bloqueado") || children.toLowerCase().includes("extrapolação");
  return <div className={blocked ? "error-box blocked" : "error-box"} role="alert">{children}</div>;
}
function TextInput({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label className="field-control">{label}<input value={value} onChange={(event) => onChange(event.target.value)} /></label>;
}
function TextArea({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label className="field-control">{label}<textarea rows={2} value={value} onChange={(event) => onChange(event.target.value)} /></label>;
}
function NumberInput({ label, unit, value, onChange, step = 1 }: { label: string; unit: string; value: number; onChange: (value: number) => void; step?: number }) {
  return <label className="field-control">{label}<span className="input-unit"><input type="number" min="0" step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} /><small>{unit}</small></span></label>;
}
function OptionalNumberInput({ label, unit, value, onChange }: { label: string; unit: string; value: string; onChange: (value: string) => void }) {
  return <label className="field-control">{label}<span className="input-unit"><input type="number" min="0" value={value} onChange={(event) => onChange(event.target.value)} /><small>{unit} · opcional</small></span></label>;
}

export default App;
