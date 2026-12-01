# 04 — Contratos API e produtos

API FastAPI definida em [`services/core-api/src/core_api/main.py`](../../services/core-api/src/core_api/main.py). Todos os modelos Pydantic de entrada da API rejeitam campos extra; as unidades são indicadas por nomes dos campos, não por conversão universal. Os exemplos abaixo resumem o payload necessário; consulte as classes `*Request` no código para os campos completos.

## 1. Endpoints

### Registry e cálculos Core

| Método e rota | Entrada / exemplo | Resposta de sucesso |
|---|---|---|
| `GET /v1/models` | Sem payload. | `{registry_version, models[]}`; cada item inclui `model_id`, metadata e `status: "available"`. Esse status indica listagem no registry, não homologação industrial. |
| `POST /v1/predict/critical-temperatures` | `{"tenant_id":"T1","plant_id":"P1","heat_id":"H1","steel_grade":"AISI 4140","composition":{"C":0.42,"Mn":0.75,"Si":0.25,"Cr":1.05,"Mo":0.2}}` | `CalculationReceipt` para `Ac1`, `Ac3`, `Ms`, acrescido de contexto tenant/planta no snapshot. |
| `POST /v1/simulate/heat-transfer` | `{"initial_temperature_k":[900,900,900],"density_kg_m3":7800,"specific_heat_j_kg_k":500,"conductivity_w_m_k":35,"dx_m":0.01,"dt_s":1,"steps":2,"geometry":"plate"}` | `{"model_id":"EDX-HEAT-FOURIER-1D","time_s":[...],"temperature_history_k":[...],"surface_temperature_k":[...],"core_temperature_k":[...]}`. Não retorna `CalculationReceipt` neste endpoint. |
| `POST /v1/simulate/martensite-tempering` | `{"tenant_id":"T1","plant_id":"P1","temperature_k":500,"martensite_start_k":700,"available_austenite_fraction":1,"tempering_temperature_k":773.15,"tempering_duration_s":3600,"celsius_constant":20}` | Resultado martensítico/HJ e dois recibos em `receipts.martensite` e `receipts.tempering`. |

### ThermoAI

| Método e rota | Entrada / exemplo | Resposta de sucesso |
|---|---|---|
| `GET /v1/thermo/batches/sample.csv` | Sem payload. | CSV sintético com 25 lotes e cabeçalho `Lote, Forno, Receita, Aço, Massa_kg, Temp_Aust_C, Tempo_Patamar_min, Consumo_kWh, Dureza_Medida_HRC, Status_Qualidade`. |
| `POST /v1/thermo/batches/analyze` | Corpo bruto CSV ou XLSX; query: `tenant_id=T1&plant_id=P1&energy_price_brl_kwh=0.72&batches_per_month=20`; opções: `minimum_hardness_hrc`, `maximum_temperature_c`. | `{tenant_id, plant_id, analysis, batches, data_classification}`. A API registra recibo de baseline na trilha de governança, mas não o inclui no corpo desta resposta. |
| `POST /v1/thermo/recipes/simulate` | Exemplo de contrato abreviado: `{"tenant_id":"T1","plant_id":"P1","furnace_id":"F1","heat_id":"H1","batch_id":"B1","recipe_id":"QT-A","steel_grade":"AISI 4140","composition":{"C":0.42,"Mn":0.75,"Si":0.25,"Cr":1.05,"Mo":0.2},"austenitizing_temperature_k":1123.15,"soak_time_min":90,"initial_temperature_k":[1123.15,1123.15,1123.15],"density_kg_m3":7800,"specific_heat_j_kg_k":500,"conductivity_w_m_k":35,"dx_m":0.01,"dt_s":1,"steps":2,"geometry":"plate","convection_coefficient_w_m2_k":10,"ambient_temperature_k":400,"emissivity":0,"cooling_temperature_k":473.15,"tempering_temperature_k":773.15,"tempering_duration_s":3600,"celsius_constant":20,"baseline_energy_kwh":600,"proposed_energy_kwh":550,"energy_price_brl_kwh":0.72,"batches_per_month":20}` | Recomendação em estado `pending_engineering_approval`, resultados, perfil térmico, projeção econômica e 5 recibos (Ac1/Ac3/Ms, martensita, HJ, solver térmico e economia). A temperatura de austenitização deve exceder Ac3 calculada; o resfriamento deve ser inferior a Ms. |
| `POST /v1/thermo/recommendations/{recommendation_id}/approve` | `{"responsible_engineer":"Engenheiro de Processo","professional_registration":"CREA-12345","decision_note":"Revisão documental concluída antes de teste acompanhado."}` | Registro de aprovação com horário UTC e escopo; não envia receita a CLP. |

