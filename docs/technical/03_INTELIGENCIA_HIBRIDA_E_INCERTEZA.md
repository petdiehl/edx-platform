# 03 — Inteligência híbrida e incerteza

Implementação auditada em [`prediction_engine/orchestrator.py`](../../packages/edx-core/src/edx_core/prediction_engine/orchestrator.py) e [`intelligence/hybrid_calibrator.py`](../../packages/edx-core/src/edx_core/intelligence/hybrid_calibrator.py).

## 1. Orquestração científica

`PredictionOrchestrator.calculate(model_id, ...)` resolve o modelo no registry, verifica os parâmetros obrigatórios, delega à função física/empírica e emite um `CalculationReceipt` com versão, referência, snapshot, hipóteses, resultado e unidades.

Para seus recibos determinísticos, o intervalo inicial é construído como envelope de ±0,1% do módulo do resultado:

$$
I_{\mathrm{num}}(y)=
\left[\min(y-0.001|y|,y+0.001|y|),
\max(y-0.001|y|,y+0.001|y|)\right]
$$

O desvio padrão registrado é `largura(I_num)/(2 × 1.96)`. O código adiciona explicitamente a hipótese “envelope numérico, não intervalo de confiança validado experimentalmente”. Portanto, esse campo `confidence_interval_95` determinístico **não** representa cobertura estatística demonstrada.

## 2. Propagação Monte Carlo

`CorePredictionOrchestrator` usa `numpy.random.default_rng(random_seed)` e `MONTE_CARLO_SAMPLES = 1000`. Ao receber `input_uncertainties`, sorteia uma distribuição normal independente para cada parâmetro indicado:

$$
x_k^{(s)}\sim\mathcal{N}(x_k,\sigma_k^2),
\qquad s=1,\ldots,1000
$$

Para incerteza em `composition.Element`, reconstrói o contrato de composição com a amostra. Para o perfil de temperaturas `initial_temperature_k`, aplica um mesmo deslocamento sorteado a todos os nós, preservando as diferenças iniciais. Entradas desconhecidas, dispersões negativas/não finitas, bools ou campos não contínuos são rejeitados.

Resultados por amostra são agregados por média, desvio-padrão amostral (`ddof=1`) e quantis empíricos:

$$
\bar y=\frac{1}{N}\sum_{s=1}^{N}y_s,\qquad
s_y=\sqrt{\frac{1}{N-1}\sum_{s=1}^{N}(y_s-\bar y)^2}
$$

$$
I_{95}=\left[Q_{0.025}(y_1,\ldots,y_N),Q_{0.975}(y_1,\ldots,y_N)\right]
$$

Se nenhuma incerteza é fornecida, o cálculo é pontual, `uncertainty_std=0` e o intervalo colapsa no resultado. Amostras que excedam um domínio físico não são truncadas nem rejeitadas com reamostragem: o guard do modelo pode interromper a execução com erro. O método pressupõe distribuições normais independentes; não há matriz de covariância ou distribuição empírica.

## 3. Calibração híbrida residual

O calibrador aprende o resíduo entre medição e previsão física:

$$
r_i=y_{i,\mathrm{exp}}-f_{\mathrm{físico}}(x_i),
\qquad
\hat y=f_{\mathrm{físico}}(x)+\hat r_{\mathrm{ML}}(x)
$$

`HybridResidualCalibrator.fit()` valida matriz de features finita, pelo menos três linhas, vetores de observações/previsões físicas finitos, IDs não vazios e pelo menos dois grupos independentes. Modelo residual: `RandomForestRegressor(n_estimators=100, min_samples_leaf=1, random_state=0, n_jobs=1)` por default; o estado aleatório pode ser configurado.

### Validação cruzada sem vazamento

O código forma componentes conexos de linhas: duas observações ficam ligadas se compartilham `heat_id` **ou** `furnace_id`; a ligação é transitiva. Esses grupos são passados a `GroupKFold`, com cinco folds por default ou `min(n_splits, número de componentes)`:

- Nenhum mesmo heat ou furnace conectado pode aparecer simultaneamente em treino e validação de um fold.
- Se houver menos de dois componentes independentes, o ajuste falha explicitamente.
- O código guarda heat/furnace IDs de treino e validação em `cv_splits`.
- A única métrica calculada pelo calibrador é `cv_rmse` dos resíduos previstos out-of-fold.

Isso previne o vazamento por identidade de corrida/forno modelado pelo agrupamento, mas não demonstra representatividade externa, independência temporal, calibração por planta, ou generalização para condições nunca medidas.

### Métricas que não estão implementadas

Não foram encontrados cálculos de **MAE**, **viés**, **cobertura empírica** de intervalo de confiança, relatórios de métricas por material/planta, nem critério de aceitação de desempenho do calibrador. O código calcula apenas RMSE out-of-fold do resíduo. Não declarar as demais métricas como “obrigatórias já implementadas”.

### Detecção fora da distribuição e fallback

Após o ajuste, o código treina `IsolationForest(contamination="auto", random_state=0)` nas features. Em `predict()`:

1. A entrada deve ser vetor finito com o mesmo número de features do treino.
2. Se o detector classifica a entrada como outlier, retorna exatamente `physics_prediction`, `fallback_to_physics=True` e aviso.
3. Caso contrário, soma a predição do Random Forest residual ao resultado físico.

O fallback evita a correção ML para inputs classificados como fora da distribuição de features de calibração. Isso não amplia os domínios físicos do registry e não substitui os seus guardrails.

## 4. Integração e estado operacional

`CorePredictionOrchestrator.calculate()` aceita calibrador já fornecido, `calibration_features` e opcionalmente `calibration_target`. Em cálculo multi-output, o alvo deve ser explícito. A correção residual é aplicada aos valores da saída selecionada.

O calibrador não é inicializado por default, não tem endpoint de treino e não persiste modelo ou dados. O endpoint `/v1/governance/calibration-data` só registra metadados e uma declaração de autorização para revisão; não executa treinamento. Consequentemente, o caminho híbrido é uma capacidade de biblioteca testada, não uma rotina de recalibração produtiva conectada ao portal.
