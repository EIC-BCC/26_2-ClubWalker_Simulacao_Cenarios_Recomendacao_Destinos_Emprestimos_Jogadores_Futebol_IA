# ClubWalker

**Título do TCC:** ClubWalker: Simulação de Cenários e Recomendação de Destinos para Empréstimos de Jogadores de Futebol usando Inteligência Artificial

**Autor:**
- Lucas Carneiro Calmon (ACE Lab / CEFET-RJ)

**Orientação:**
- Prof. Glauco Fiorott Amorim, D.Sc. (Orientador)
- Prof. Lucas Giusti Tavares, M.Sc. (Coorientador)

[PDF do TCC](./Clubwalker_TCC2.pdf)

---

# TL;DR

Os CSVs consolidados já estão disponíveis no repositório. Para reproduzir rapidamente a simulação contrafactual e os resultados principais sem rodar o *web scraping*:

```bash
pip install pandas numpy scipy scikit-learn xgboost imbalanced-learn optuna shap river matplotlib seaborn jupyter
jupyter notebook criacao_base/9.simulacao/teste_metricas.ipynb
```

---

# Descrição Geral

Este repositório reúne a pipeline completa de coleta, tratamento, modelagem e simulação desenvolvida no Trabalho de Conclusão de Curso (Ciência da Computação — CEFET/RJ). O projeto constrói uma base inédita a partir do Transfermarkt com **3.884 empréstimos** de clubes da Série A brasileira (2003–2025) envolvendo **384 clubes receptores** e utiliza Aprendizado de Máquina (**XGBoost + SMOTE**) com 18 variáveis pré-empréstimo para recomendar destinos com maior potencial de valorização de mercado.

A partir do modelo selecionado via metodologia **RMMS**, o **ClubWalker** realiza simulações contrafactuais gerando rankings **Top-15** por atleta em validação temporal *Walk-Forward* (19 temporadas: `06/07` a `24/25`), além de avaliar estratégias de adaptação a *Data Drift* e *Concept Drift* com o detector **DDM** (`river`).

O código permite tanto reproduzir diretamente os experimentos de modelagem e simulação a partir das bases consolidadas quanto reexecutar toda a construção do dataset desde a raspagem inicial.

---

# Funcionalidades

* Coleta e Construção da Base (Transfermarkt)
  * Raspagem automatizada dos clubes da Série A brasileira (2003–2025) e de seus históricos de empréstimos
  * Coleta de valores de mercado das ligas receptoras e dos elencos completos dos clubes de destino
  * Consolidação, limpeza de identificadores e alinhamento de temporadas
* Engenharia de Atributos sem *Data Leakage*
  * Uso exclusivo de 18 variáveis disponíveis antes do empréstimo (perfil do atleta, contexto do elenco receptor e liga/janela)
  * Remoção do atleta emprestado do elenco de destino antes do cálculo de médias e modas por clube e por posição
  * Recálculo dinâmico de variáveis de interação (`match_nacionalidade` e `match_nacionalidade_modaTE`) durante a simulação
* Modelagem e Seleção de Modelos (RMMS)
  * Análise exploratória, correlações e testes estatísticos (Mann-Whitney U e Qui-Quadrado)
  * Busca de modelos e hiperparâmetros com Optuna, balanceamento (`SMOTE`, `ADASYN`, `UNDER`) e explicabilidade meta-analítica via SHAP (`RMMSS.py`)
* Simulação Contrafactual e Monitoramento de *Drift*
  * Ranqueamento Top-15 de clubes candidatos por jogador (`Hit@15`, `Avoidance@15`, `MRR@15`, `ROC-AUC` e `F1-Score`)
  * Validação temporal *Walk-Forward* comparando abordagens Original, Inativa (Top 6), Warmup Estático, Passiva e Esquecimento Dinâmico com DDM

---

# Arquitetura

```mermaid
graph TD;
    A[1. ColetaTimesBR] --> B[2. Tratamento];
    B --> C[3. DadosJogadoresEmprestados];
    C --> D[4. DadosLigasTimesJogadoresEmprestadosForam];
    C --> E[5. ETLTabela];
    D --> E;
    E --> F[6. ElencosTimesJogadoresEmprestadosForam];
    E --> G[7. Juncao];
    F --> G;
    G --> H[8. modelagem];
    G --> I[9. simulacao];
    H --> I;
```

