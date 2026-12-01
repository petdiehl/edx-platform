# 02 — Compêndio matemático e modelos físicos

Este compêndio transcreve as equações implementadas em [`scientific_lib/`](../../packages/edx-core/src/edx_core/scientific_lib/) e [`physics_engine/`](../../packages/edx-core/src/edx_core/physics_engine/), e as regras de decisão de [`industrial_decision.py`](../../packages/edx-core/src/edx_core/intelligence/industrial_decision.py). Coeficientes, domínios e referências são os do código/registry, não especificações adicionais.

Todos os nove identificadores presentes no registry auditado têm versão `1.0.0`. As equações físicas/modelos computacionais implementados são os cinco primeiros identificadores abaixo; os outros quatro identificam funções decisórias EDX descritas na seção 6.

## Convenções de unidades

- Composição nas fórmulas de Andrews: valor numérico em **% massa (wt.%)**, não fração mássica.
- Temperaturas de entrada/saída dos modelos Core: K, salvo quando uma API industrial declara explicitamente °C.
- Tempo dos modelos Core: s; o Hollomon–Jaffe converte s para h internamente.
- Os resultados de `CalculationReceipt` registram unidades, mas não há verificador dimensional geral do texto de unidade.

## 1. EDX-CRIT-ANDREWS-1965 — temperaturas críticas

**Status:** função e despacho implementados; regressão do exemplo publicado e domínio composicional testados.  
**Referência no registry:** Andrews, K. W. (1965), “Empirical formulae for the calculation of some transformation temperatures”, *JISI*, 203, 721–727.

As relações retornam primeiro °C e são convertidas para K por soma de 273,15:

$$
T_{\mathrm{Ac1},K} =
723 - 10.7\,Mn - 16.9\,Ni + 29.1\,Si + 16.9\,Cr + 6.38\,W + 273.15
$$

$$
T_{\mathrm{Ac3},K} =
910 - 203\sqrt{C} - 15.2\,Ni + 44.7\,Si + 104\,V + 31.5\,Mo + 13.1\,W + 273.15
$$

$$
T_{\mathrm{Ms},K} =
539 - 423\,C - 30.4\,Mn - 17.7\,Ni - 12.1\,Cr - 7.5\,Mo + 273.15
$$

| Termo | Unidade/uso |
|---|---|
| `C`, `Mn`, `Ni`, `Si`, `Cr`, `W`, `V`, `Mo` | % massa, como percentagem numérica; por exemplo, `C=0.20` representa 0,20 wt.%. |
| Constantes 723, 910, 539 | °C. |
| Coeficientes lineares composicionais | °C por ponto percentual em massa (`°C/(wt.%)`). |
| Coeficiente 203 no termo `sqrt(C)` | °C por raiz de ponto percentual (`°C/√(wt.%)`). |
| 273,15 | conversão °C → K. |
| `Ac1`, `Ac3`, `Ms` | K. |

**Domínio:** classe declarada “carbon and low-alloy steels”; `C [0, 0.6]`, `Mn [0, 2]`, `Si [0, 2]`, `Ni [0, 5]`, `Cr [0, 3]`, `Mo [0, 1]`, `V [0, 1]`, `W [0, 2]` wt.%. Elemento diferente desses limites com valor diferente de zero é rejeitado como não calibrado. Extrapolação de composição lança `OutOfDomainError`; o endpoint de predição a converte em 422 estruturado.

**Hipóteses/restrições:** fórmula empírica, composição em wt.%; não substitui medição de temperatura crítica ou qualificação do ciclo. Não há domínio de tamanho de grão registrado para esta equação.

## 2. EDX-MART-KM-1959 — fração martensítica Koistinen–Marburger

**Status:** implementado, com limites de fase e regressão de valor testados.  
**Referência:** Koistinen, D. P. & Marburger, R. E. (1959), *Acta Metallurgica*, 7, 59–60. DOI: `10.1016/0001-6160(59)90170-1`.

$$
f_M = f_{\gamma,\mathrm{disp}}
\left[1-\exp\left(-\alpha\left(M_s-T\right)\right)\right],
\qquad \alpha = 0.011\ \mathrm{K}^{-1}
$$

