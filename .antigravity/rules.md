# Regras invioláveis para agentes — EDX Metallurgical Core

1. **Isolamento do Core:** este repositório, nesta etapa, contém apenas o núcleo científico/computacional compartilhável. Não adicionar interfaces comerciais, endpoints ou lógica de aplicações ThermoAI, SteelAI, ForgeAI ou FailureAI ao Core.
2. **SI estrito:** cálculos internos usam exclusivamente kelvin (K), segundo (s), metro (m), pascal (Pa), metro quadrado por segundo (m²/s) e unidades SI derivadas. Converter unidades de entrada de forma explícita e rejeitar conversões dimensionalmente incompatíveis. Composição química é expressa em percentual em massa.
3. **Rastreabilidade bibliográfica:** cada modelo e resultado científico identifica uma referência bibliográfica verificável e sua versão. Não introduzir equações ou parâmetros sem registrar a fonte e as hipóteses.
4. **Sem extrapolação:** todas as entradas devem ser verificadas contra os limites versionados em `packages/edx-core/model_registry.yaml` antes do cálculo. Rejeitar extrapolações com `OutOfDomainError`; nunca extrapolar silenciosamente nem ampliar limites para fazer um teste passar.
5. **Recibos obrigatórios:** cada cálculo exposto pelo orquestrador retorna `CalculationReceipt`, incluindo modelo/versão, referência, hipóteses, snapshot de entrada, resultado SI, intervalo de incerteza e avisos.
6. **Telemetria obrigatória:** alterações de status e mensagens relevantes dos agentes são registradas via `.antigravity/hooks/update_office.py`; logs têm timestamp e retenção máxima de 50 entradas.
7. **Validação:** alterações científicas incluem testes de invariantes dimensionais, domínio e/ou regressão bibliográfica conforme aplicável. A CI bloqueia cobertura inferior a 95% e falhas em qualquer categoria.
