# 01 — Arquitetura e governança

**EDX Metallurgical Core — documentação técnica v0.1**  
Escopo auditado: código presente em `packages/edx-core/`, `services/core-api/` e `apps/` neste repositório. Esta documentação descreve o estado observado; não é certificação de produto nem validação industrial.

## 1. Arquitetura em camadas

| Camada | Responsabilidade implementada | Limites observados |
|---|---|---|
| [`packages/edx-core`](../../packages/edx-core/src/edx_core/) | Contratos Pydantic, equações, solvers, validação contra `model_registry.yaml`, repositórios de dados e recibos. | Os cálculos científicos registrados passam por `PredictionOrchestrator`; nem todo produto industrial usa ou exige unidades SI em seu contrato de API. |
| [`services/core-api`](../../services/core-api/src/core_api/main.py) | FastAPI, validação dos payloads, endpoints científicos e industriais, tratamento de domínio e trilha de recibos em memória de processo. | Não há autenticação/autorização corporativa nem armazenamento durável dos registros de produtos, aprovações, recibos ou dados de calibração. |
| [`apps/edx-portal`](../../apps/edx-portal/src/App.tsx) | Interface web para ThermoAI, SteelAI, ForgeAI, FailureAI e governança; envia identificadores de tenant/planta informados na interface. | O portal não estabelece identidade autenticada; os identificadores enviados pelo cliente não são prova de identidade ou autorização. |

O registry é a fonte versionada de identificadores, versões, referências, limites e hipóteses. O `DomainValidator` lê esse YAML. Um modelo registrado não é, por si só, prova de homologação industrial: os modelos de decisão EDX são regras operacionais comparativas e os seus limites são, em parte, declarativos no registry.

## 2. Fluxo científico

```mermaid
flowchart TD
    A[Cliente / API request] --> B[Contrato Pydantic]
    B --> C{Grandezas físicas}
    C -->|Contratos Core| D[SI: K, s, Pa, m, kg, J, W]
    C -->|Produtos industriais| E[Unidades declaradas no payload<br/>inclui °C, HRC, kWh e BRL]
    D --> F[DomainValidator<br/>model_registry.yaml]
    F --> G[Motor físico / equação empírica]
    G --> H{CorePredictionOrchestrator}
    H -->|sem incertezas| I[Estimativa determinística]
    H -->|incertezas fornecidas| J[1.000 amostras normais independentes]
    J --> K[Quantis 2,5% e 97,5%<br/>desvio-padrão amostral]
    I --> L{Calibrador híbrido configurado?}
    K --> L
    L -->|sim, in-distribution| M[Random Forest prediz resíduo]
    L -->|sim, out-of-distribution| N[Isolation Forest: fallback físico]
    L -->|não| O[Sem correção residual]
    M --> P[CalculationReceipt]
    N --> P
    O --> P
    P --> Q[API / trilha process-local]
```

O diagrama representa as capacidades do Core, não um único caminho obrigatório em todos os endpoints. `PredictionOrchestrator` executa cálculo determinístico; `CorePredictionOrchestrator` acrescenta propagação Monte Carlo opcional e pode aplicar um calibrador injetado. A API atual não cria nem treina automaticamente um calibrador. O fluxo residual é explicado em [03 — Inteligência híbrida e incerteza](./03_INTELIGENCIA_HIBRIDA_E_INCERTEZA.md).

## 3. Contratos Pydantic

Os modelos derivados de `StrictModel` rejeitam campos extras, usam validação estrita e são imutáveis (`frozen=True`). As unidades abaixo descrevem os campos e as conversões realmente implementados em [`schemas.py`](../../packages/edx-core/src/edx_core/contracts/schemas.py).

### `ChemicalComposition`

- Campos, todos `float`, default `0.0`, cada um no intervalo fechado `[0, 100]` **% em massa**: `C`, `Mn`, `Si`, `Cr`, `Ni`, `Mo`, `V`, `W`, `Co`, `Al`, `Cu`, `P`, `S`.
- A soma dos campos não pode exceder `100 wt.%`; não é exigido que some 100%.
- `to_mass_fraction()` divide cada valor por 100 e retorna frações adimensionais.
- Os modelos metalúrgicos aplicam limites próprios mais estreitos. Uma composição aceita pelo schema pode ser rejeitada pelo domínio de um modelo.

### `ThermalState`

- `T_K`: temperatura absoluta em K, finita e `> 0`.
- `t_s`: tempo em s, finito e `>= 0`.
- `from_celsius(T_C, t_hours)` converte por `T_K = T_C + 273.15` e `t_s = 3600 t_hours`. A validação exige entradas numéricas finitas; o schema final impõe os limites de K e s.
- Não aceita texto com unidade como valor de campo.

### `ThermalCondition`

- `temperature_k`: K, `> 0`; `duration_s`: s, `>= 0`, default `0`; `pressure_pa`: Pa, `> 0`, default `101325`.
- Os validadores usam Pint para converter quantidades compatíveis (por exemplo, `"100 degC"`, `"2 hour"` e `"1 bar"`) para K, s e Pa. Valores numéricos são interpretados na unidade SI do campo; booleanos, vetores e unidades incompatíveis são rejeitados.

### `HeatRecord`