| Variável | Unidade/domínio |
|---|---|
| `T`, `Ms` | K; ambos positivos e exige-se `T < Ms`. |
| `f_{\gamma,\mathrm{disp}}` | fração de austenita disponível, adimensional, `[0,1]`. |
| `f_M` | fração martensítica, limitada no código a `[0, f_{\gamma,\mathrm{disp}}]`. |
| `α` | `0.011 K⁻¹`, coeficiente fixo no módulo. |

**Guardrails:** relação `temperature_k < martensite_start_k` e fração disponível `[0,1]` são verificadas. O registry declara `initial_microstructure=["austenite"]`, mas a função de fração martensítica não recebe nem valida um campo de microestrutura inicial; portanto, essa declaração não é aplicada pelo caminho atual do cálculo. Violações dos guardrails efetivamente executados resultam em `OutOfDomainError`.

**Hipóteses/restrições:** transformação aplicada à austenita disponível e coeficiente convencional fixo; não calcula cinética dependente do tempo nem outras fases.

## 3. EDX-TEMP-HJ-1945 — parâmetro Hollomon–Jaffe

**Status:** implementado; teste de equação/referência e limites térmicos.  
**Referência:** Hollomon, J. H. & Jaffe, L. C. (1945), “Time-temperature relations in tempering steel”, *Metals Technology*, H.T. 1010.

$$
P_{\mathrm{HJ}} =
T_K\left[C+\log_{10}\left(t_h\right)\right],
\qquad t_h = \frac{t_s}{3600}
$$

| Variável | Unidade/domínio |
|---|---|
| `T_K` | K; domínio operacional `[473.15, 973.15]`. |
| `t_s`, `t_h` | duração fornecida em s, positiva; convertida para h antes do logaritmo. |
| `C` | constante empírica finita, adimensional no código; deve ser selecionada para material/processo. |
| `P_HJ` | K, parâmetro equivalente. |

**Guardrails:** temperatura fora do intervalo lança `OutOfDomainError`; duração deve ser finita e `>0`; `C` deve ser finito. **Restrição registrada:** revenimento isotérmico equivalente, sem endurecimento secundário.

## 4. EDX-DIFF-FICK-1975 — difusividade Arrhenius e difusão de Fick

**Status:** ambas as rotinas existem. O `PredictionOrchestrator` emite recibo para o cálculo de Arrhenius; `solve_fick_1d()` é chamado diretamente e não está exposto como endpoint próprio.  
**Referência registrada:** Crank, J. (1975), *The Mathematics of Diffusion*, 2nd edition, Oxford University Press. O código não registra uma referência original separada para a forma Arrhenius.

### Difusividade

$$
D(T) = D_0\exp\left(-\frac{Q}{RT}\right),
\qquad R=8.31446261815324\ \mathrm{J\,mol^{-1}\,K^{-1}}
$$

`D` e `D₀` em m²/s; `Q` em J/mol; `T` em K. `D₀` e `Q` devem ser finitos e não negativos. Domínio registrado para T: `[673.15,1473.15] K`; temperatura fora da faixa lança `OutOfDomainError`. Não existem limites registrados por material para `D₀` ou `Q`; são parâmetros fornecidos pelo chamador.

### Segunda lei de Fick em malha uniforme

$$
\frac{\partial c}{\partial t}=D\frac{\partial^2c}{\partial x^2},
\qquad r=\frac{D\,\Delta t}{\Delta x^2}
$$

$$
c_i^{n+1}=c_i^n+r(c_{i-1}^n-2c_i^n+c_{i+1}^n)
\quad\text{(explícito, nós interiores)}
$$

Para as extremidades de fluxo nulo, o esquema explícito usa:

$$
c_0^{n+1}=c_0^n+2r(c_1^n-c_0^n),\qquad
c_{N-1}^{n+1}=c_{N-1}^n+2r(c_{N-2}^n-c_{N-1}^n)
$$

O método explícito bloqueia `r > 0.5`.

O método implícito resolve:

$$
A\mathbf{c}^{n+1}=\mathbf{c}^{n},
\qquad A_{ii}=1+2r,\quad A_{i,i\pm1}=-r
$$

