# TechStock

Sistema local de estoque para pequenos negócios. Em vez de ajustar o saldo manualmente numa planilha, o operador registra cada entrada e saída e consegue explicar de onde veio a quantidade disponível.

![Painel TechStock rodando com dados fictícios](docs/screenshots/visao-geral.png)

## O que funciona

- Catálogo com cadastro, edição e exclusão lógica de produtos. O SKU é único.
- Entradas, saídas e histórico em UTC. O saldo não pode ficar negativo; saldo e histórico são gravados juntos.
- Busca por nome ou SKU, filtro por categoria e alerta quando saldo ≤ mínimo.
- Painel de produtos ativos, unidades, reposições e movimentos.
- Exportação das visões filtradas em CSV para Excel ou Planilhas. Usa ponto e vírgula e UTF-8 com BOM.
- A demonstração é preenchida automaticamente com dados **fictícios**.

## Executar

Requer **Python 3.12 ou superior**. Em um terminal aberto na pasta do projeto:

```shell
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Abra o endereço mostrado no terminal (normalmente http://localhost:8501). Em **Produtos**, cadastre um item com mínimo 3; use **Movimentar** para adicionar 10, retirar 7 e tentar retirar 4. A última operação é recusada sem alterar o saldo ou o histórico.

Para começar com um banco vazio, defina `TECHSTOCK_MODE=real` antes de iniciar (PowerShell: `$env:TECHSTOCK_MODE="real"`; Bash: `export TECHSTOCK_MODE=real`). A demonstração usa `data/demo.sqlite3` e o modo vazio usa `data/estoque.sqlite3`. Os arquivos são criados localmente e não vão para o Git. O modo “real” separa os dados, mas não torna este protótipo adequado a produção.

## Código e testes

```text
app.py                  Interface e navegação no Streamlit
techstock/db.py          Conexão, schema e transações
techstock/estoque.py     Regras, consultas SQL e exportação
tests/                  Pytest: regras e fluxo pela interface
docs/screenshots/       Capturas reais da demonstração local
GUIA_DE_ESTUDOS.md      Roteiro de prática e perguntas de entrevista
```

```shell
python -m pytest -q
```

Python, SQLite/SQL, Streamlit, Pytest e Git. O app não exige API, conta ou chave. O SQLite mantém a demonstração simples; o aplicativo não oferece autenticação, controle de usuários nem backups. Execute localmente e não exponha na internet com dados reais.

## Desenvolvimento e licença

Rodrigo definiu o problema, os requisitos e as tecnologias. Implementação, testes e documentação foram produzidos com assistência de IA. Não há alegação de uso comercial ou de autoria manual integral. O [guia de estudos](GUIA_DE_ESTUDOS.md) inclui mudanças que podem ser feitas em uma branch própria para ganhar autonomia.

Licença [MIT](LICENSE).
