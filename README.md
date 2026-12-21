# Monitor de discurso de ódio em português

**React · TypeScript · FastAPI · PyTorch · Transformers**

Como distinguir um ataque de uma denúncia quando os dois textos usam palavras parecidas? Este projeto de Ciência da Computação da UNIJUÍ explora essa pergunta comparando as decisões de quatro modelos de linguagem sobre publicações do X.

[Experimentar o painel](#demonstração) · [Ver o classificador](back/src/classificador.py) · [Conhecer os testes](back/src/test_seguranca.py) · [Privacidade](SEGURANCA.md)

## Demonstração

O painel abre com **dados fictícios**. Você só precisa de Git e Node.js 22.12 ou superior com npm. A demonstração dispensa Python, login no X e download de modelos.

~~~sh
git clone https://github.com/GabrielPlagensS/TCC-publico.git
cd TCC-publico/front
npm ci
npm run dev
~~~

Abra [localhost:5173](http://localhost:5173). Escolha duas categorias e clique em **Buscar tweets**. Compare o gráfico de categorias com os casos marcados para revisão e baixe o CSV para conferir os votos por modelo.

> A demonstração simula previsões e tempos de processamento. Os valores exibidos não são métricas da pesquisa. Nenhum registro coletado ou modelo treinado acompanha este repositório.

## Como funciona a análise local

~~~mermaid
flowchart TD
    A[Interface React] --> B[API FastAPI]
    B --> C[Coleta com Playwright]
    C --> D[Remoção de duplicatas]
    D --> E[Classificação por modelo]
    E --> F{Consenso suficiente?}
    F -->|Sim| G[Categoria sugerida]
    F -->|Não| H[Revisão humana]
    G --> I[Painel e exportação]
    H --> I
~~~

## O que o monitor analisa

O usuário escolhe as categorias de busca, os modelos e a quantidade de publicações por consulta. A coleta abrange **racismo, misoginia, capacitismo e intolerância religiosa**, além de consultas neutras para comparação.

O tema da busca e a classificação do texto são campos distintos. Uma publicação encontrada por uma consulta sobre racismo, por exemplo, pode estar denunciando uma agressão. O painel permite examinar o texto junto das previsões antes de interpretar o resultado.

| Etapa | Como funciona |
| --- | --- |
| Coleta | O Playwright abre um perfil dedicado do navegador e pesquisa publicações no X. |
| Classificação | mDeBERTa, XLM-R e TuPy distinguem categorias. O HSP indica presença ou ausência de discurso de ódio. |
| Consenso | O sistema compara os votos e a confiança dos modelos. Quando os critérios não são atendidos, sinaliza o texto para revisão. |
| Análise | A interface apresenta gráficos e resultados individuais. O usuário pode baixar um CSV e o back-end gera arquivos CSV e Excel. |

> **Limite da pesquisa** — A concordância entre modelos não mede, por si só, a precisão das previsões. A seleção por termos de busca também limita as conclusões à amostra coletada.

## Execução opcional com dados reais

<details>
<summary>Configurar o ambiente local e a conta de pesquisa</summary>

Use dois terminais PowerShell abertos na raiz deste projeto. Encerre a demonstração antes de iniciar a interface em modo local.

Para a execução local, use Python 3.11 ou 3.12, Node.js e conexão com a internet. O primeiro uso pode demorar enquanto os modelos selecionados são baixados.

### 1. Inicie a API no primeiro terminal

```powershell
cd back
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe src\api.py
```

Mantenha o terminal aberto. A API escuta em `127.0.0.1:8000` e exibe uma chave temporária de acesso ao monitor.

### 2. Inicie a interface no segundo terminal

```powershell
cd front
npm.cmd ci
$env:VITE_USAR_MOCK = "false"
npm.cmd run dev
```

### 3. Faça a primeira busca

1. Abra [localhost:5173](http://localhost:5173) e cole a chave da API na tela de entrada.
2. Selecione os modelos, as categorias e a quantidade de publicações por consulta.
3. Clique em **Buscar tweets**. Se o navegador solicitar login, informe as credenciais do X somente em `x.com`.
4. Acompanhe o progresso e confira os casos marcados para revisão. Os arquivos gerados pela API ficam em `back/data/` quando iniciada conforme os comandos acima.

**Privacidade** — A sessão local expira após 30 minutos de inatividade. Sair do monitor mantém os cookies do X no perfil dedicado. Para removê-los, use **Apagar cookies do X** antes de sair. Textos podem identificar pessoas mesmo após a remoção de links e menções. Mantenha as exportações fora do Git e consulte o [guia de segurança](SEGURANCA.md).

</details>

## Treinamento e avaliação

O treinamento do BERTimbau é opcional. Depois de coletar exemplos suficientes, execute os comandos abaixo na pasta `back` com o ambiente virtual criado anteriormente.

```powershell
.\.venv\Scripts\python.exe src\limpar_dataset.py --entrada data\resultados_interface.csv
.\.venv\Scripts\python.exe src\treinar_bertimbau.py
```

A preparação separa os dados em treino, validação e teste. Na primeira execução, o treinamento pausa para a anotação humana de `data/preparado/revisao_teste.csv`. Preencha a coluna `categoria` sem consultar as previsões, preserve o texto e a ordem das linhas e execute novamente o comando de treinamento.

O relatório em `modelo_treinado/metricas_teste.json` reúne precisão, recall, F1 e matriz de confusão. A referência da avaliação final é a revisão humana da amostra de teste.

## Código e testes

| Diretório | Componentes |
| --- | --- |
| [back/src](back/src) | API FastAPI, sessões, coleta, classificação com Transformers e treinamento com PyTorch |
| [front/src/pages](front/src/pages) | Telas e componentes em React, TypeScript e Tailwind CSS |
| [front/src/service](front/src/service) | Comunicação com a API, dados de demonstração, estatísticas e exportação |

Para executar os testes de segurança com dados fictícios, use o comando abaixo na pasta `back`.

```powershell
.\.venv\Scripts\python.exe src\test_seguranca.py
```

---

Desenvolvido por [Gabriel Plagens Schuinsekel](https://github.com/GabrielPlagensS) · Trabalho de Conclusão de Curso · UNIJUÍ