Campos: `heat_id` e `tenant_id` obrigatórios e não vazios; `steel_grade`, `initial_microstructure`, `austenitizing_temp_K` (K), `grain_size_astm`, `source_doc`, `furnace_id`, `composition`, `thermal_condition`, `source` são opcionais individualmente; `experimental_properties` é um mapa de `str` para `float`, default vazio; `is_public_benchmark` default `False`.

O schema preserva dois formatos:

1. **Formato atual:** se algum dos campos de metadados atuais estiver informado, exige `steel_grade`, `austenitizing_temp_K`, `grain_size_astm` e `source_doc`. `initial_microstructure` é opcional.
2. **Formato legado:** se o formato atual não estiver completo, exige conjuntamente `furnace_id`, `composition`, `thermal_condition` e `source`.

Campos desconhecidos são rejeitados. A validação por modelo é uma etapa separada: `DomainValidator.validate_heat_record()` aplica os domínios de composição, temperatura e microestrutura registrados quando os dados correspondentes existem.

### `ExperimentalTest`

`tenant_id`, `test_id`, `heat_id`, `furnace_id`, `test_type` e `result_unit` são strings obrigatórias e não vazias; `result_value` é `float` opcional e finito; `is_public_benchmark` default `False`. `result_unit` é declarada pelo chamador e não é convertida automaticamente.

### `CalculationReceipt`

| Campo | Tipo / regra |
|---|---|
| `receipt_id` | UUID textual gerado por default. |
| `timestamp_utc` | `datetime` com fuso obrigatório, normalizado para UTC. |
| `model_id`, `model_version` | Strings obrigatórias. |
| `reference_doi`, `reference` | Referência bibliográfica opcional; no fluxo atual o DOI é preenchido para o modelo Koistinen–Marburger. |
| `input_snapshot` | Dicionário com os parâmetros e, quando aplicável, contexto industrial. |
| `assumptions` | Lista de hipóteses. |
| `result_value_si` | `float` escalar ou mapa de resultados `float`. |
| `result_unit_si` | Unidade textual escalar ou mapa de unidades. |
| `uncertainty_std` | Desvio-padrão escalar ou mapa. |
| `confidence_interval_95` | Tupla `(limite inferior, superior)` ou mapa de tuplas. |
| `domain_status` | Texto, default `"in_domain"`. |
| `warnings` | Lista textual, default vazia. |

O schema não verifica dimensionalmente o texto de unidade contra o valor. `create_industrial_receipt()` verifica apenas que as chaves de resultado e unidades coincidem e que os valores são finitos. Em recibos econômicos, por exemplo, as unidades declaradas são `BRL` ou `BRL/mês`; portanto, o nome `result_unit_si` não implica que todos os resultados sejam grandezas SI.

`PredictionOrchestrator` usa um envelope numérico de ±0,1% do valor determinístico e deriva dele um `uncertainty_std`; o próprio recibo o identifica como envelope numérico, **não** intervalo de confiança validado experimentalmente. `CorePredictionOrchestrator` substitui esse envelope por quantis Monte Carlo quando incertezas são fornecidas, e por intervalo pontual quando não são.

## 4. Domínio, erro e bloqueio

`DomainValidator` verifica identificador de modelo e limites registrados para composição, temperatura, parâmetros, frações, relação de temperaturas e estado metalúrgico. `OutOfDomainError` contém, quando disponível, `model_id`, `limit`, `value` e `bounds`. O handler FastAPI converte essa exceção em HTTP 422:

```json
{
  "error": "out_of_domain",
  "detail": "mensagem do guard",
  "model_id": "EDX-CRIT-ANDREWS-1965",
  "limit": "composition_mass_percent.Cr",
  "value": 5.0,
  "allowed": [0.0, 3.0]
}
```

Os demais erros não são todos `OutOfDomainError`: os contratos Pydantic geram o 422 padrão do FastAPI; uploads ThermoAI malformados são convertidos em 400; vários endpoints SteelAI/ForgeAI convertem erros de validação operacional em 422.

O registry também contém valores textuais (`process`, `mandatory_filters`, `evidence` e outros). O `DomainValidator` não interpreta universalmente todas essas descrições; cada função implementa suas próprias verificações.

## 5. Segregação por tenant e persistência

- Os repositórios de materiais e de corridas indexam registros privados por `(tenant_id, heat_id)` ou `(tenant_id, material_id/test_id)`. Acesso a dados públicos exige `allow_public_benchmark=True`; identificadores de benchmark público duplicados são considerados ambíguos. Há implementação em memória e repositório JSON para corridas.
- A API recebe `tenant_id`/`plant_id` em payload ou query e inclui esses valores nos recibos/contexto. Esses valores são declarações do cliente: não há autenticação do usuário nem associação verificada entre identidade, tenant e planta.
- Aprovações, investigações, recibos e dados autorizados para revisão de calibração são armazenados em variáveis de processo. Reinício da API os perde; múltiplos workers não compartilham um estado transacional.
- `GET /v1/governance/receipts` permite omitir `tenant_id` e então retorna o histórico disponível no processo. A aprovação de recomendação localiza pelo `recommendation_id` e não compara tenant autenticado. Esses fluxos não implementam segregação de segurança corporativa.
- `POST /v1/governance/calibration-data` registra uma declaração de autorização para revisão futura; não valida a autorização externa, não armazena as observações e não inicia treinamento.

**Uso operacional:** não tratar a segregação atual da API como controle de acesso de produção; implementar identidade, autorização, persistência durável e auditoria imutável antes de expor dados industriais reais.
