# EDX Platform

## EDX Industrial Decision Platform

Com Python 3.12+ e Node.js instalados, inicie a API e o frontend juntos:

```bash
./start_stack.sh
```

- Portal industrial: http://localhost:5173
- Core API REST e Swagger: http://localhost:8000/docs

O portal agrupa ThermoAI (auditoria de ciclos CSV), SteelAI (filtros e ranking
multicritério), ForgeAI (estimativa comparativa de desgaste) e FailureAI
(investigação estruturada), além da visão de governança. Entradas, entidades e
resultados devem ser associados a um `tenant_id` e aos IDs de planta,
equipamento, corrida, lote, receita ou matriz aplicáveis.

Todos os cálculos de baseline, ranking, estimativa Archard, projeção financeira
e modelos físicos são executados em `packages/edx-core`. O Model Registry é a
fonte das versões e domínios; extrapolações científicas retornam HTTP 422.
Estimativas exigem validação experimental e revisão do responsável técnico.
O portal não se conecta ao CLP e a aprovação registrada não altera parâmetros
de produção.

Rotas industriais principais:

- `GET /v1/thermo/batches/sample.csv`: exemplo sintético de 25 lotes;
- `POST /v1/thermo/batches/analyze`: CSV (`text/csv`) ou XLSX no corpo da requisição;
- `POST /v1/thermo/recipes/simulate` e `POST /v1/thermo/recommendations/{id}/approve`;
- `POST /v1/steel/rank`, `POST /v1/forge/compare`;
- `POST /v1/failure/investigations`;
- `GET /v1/governance/receipts` e endpoints `/v1/governance/calibration-data`.

**Prontidão operacional:** a API atual mantém aprovações, investigações,
autorizações declaradas e recibos em memória de processo. Antes de produção,
configure armazenamento durável, identidade e autorização corporativa,
segregação tenant comprovada, trilha imutável e validação experimental dos
parâmetros de processo. O registro de autorização de dados documenta uma
declaração submetida e não aciona calibração automaticamente.

Para executar os testes de integração da API:

```bash
python -m pip install -e ./packages/edx-core -e 'services/core-api[test]'
python -m pytest services/core-api/tests
```