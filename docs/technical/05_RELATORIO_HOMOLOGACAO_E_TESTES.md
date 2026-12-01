# 05 — Relatório de homologação e testes

**Escopo:** suite de `packages/edx-core/tests/` e testes de integração de `services/core-api/tests/`. Este documento informa evidências existentes no código e resultados de execução no estado auditado; não constitui homologação industrial, validação de planta ou certificação de material.

## 1. Bateria e evidência executada

### Cobertura do `edx-core`

Comando executado:

```text
pytest --cov=edx_core -q packages/edx-core/tests
```

Resultado observado: **101 passed**, **91% de cobertura total** (`1036` statements, `94` não cobertos). A configuração [`packages/edx-core/pyproject.toml`](../../packages/edx-core/pyproject.toml) declara `fail_under = 95`; portanto, a cobertura observada **não atinge o limite configurado**. O módulo de inteligência industrial teve 66% de cobertura e Hollomon–Jaffe 89% na execução observada; demais percentuais por módulo aparecem no relatório do comando.

### Categorias cobertas pelos testes

| Categoria | Evidência presente |
|---|---|
| Contratos SI / unidades | Conversão Pint para K, s e Pa; rejeição de dimensão incompatível, escalares inválidos, composição acima de 100 wt.% e objetos imutáveis. |
| Invariantes dimensionais / propriedade | Testes `hypothesis` para faixa de fração martensítica, monotonicidade do Hollomon–Jaffe e Arrhenius; verificação dimensional de difusividade em m²/s. |
| Benchmarks de equações | Valores de referência exercitados para Andrews, Koistinen–Marburger, Hollomon–Jaffe e Arrhenius com tolerâncias declaradas nos testes. Não há benchmark Grossmann. |
| Guardrails de domínio | Composição de aço ferramenta fora do domínio Andrews, temperatura fora da faixa registrada, microestrutura e parâmetros inválidos; validação de registry malformado. |
| Solvers numéricos | Fick explícito/implícito, conservação sob fluxo nulo, estabilidade explícita; solver térmico para placa/cilindro, conservação de energia, fronteiras convectiva/radiativa, passos grandes e não convergência. |
| Monte Carlo e recibos | 1000 amostras, dispersão, quantis 95%, composição incerta, rejeição de incerteza inválida, fallback físico e campos de proveniência. |
| Calibração híbrida | `GroupKFold` sem sobreposição de heat/furnace conectado, adição somente do resíduo, fallback em outlier e entradas inválidas. |
| Segregação de dados | Repositórios em memória/JSON filtram por tenant; acesso a benchmark público exige opção explícita; identificadores ambíguos rejeitados. |
| Produtos industriais | Dataset Thermo sintético de 25 lotes, parser CSV/linhas, ranking e propriedades desconhecidas, Archard exige dureza Pa medida, projeção econômica. |
| API | Registry, receipt de temperaturas críticas, erro 422 fora de domínio, solvers, upload CSV, ranking, ForgeAI, FailureAI e aprovação da recomendação. O teste XLSX pode ser ignorado se `openpyxl` não estiver disponível. |

O relatório mede cobertura de linhas do pacote Python, não completude de requisitos, qualidade de dados, precisão em planta ou validade de cada hipótese física.

## 2. Execução integral após gerar a documentação

Comando executado após a criação dos documentos:

```text
pytest -q
```

Resultado observado: **111 passed, 1 skipped**, sem falhas, em 11,64 s. O único teste explicitamente opcional na suite da API é a geração/upload XLSX, que usa `pytest.importorskip("openpyxl")`; a execução reportou um skip. Foi emitido um aviso de depreciação Starlette sobre uso de `httpx` com `starlette.testclient`, não uma falha de teste.

A execução de cobertura da seção anterior mede apenas os testes de `edx-core` (101 passaram); não agrega os testes da API.

## 3. Lacunas de homologação identificadas

- Cobertura total de 91% é inferior ao gate configurado de 95%; lacuna mais significativa na inteligência industrial.
- Não há benchmarks de Grossmann nem modelo Grossmann registrado.
- Não foram encontrados testes de MAE, viés ou cobertura empírica de intervalos do calibrador; existe RMSE out-of-fold dos resíduos.
- A validação híbrida é sintética/de teste e não demonstra desempenho por heat, forno, material, planta ou janela temporal real.
- Os intervalos ±0,1% determinísticos do `PredictionOrchestrator` são envelope numérico, não incerteza experimental.
- Os testes não demonstram segurança operacional, autorização por identidade, persistência, recuperação após reinício, segregação em ambiente multi-worker ou controle de alterações do CLP.
- A compatibilidade XLSX depende de `openpyxl`; um teste que usa `pytest.importorskip` não exercita o caminho quando a dependência não está no ambiente.
- A aceitação de uma recomendação não comprova ensaio físico nem substitui revisão do responsável técnico.

## 4. Critérios de aceite propostos para releases futuras

1. **Equações e domínio:** benchmarks rastreáveis para cada modelo registrado; testes de fronteira inclusiva/exclusiva e unidades; toda expansão de domínio acompanhada de evidência e nova versão de registry.
2. **Incerteza:** validar distribuição das entradas com dados experimentais, medir MAE/RMSE/viés/cobertura em holdouts agrupados e publicar critérios quantitativos antes da homologação.
3. **Calibração:** preservar exclusão cruzada por heat/furnace, validar em grupos/planta temporalmente independentes e verificar o detector OOD com falsos positivos/negativos conhecidos.
4. **Cobertura:** elevar o total ao mínimo configurado de 95% sem confundir cobertura de linhas com validade científica.
5. **Dados e governança:** identidade corporativa, autorização de tenant/planta no servidor, armazenamento persistente, trilha append-only, versionamento de dados/modelos e prova de autorização de calibração.
6. **Uso industrial:** validação experimental acompanhada, limites de operação aprovados por Engenharia e comprovação de que nenhum fluxo de recomendação escreve em CLP sem procedimento autorizado.

## 5. Estado de execução

- Suite integral pós-documentação: `pytest -q` — **111 passed, 1 skipped**, 1 aviso de depreciação.
- Cobertura `edx-core`: `pytest --cov=edx_core -q packages/edx-core/tests` — **101 passed, 91%** (1036 statements, 94 não cobertos), abaixo do valor `fail_under=95` declarado no projeto.