### SteelAI, ForgeAI e FailureAI

| Método e rota | Entrada / exemplo | Resposta de sucesso |
|---|---|---|
| `POST /v1/steel/rank` | `{"tenant_id":"T1","plant_id":"P1","application_id":"DIE-1","proposed_heat_treatment":"qualificar","supply_condition":"recozido","candidates":[{"material_id":"A","hardness_hrc":50,"service_temperature_c":450,"toughness_mpa_m05":80,"cost_brl_kg":12,"piece_mass_kg":2}],"weights":{"toughness_mpa_m05":1,"cost_brl_kg":1},"minimum_hardness_hrc":45,"minimum_service_temperature_c":400,"restrictions":[]}` | Ranking, requisitos, `safety_status: "engineering_validation_required"` e `calculation_receipt`. |
| `POST /v1/forge/compare` | `{"tenant_id":"T1","plant_id":"P1","campaign_id":"C1","campaign_strokes":10000,"degradation_mechanism":"Desgaste Abrasivo","tools":[{"tool_id":"A","material":"H13","hardness_hrc":48,"hardness_pa":5000000000,"tool_cost_brl":1000,"billet_temperature_c":1100,"archard_coefficient":1e-8,"normal_load_n":1000,"sliding_distance_per_stroke_m":0.0001,"allowable_wear_volume_m3":0.00001,"hot_hardness_retention":0.8},{"tool_id":"B","material":"H11 ESR","hardness_hrc":48,"hardness_pa":5000000000,"tool_cost_brl":1200,"billet_temperature_c":1100,"archard_coefficient":1e-8,"normal_load_n":1000,"sliding_distance_per_stroke_m":0.0001,"allowable_wear_volume_m3":0.00001,"hot_hardness_retention":0.8}]}` | Comparação de vida/custo por golpe, custo estimado de campanha, economia versus primeira ferramenta, `safety_status` e recibo. `hardness_pa` medida é obrigatória; HRC não é convertido. |
| `POST /v1/failure/investigations` | `{"tenant_id":"T1","plant_id":"P1","component_id":"M-1","component":"Matriz","material":"H13","expected_life":"50000 golpes","obtained_life":"28000 golpes","description":"Trinca observada","evidence":{"Certificado de Corrida":true,"Perfil de Dureza":false,"Metalografia":false,"Fractografia":false,"Gráfico de Tratamento Térmico":false},"hypotheses":[{"type":"Fadiga Térmica"}]}` | Investigação com checklist, evidências pendentes, hipóteses fornecidas e recibo documental. Com pendências: `Inconclusivo — Ensaios Pendentes`; checklist completo apenas muda para `Aguardando revisão técnica`. |
| `GET /v1/failure/investigations?tenant_id=T1&plant_id=P1` | Query obrigatória `tenant_id`; `plant_id` opcional. Sem corpo. | `{investigations:[...]}` filtradas pelos identificadores declarados. |

### Governança