As entradas fora da diagonal nas linhas de extremidade são `-2r`, implementando fluxo nulo; para o sistema implícito, isso equivale a:

$$
A_{0,1}=A_{N-1,N-2}=-2r,\qquad
A_{ii}=1+2r,\qquad A_{i,i\pm1}=-r\ \text{nos nós interiores}
$$

Trata-se de Euler implícito, não Crank–Nicolson. `c` é concentração (unidade depende do dado, mantida pelo solver); `x` em m; `t` em s; `D` em m²/s. Requer pelo menos 3 nós, dados finitos, `D≥0`, `Δx, Δt>0`, passos inteiros `≥0`; método apenas `explicit` ou `implicit`. O solver não aplica limite de domínio registrado às concentrações nem ao `D` diretamente.

**Hipóteses do registry:** difusividade isotrópica e espacialmente constante para o solver 1D; fronteiras sem fluxo. O esquema Fick não implementa condição de contorno convectiva.

## 5. EDX-HEAT-FOURIER-1D — condução térmica transitória 1D

**Status:** solver finito-volume Crank–Nicolson com iteração da fronteira radiativa; testes de conservação de energia, resfriamento, estabilidade e guardrails.  
**Referência registrada:** Crank, J. (1975), *The Mathematics of Diffusion*, 2nd edition, Oxford University Press.

A equação contínua é:

$$
\rho c_p\frac{\partial T}{\partial t}
=\nabla\cdot(k\nabla T)+\dot q'''
$$

Para cada volume de controle `i`, a discretização trapezoidal temporal aplicada aos fluxos condutivos é:

$$
\rho c_p V_i\frac{T_i^{n+1}-T_i^n}{\Delta t}
=\frac{1}{2}\left[(K T^n)_i+(K T^{n+1})_i\right]
+\dot q'''V_i+\delta_{i,s}\,\frac{q_s^n+q_s^{n+1}}{2}
$$

`K` é a matriz de condução construída com condutâncias `G_f = k A_f/Δx`. Na superfície:

$$
q_s(T_s)=A_s\left[
h(T_\infty-T_s)+\varepsilon\sigma(T_\infty^4-T_s^4)
\right]
$$

Na equação de balanço, `q_s` é o fluxo total de entrada de calor integrado na área de superfície; a linha acima explicita a área comum `A_s`. A implementação resolve a não linearidade radiativa por iteração tipo Newton, até 50 iterações por passo; tolerância de correção e resíduo `1e-10` em escala de temperatura/energia. Falha de convergência e perfil não finito geram `ArithmeticError`.

| Parâmetro/constante | Unidade SI e valor |
|---|---|
| `ρ` | kg/m³ |
| `c_p` | J/(kg·K) |
| `k` | W/(m·K) |
| `Δx`, `Δt` | m, s |
| `h` | W/(m²·K) |
| `T`, `T∞` | K |
| `ε` | adimensional, `[0,1]` |
| `σ` | `5.670374419 × 10⁻⁸ W/(m²·K⁴)` |
| `q̇'''` | W/m³ |
| Geometria | `plate` (meia espessura simétrica) ou `cylinder` (meio raio simétrico). |

**Domínio exato no registry:** T `[1,3500] K`; `ρ [100,30000] kg/m³`; `c_p [1,10000] J/(kg·K)`; `k [10⁻⁶,1000] W/(m·K)`; `Δx [10⁻⁹,1] m`; `Δt [10⁻¹²,10⁹] s`; `h [0,10⁶] W/(m²·K)`; `ε [0,1]`; `q̇''' [-10¹²,10¹²] W/m³`; geometria `plate|cylinder`. As temperaturas iniciais e ambiente são validadas no domínio registrado. Violação dos limites numéricos registrados resulta em `OutOfDomainError`; número de nós inferior a 3, geometria desconhecida ou `steps` inválido resulta em `ValueError`.

**Hipóteses:** propriedades constantes por passo, domínio 1D simétrico, convecção e radiação somente na superfície exposta, arredores radiativos grandes à temperatura ambiente. Não modela dependência de propriedades com temperatura, transformações de fase, calor latente ou geometria industrial arbitrária.

