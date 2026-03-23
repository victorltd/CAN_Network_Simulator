# 🏎️ Automotive CAN Bus Simulator (SiL) - V2

Este projeto é um simulador de rede automotiva de alto nível, desenvolvido para entusiastas de engenharia e desenvolvedores que desejam entender como os dados trafegam entre as ECUs (Unidades de Controle Eletrônico) de um veículo real.

Utilizamos o protocolo **UDP Multicast** para simular o barramento físico CAN e a biblioteca **Python-CAN** com arquivos de definição **DBC** para garantir a fidelidade industrial dos dados.

## 🏗️ Arquitetura do Sistema

O simulador é dividido em três módulos independentes (ECUs) que rodam simultaneamente:

* **TCM (Transmission Control Module):** Lê um perfil de direção de um arquivo CSV e dita a marcha atual do veículo.
* **ECM (Engine Control Module):** O "cérebro". Recebe a marcha, calcula a dinâmica do RPM (com limites mecânicos), processa a física da velocidade e calcula o odômetro.
* **ICM (Instrument Cluster Module):** O painel de instrumentos. Escuta a rede e exibe a telemetria consolidada em uma interface limpa.
* **CAN Trace Analyzer:** Aplicativo web para análise offline de logs CAN gerados pelo simulador.
* **Makefile:** Automação para inicialização simultânea dos nós ECUs.

---

## 📊 CAN Trace Analyzer

O **CAN Trace Analyzer** é um aplicativo web desenvolvido com **Streamlit** para análise offline de logs CAN. Ele permite:

- **Visualização de Traces Brutos:** Exibe o tráfego de mensagens CAN em formato tabular, com filtros por ID, busca livre e paginação para lidar com grandes volumes de dados.
- **Decodificação de Sinais:** Utiliza o arquivo DBC para decodificar payloads e exibir valores físicos dos sinais (RPM, velocidade, etc.).
- **Gráficos Interativos:** Plota a evolução temporal de sinais selecionados, com downsampling automático para manter a performance.
- **Interface Sobria:** Design alinhado ao mercado automotivo, com tema escuro e layout profissional.

### Por que foi criado?
Este analisador foi desenvolvido para facilitar a validação e depuração dos dados gerados pelo simulador. Em um ambiente real de engenharia automotiva, os logs CAN são essenciais para diagnosticar problemas, otimizar performance e validar protocolos. Ao invés de depender de ferramentas comerciais caras, este aplicativo permite análise local e gratuita, promovendo o aprendizado prático de redes CAN.

### Como usar:
```bash
pip install streamlit plotly pandas cantools
streamlit run analyzerv2.py
```
Faça upload dos arquivos `.dbc` e `.asc` (log) na interface web e explore as abas de Trace e Gráficos.

---

## 🛠️ Requisitos e Configuração

### Pré-requisitos
* **Python 3.8+**
* **WSL2 ou Linux** (Recomendado para melhor suporte a rede)

### Instalação de Dependências
```bash
pip install python-can cantools
```

### Arquivos do Projeto

Certifique-se de que os seguintes arquivos estão na mesma pasta (ou subpasta `v2/`):

1. `network_v1.dbc` (Definição da Rede)
2. `marchas_profile.csv` (Perfil de Condução)
3. `tcm_node.py`
4. `ecm_node.py`
5. `icm_node.py`
6. `can_sniffer.py` (opcional)
7. `dbc_gen.py` (opcional)
8. `analyzerv2.py` (Analisador de Traces Offline)
9. `Makefile` (Automação de Inicialização)

---

## 📡 Matriz de Comunicação (DBC)

A rede opera com três mensagens principais, totalizando 9 sinais vitais:

| ID (Hex) | Mensagem | Sinal Principal | Frequência |
| --- | --- | --- | --- |
| **0x100** | GEARBOX_STATUS | Marcha, Embraiagem, Temp Transm | 5 Hz (200ms) |
| **0x200** | ENGINE_STATUS | RPM, Acelerador, Temp Motor | 10 Hz (100ms) |
| **0x300** | VEHICLE_DYNAMICS | Velocidade, Odômetro, Consumo | 4 Hz (250ms) |

---

## 🧮 A Física por Trás do Código

A velocidade do veículo ($v_x$) é calculada no ECM utilizando a relação de transmissão real:

$$v_x = \frac{\omega_e \times 2\pi \times R_\omega \times 60}{1000 \times n_g \times n_d}$$

Onde:

* $\omega_e$: Rotação do motor (RPM)
* $R_\omega$: Raio do pneu ($0.326m$)
* $n_g$: Relação da marcha engrenada
* $n_d$: Relação do diferencial ($3.553$)

O **Odômetro** é calculado via integração numérica da velocidade no tempo a cada ciclo de 250ms.

---

## 🚀 Como Executar

Para uma experiência completa, abra **três terminais** simultâneos:

1. **No Terminal 1 (O Motorista/Transmissão):**
```bash
python3 tcm_node.py
```

2. **No Terminal 2 (O Motor/Física):**
```bash
python3 ecm_node.py
```

3. **No Terminal 3 (O Painel/Visualização):**
```bash
python3 icm_node.py
```

Opcional: Para monitorar o tráfego CAN bruto:
```bash
python3 can_sniffer.py
```

---

## 🚀 Execução Automatizada com Makefile

Para facilitar o processo de inicialização, o projeto inclui um **Makefile** que permite iniciar todos os nós ECUs simultaneamente em background com um único comando.

### Por que foi criado?
O Makefile foi desenvolvido para simplificar o workflow de desenvolvimento e testes. Em vez de abrir três terminais separados e executar cada script manualmente, um comando único inicia todos os nós em background, permitindo foco no desenvolvimento e análise. Isso é especialmente útil para demonstrações rápidas, testes automatizados e ambientes onde a eficiência operacional é prioridade, evitando erros manuais e economizando tempo.

### Como usar:
```bash
make start  # Inicia ECM, ICM e TCM em background
make stop   # Para todos os processos
```

---

## 📈 Funcionalidades Implementadas

* ✅ **Corte de Giro (Saturação):** O RPM respeita os limites mecânicos de cada marcha.
* ✅ **Dinâmica Térmica:** O motor e a transmissão aquecem de forma realista com base no uso.
* ✅ **Sistema de Odômetro:** Cálculo persistente da distância percorrida em metros/kilômetros.
* ✅ **Controle Assíncrono:** As ECUs transmitem em frequências diferentes sem interferência, simulando um RTOS real.
* ✅ **Sniffer CAN:** Ferramenta para debug e análise do tráfego da rede.
* ✅ **Personalização de Perfil:** Edite `marchas_profile.csv` para simular diferentes estilos de condução.

---

## 📝 Personalização

Você pode alterar o comportamento da simulação editando o arquivo `marchas_profile.csv`. Adicione novas linhas de tempo e marchas para testar como o motor reage a diferentes cenários de condução!

---

## 📦 Extras e Dicas

- O script `dbc_gen.py` pode ser usado para gerar ou modificar arquivos DBC customizados.
- Os logs `.asc` e `.csv` podem ser usados para análise posterior ou integração com ferramentas de telemetria.
- O projeto pode ser facilmente expandido para incluir mais ECUs, sensores ou lógica de falha.

---

*Desenvolvido como projeto de estudo de Engenharia de Computação e Redes Automotivas.*

---

### Próximo passo sugerido
Agora que a documentação está pronta, você pode criar um arquivo `.zip` do projeto ou preparar o repositório para o GitHub. Considere também criar um script de automação para abrir os três terminais automaticamente!