| Método e rota | Entrada / exemplo | Resposta de sucesso |
|---|---|---|
| `GET /v1/governance/receipts?tenant_id=T1&plant_id=P1` | Query opcional. Sem corpo. | `{receipts:[...], storage:"process-local; not durable"}`. Sem `tenant_id`, lista o conjunto presente no processo. |
| `POST /v1/governance/calibration-data` | `{"tenant_id":"T1","plant_id":"P1","dataset_id":"DS-1","authorization_reference":"AUT-123","record_count":25,"approved_by":"Engenheira Responsável"}` | Registro com `status:"authorized_for_review"`; não processa nem calibra dados. |
| `GET /v1/governance/calibration-data?tenant_id=T1&plant_id=P1` | Query opcional. Sem corpo. | `{datasets:[...], storage:"process-local; not durable"}`. |

## 2. Erros HTTP e recibos

- `OutOfDomainError` é convertido pelo handler global para **422** com `error`, `detail`, `model_id`, `limit`, `value` e `allowed`. Exemplo de composição de aço fora do limite: `{"error":"out_of_domain","detail":"Cr=5.0 wt.% is outside [0.0, 3.0] ...","model_id":"EDX-CRIT-ANDREWS-1965","limit":"composition_mass_percent.Cr","value":5.0,"allowed":[0.0,3.0]}`.
- Payloads inválidos do Pydantic produzem HTTP 422 no formato padrão FastAPI.
- Upload ThermoAI inválido/CSV malformado resulta em 400; tipo de mídia incompatível, 415; suporte XLSX indisponível, 503.
- Regras de simulação ThermoAI para austenitização/resfriamento retornam 422. Os handlers SteelAI e ForgeAI convertem erros de entrada de decisão em 422.
- Nem todo endpoint retorna `CalculationReceipt` no corpo. O formato integral está em [01 — Arquitetura e governança](./01_ARQUITETURA_E_GOVERNANCA.md); o endpoint de baseline, por exemplo, grava-o no histórico, mas omite-o na resposta HTTP.

## 3. Produtos: operacionalidade e lacunas

| Produto | Fluxo existente | Ainda não implementado / restrições |
|---|---|---|
| **ThermoAI** | Importação CSV/XLSX; amostra sintética; indicadores de baseline; flags de consumo, dureza e temperatura; solver térmico; validação Ac3/Ms; cálculo KM/HJ; economia por entradas explícitas; gate de aprovação registrada. | Não otimiza receita, não lê CLP, `soak_time_min` é registrado mas não parametriza o solver térmico; receita/recibos são process-local; aprovação não aplica mudança e não está vinculada a principal autenticado. |
| **SteelAI** | Filtros mandatórios de dureza/temperatura/restrições; ranking min-max ponderado; custos desconhecidos explícitos; custo simples por peça; recibo. | Não calcula propriedades ausentes; não valida as condições de tratamento/fornecimento, apenas as devolve como contexto; candidatos não são carregados automaticamente do seed de materiais. |
| **ForgeAI** | Comparação de duas ou mais ferramentas pelo desgaste Archard parametrizado; estimativa de vida, custo por golpe/campanha e diferença econômica. | Coeficiente, dureza Pa medida, retenção térmica e demais dados dependem do usuário; mecanismo de degradação é rótulo fornecido, não resultado inferido. |
| **FailureAI** | Registra ocorrência, checklist de 5 evidências, hipóteses submetidas, pendências e parecer explícito para revisão; lista por tenant/planta declarados. | Não recebe/anexa arquivos de evidência, não calcula FTA/RCA, não classifica hipóteses nem conclui causa raiz; estado em memória. |
| **Governança** | Lista registry, recibos de processo e metadados de datasets autorizados para revisão. | Sem armazenamento durável/audit trail imutável, autenticação, assinatura digital, treinamento automatizado ou versionamento de datasets/modelos treinados. |

## 4. Aviso de segurança operacional

As respostas são apoio à decisão e não comandos de equipamento. A API declara explicitamente que não altera CLP. `tenant_id`, `plant_id`, aprovação profissional e `authorization_reference` são dados fornecidos no request, não verificações de identidade/credencial. Não usar os endpoints atuais como controle de acesso ou autorização de produção sem camada corporativa de identidade, política de autorização, persistência e trilha auditável.