## 6. Modelos decisórios industriais no registry

Os quatro itens seguintes são cálculos/regras EDX, não modelos metalúrgicos publicados. As referências do registry são definições operacionais internas.

### EDX-STEEL-MCDM-V1 — ranking multicritério

Pesos admitidos: `toughness_mpa_m05`, `conductivity_w_m_k`, `hot_hardness_hrc`, `cost_brl_kg`. Pesos devem ser finitos, não negativos e ter soma positiva. Filtros eliminatórios: dureza mínima e temperatura mínima de serviço, ambas exigindo medidas; restrições coincidentes também eliminam.

O `valid_domain` do registry declara pesos finitos/não negativos com soma positiva e requer medidas de dureza e temperatura de serviço. A função também valida as duas exigências contra os limites mínimos informados e exige volume/massa e preço finitos e não negativos quando fornecidos.

Para candidatos elegíveis, cada critério conhecido é normalizado pelo mínimo/máximo do conjunto elegível:

$$
N_{ij}=\frac{x_{ij}-x_{i,\min}}{x_{i,\max}-x_{i,\min}}
$$

Se o intervalo for zero, o valor normalizado é 1. Para custo:

$$
N_{ij}^{(\mathrm{custo})}=1-N_{ij}
$$

$$
S_j=\frac{\sum_i w_iN_{ij}}{\sum_i w_i}
$$

Critério ponderado ausente mantém `score=null` e `rankable=false`; propriedades ausentes são retornadas em `unknown_properties`. O custo estimado simples por peça é:

$$
C_{\mathrm{peça}}[\mathrm{BRL}]
=m_{\mathrm{peça}}[\mathrm{kg}]\;p_{\mathrm{aço}}[\mathrm{BRL/kg}]
$$

Não considera rendimento, fabricação ou vida útil. Os dados têm unidades misturadas e a pontuação é adimensional. Referência: método decisório EDX/min-max e pesos definidos pelo usuário; não é certificação de material.

### EDX-THERMO-BASELINE-V1 — baseline e projeção energética

Para lotes fornecidos:

$$
e_{\mathrm{esp}}=\frac{\sum_j E_j\,[\mathrm{kWh}]}{\sum_j m_j\,[\mathrm{kg}]},
\qquad
C_{\mathrm{kg\,aprovado}}=
\frac{\left(\sum_j E_j\right)p_{\mathrm{energia}}}
{\sum_{j\in A}m_j}
$$

`C_kg aprovado` é BRL/kg; numerador considera energia de todos os lotes, denominador somente massa aprovada. Retrabalho/refugo e tempo médio são:

$$
r_{\mathrm{retrabalho/refugo}}=
100\,\frac{N-N_A}{N}\ \%,\qquad
\bar t_{\mathrm{patamar}}=\frac{1}{N}\sum_{j=1}^{N}t_j
$$

`N_A` conta lotes com status `aprovado|approved|ok`; o tempo médio é a média aritmética dos tempos de patamar fornecidos. Energia específica por lote usada na detecção é `e_j=E_j/m_j`.

O `valid_domain` do registry declara energia medida/proposta finita e não negativa em kWh e tarifa finita e não negativa em BRL/kWh; o cálculo também exige volume de lotes/mês finito e não negativo.

O desvio energético usa mediana e desvio absoluto mediano (MAD) dos valores `e_j=E_j/m_j`:

$$
\mathrm{MAD}=\operatorname{mediana}_j\left(|e_j-\operatorname{mediana}(e)|\right),
\qquad
e_{\mathrm{limite}}=
\begin{cases}
\operatorname{mediana}(e)+3(1.4826)\,\mathrm{MAD},&\mathrm{MAD}>0\\
1.5\,\operatorname{mediana}(e),&\mathrm{MAD}=0
\end{cases}
$$

Lotes acima do limite são sinalizados. Os sinalizadores opcionais de dureza e temperatura comparam medidas aos limites enviados; ausência de dureza falha o critério quando um mínimo foi solicitado.