## Estrutura da Pipeline (`criacao_base/`)

1. **`1.ColetaTimesBR/`** — `coletaBrasileirao.py` coleta os clubes da Série A por temporada (`2002`–`2024`) em `dados/`.
2. **`2.Tratamento/`** — `1.juntar.py` e `2.tratamento.py` consolidam os clubes em `dados_brasileirao_consolidados.csv` e extraem IDs e formato de temporada (`02/03`–`24/25`) em `times_brasileirao_refatorado.csv`.
3. **`3.DadosJogadoresEmprestados/`** — `webscrapping_transfermarkt_emprestimos_total.py` raspa o histórico de empréstimos de cada clube/temporada em `dados_emprestimo_brasileirao.csv`.
4. **`4.DadosLigasTimesJogadoresEmprestadosForam/`** — `1coletaLigas.py` e `1coletaLigas_TesteSerieD.py` coletam as ligas receptoras em `1.1dados_ligas/`; `2alterardados_v2.ipynb` processa os valores em `3dadosproc/`; `4juntar.py` consolida tudo em `dados_ligas-emprestimo_consolidados.csv`.
5. **`5.ETLTabela/`** — `transformacaointermediaria.ipynb` cruza empréstimos e ligas, cria o alvo binário `valorbin` e gera `dados_emprestimo_brasileirao_ETL.csv`.
6. **`6.ElencosTimesJogadoresEmprestadosForam/`** — `1.webscrapping_transfermarkt_teaminfo.py` raspa os elencos receptores (`dados_times_emprestados_pelo_brasileirao.csv`); `2.alterarelencos.ipynb` limpa os dados (`*_clean.csv`), remove os emprestados para evitar *data leakage* e calcula médias/modas por elenco e posição (`*_medias.csv`).
7. **`7.Juncao/`** — `juncao.ipynb` une empréstimos e estatísticas de elenco, gerando a base consolidada `emprestimos_brasileirao_final.csv` (3.884 registros, 41 colunas).
8. **`8.modelagem/`** — `RMMSS.py` e `modelagem.ipynb` executam EDA, testes estatísticos, boxplots (`boxplots/`) e a seleção RMMS, salvando `resultadosV1_brasileirao.csv`, `resultadosV2_brasileirao.csv` e `resultadosv2+1.csv`.
9. **`9.simulacao/`** — `RMMSS.py` e os notebooks de simulação contrafactual:
   - `teste_metricas.ipynb`: notebook principal (Ranking Puro Top-15, *Walk-Forward* em 19 temporadas e experimentos com DDM).
   - `treino_50porcento_top15.ipynb`: avaliação complementar com critério híbrido (`Prob >= 0.5 ou Top 15`).
   

---

# Dependências

Este projeto foi desenvolvido em **Python 3.13** (compatível com Python >= 3.10). As principais bibliotecas utilizadas são:

