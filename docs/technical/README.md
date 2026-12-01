# EDX Metallurgical Core — documentação técnica

## Índice mestre

1. [Arquitetura e governança](./01_ARQUITETURA_E_GOVERNANCA.md) — camadas, fluxo, contratos, receipts, domínio e segregação por tenant.
2. [Compêndio matemático e modelos físicos](./02_COMPENDIO_MATEMATICO_E_MODELOS_FISICOS.md) — modelos registrados, equações, parâmetros SI, hipóteses, referências e componentes não implementados.
3. [Inteligência híbrida e incerteza](./03_INTELIGENCIA_HIBRIDA_E_INCERTEZA.md) — Monte Carlo, recibos, validação agrupada, residual ML e fallback OOD.
4. [Contratos API e produtos](./04_CONTRATOS_API_E_PRODUTOS.md) — endpoints, payloads, respostas, erros e status de ThermoAI, SteelAI, ForgeAI, FailureAI e governança.
5. [Relatório de homologação e testes](./05_RELATORIO_HOMOLOGACAO_E_TESTES.md) — categorias, execução, cobertura medida, lacunas e critérios futuros.

## Sumário executivo

O repositório contém contratos SI e guardrails de domínio, cinco modelos científicos/físicos registrados e funções de decisão industrial para baseline térmico, ranking de materiais, desgaste Archard e registro documental de falhas. A API e o portal expõem fluxos desses produtos, mas persistência, autorização corporativa e calibração produtiva não estão concluídas.

Esta documentação limita-se ao comportamento confirmado no código e nos testes. O estado de cobertura observado para `edx-core` foi **91%**, abaixo do `fail_under=95` configurado. “Registrado”, “disponível na API” e “testado” não significam homologação metalúrgica em planta.