$$
\Delta C_{\mathrm{mês}}=(E_{\mathrm{base}}-E_{\mathrm{proposta}})
p_{\mathrm{energia}}\,N_{\mathrm{lotes/mês}},
\qquad
\Delta C_{\mathrm{ano}}=12\Delta C_{\mathrm{mês}}
$$

Valores de energia em kWh, tarifa em BRL/kWh, volume em lotes/mês; resultado em BRL/mês e BRL/ano. O código declara expressamente que a projeção usa energia proposta informada e **não** é otimizador automático.

### EDX-FORGE-ARCHARD-1953 — estimativa de desgaste/custo

$$
H_{\mathrm{quente}}=H_{\mathrm{medido,Pa}}\,r_H,\qquad
\Delta V_{\mathrm{golpe}}=\frac{K\,F_N\,s_{\mathrm{golpe}}}{H_{\mathrm{quente}}}
$$

$$
N_{\mathrm{vida}}=
\left\lfloor\frac{V_{\mathrm{permitido}}}{\Delta V_{\mathrm{golpe}}}\right\rfloor,
\quad
C_{\mathrm{golpe}}=\frac{C_{\mathrm{ferramenta}}}{N_{\mathrm{vida}}},
\quad
C_{\mathrm{campanha}}=
\left\lceil\frac{N_{\mathrm{golpes}}}{N_{\mathrm{vida}}}\right\rceil
C_{\mathrm{ferramenta}}
$$

$$
\Delta C_{\mathrm{campanha}}
=C_{\mathrm{campanha,base}}-C_{\mathrm{campanha,alternativa}}
$$

`K` adimensional; `F_N` em N; `s_golpe` em m/golpe; dureza medida em Pa; volume em m³; vida em golpes; custo em BRL. Retenção de dureza `r_H` é fornecida pelo usuário em `(0,1]`; HRC é mantida para rastreabilidade e **não** convertida para Pa. Requer duas ou mais ferramentas para comparar e vida calculada de ao menos um golpe. A economia é diferença de custo por campanha contra a primeira ferramenta.

O registry declara `archard_coefficient` positivo calibrado, `hardness_pa` medido em Pa e retenção `[0,1]`; o cálculo exige coeficiente/carga/distância/volume permissível positivos e retenção em `(0,1]`, sendo portanto mais restritivo que o limite inferior zero do registry.

**Restrição:** o mecanismo dominante (`Fadiga Térmica`, `Desgaste Abrasivo` ou `Deformação Plástica`) é uma entrada categórica repetida no resultado, não uma previsão do modelo. Retenção a quente, carga, distância, volume permissível e coeficiente Archard são entradas externas; requerem calibração experimental da campanha. Referência: Archard, J. F. (1953), “Contact and rubbing of flat surfaces”, *Journal of Applied Physics*, 24, 981–988.

### EDX-FAILURE-RCA-V1 — registro estruturado

Não há equação de causa-raiz implementada. O modelo registra ocorrência, evidências e hipóteses fornecidas; contabiliza evidências presentes e hipóteses. Checklist requerido: Certificado de Corrida, Perfil de Dureza, Metalografia, Fractografia e Gráfico de Tratamento Térmico. Com evidência faltante, status `Inconclusivo — Ensaios Pendentes`; com checklist preenchido, `Aguardando revisão técnica`. Em nenhum caso o sistema determina automaticamente a causa-raiz. Referência: fluxo/checklist EDX, não um modelo automatizado de RCA.

## 7. Itens explicitamente não encontrados

- **Grossmann (1942):** não há implementação, identificador no registry nem teste nesta árvore.
- **Crank–Nicolson para Fick:** não implementado; Fick oferece explícito e implícito. Crank–Nicolson existe no solver térmico.
- Otimizador que procure automaticamente uma receita térmica ótima, ou um solver acoplado que calcule propriedades metalúrgicas ao longo do ciclo.
- Conversão genérica HRC→Pa ou previsão térmica de retenção de dureza.
- Modelo automático de mecanismo de falha/causa-raiz.
- Referência bibliográfica primária específica para `D₀/Q` do Arrhenius, para os critérios MCDM, ou para baseline de custos além das declarações do registry.