* [pandas](https://pandas.pydata.org/) — manipulação e análise de dados
* [numpy](https://numpy.org/) — operações numéricas e vetoriais
* [scipy](https://scipy.org/) — testes estatísticos (Pearson, Mann-Whitney U, Qui-Quadrado)
* [scikit-learn](https://scikit-learn.org/) — pré-processamento, modelos e métricas de avaliação
* [xgboost](https://xgboost.readthedocs.io/) — classificador principal (`XGBClassifier`)
* [imbalanced-learn](https://imbalanced-learn.org/) — balanceamento de classes (`SMOTE`, `ADASYN`, `RandomUnderSampler`)
* [optuna](https://optuna.org/) — otimização bayesiana de hiperparâmetros
* [shap](https://shap.readthedocs.io/) — explicabilidade meta-analítica na metodologia RMMS
* [river](https://riverml.xyz/) — detector de *Concept Drift* (`drift.binary.DDM`)
* [matplotlib](https://matplotlib.org/) e [seaborn](https://seaborn.pydata.org/) — gráficos e visualizações
* [selenium](https://www.selenium.dev/) e [beautifulsoup4](https://www.crummy.com/software/BeautifulSoup/) — *web scraping* no Transfermarkt (apenas etapas 1, 3, 4 e 6; requer **Google Chrome** instalado)
* [jupyter](https://jupyter.org/) — execução dos notebooks `.ipynb`

---

# Execução

## 1. Instalação


Instale as dependências:
```bash
# Apenas modelagem e simulação (etapas 8 e 9)
pip install pandas numpy scipy scikit-learn xgboost imbalanced-learn optuna shap river matplotlib seaborn jupyter

# Pipeline completa (inclui web scraping das etapas 1, 3, 4 e 6)
pip install pandas numpy scipy scikit-learn xgboost imbalanced-learn optuna shap river matplotlib seaborn selenium beautifulsoup4 jupyter
```

## 2. Execução Rápida (Sem Web Scraping — Recomendado)

Como `criacao_base/7.Juncao/emprestimos_brasileirao_final.csv` e `criacao_base/8.modelagem/resultadosv2+1.csv` já estão no repositório, basta abrir o Jupyter e rodar as etapas 8 e 9:

```bash
jupyter notebook
```

1. *(Opcional)* Execute `criacao_base/8.modelagem/modelagem.ipynb` para reproduzir a EDA e a busca RMMS.
2. Execute `criacao_base/9.simulacao/teste_metricas.ipynb` para reproduzir a validação *Walk-Forward*, o ranking Top-15 e as análises de *drift* (DDM).


## 3. Execução Completa da Pipeline (Etapas 1 a 9)

> **Observação:** Caso queira rodar o *web scraping* do zero, será necessário alterar informações nos arquivos de coleta de dados, buscando links de ligas no Transfermarkt e selecionando temporadas específicas. Por isso, **é recomendado utilizar apenas os dados que já estão disponíveis no repositório** (conforme a [Seção 2](#2-execução-rápida-sem-web-scraping--recomendado)).

Execute os scripts `.py` a partir da **raiz do repositório** e os notebooks `.ipynb` a partir de suas respectivas pastas, na ordem abaixo:

```bash
# Etapa 1 e 2: Clubes da Série A
python criacao_base/1.ColetaTimesBR/coletaBrasileirao.py
python criacao_base/2.Tratamento/1.juntar.py
python criacao_base/2.Tratamento/2.tratamento.py

# Etapa 3: Histórico de empréstimos
python criacao_base/3.DadosJogadoresEmprestados/webscrapping_transfermarkt_emprestimos_total.py

# Etapa 4: Ligas receptoras
python criacao_base/4.DadosLigasTimesJogadoresEmprestadosForam/1coletaLigas.py
python criacao_base/4.DadosLigasTimesJogadoresEmprestadosForam/1coletaLigas_TesteSerieD.py
# -> Executar notebook: criacao_base/4.DadosLigasTimesJogadoresEmprestadosForam/2alterardados_v2.ipynb
python criacao_base/4.DadosLigasTimesJogadoresEmprestadosForam/4juntar.py

# Etapa 5: ETL intermediário
# -> Executar notebook: criacao_base/5.ETLTabela/transformacaointermediaria.ipynb

# Etapa 6: Elencos dos clubes receptores
python criacao_base/6.ElencosTimesJogadoresEmprestadosForam/1.webscrapping_transfermarkt_teaminfo.py
# -> Executar notebook: criacao_base/6.ElencosTimesJogadoresEmprestadosForam/2.alterarelencos.ipynb

# Etapa 7, 8 e 9: Junção, modelagem e simulação
# -> Executar notebook: criacao_base/7.Juncao/juncao.ipynb
# -> Executar notebook: criacao_base/8.modelagem/modelagem.ipynb
# -> Executar notebook: criacao_base/9.simulacao/teste_metricas.ipynb
```

---

## Nota sobre Dados

Os dados utilizados neste repositório são oriundos de informações públicas do [Transfermarkt](https://www.transfermarkt.com.br/) e destinam-se exclusivamente a fins acadêmicos e de pesquisa no âmbito do TCC (CEFET/RJ).
