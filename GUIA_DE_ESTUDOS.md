# Guia de estudos — TechStock

## 1. Siga um fluxo

Cadastre um produto de teste com mínimo 3. O saldo inicial é zero. Registre entrada de 10 e saída de 7. O saldo 3 gera um alerta por estar **no limite**. Depois tente sair com mais 4. A operação deve ser recusada: saldo e histórico não mudam.

Abra `app.py` e procure `handle` e o formulário de movimentação. O Streamlit reexecuta o script em cada interação; só a submissão do formulário chama a regra que grava. Em `techstock/estoque.py`, `move` valida a quantidade e abre a transação; `_record` lê o saldo, confere a regra e grava os dois registros. `techstock/db.py` abre e fecha a conexão e configura as restrições.

## 2. Entenda as tabelas e as consultas

`products` guarda SKU único, nome, categoria, saldo, mínimo e a flag de ativo. `movements` guarda tipo, quantidade, data, observação e o ID do produto. A chave estrangeira impede movimentos de IDs inexistentes. Excluir no catálogo arquiva o produto de saldo zero; não apaga o histórico.

```python
# Marcador ? recebe o valor separado da instrução SQL.
linhas = conexao.execute(
    "SELECT sku, name FROM products WHERE active=1 AND category=?",
    ("Acessórios",),
).fetchall()
```

A busca usa `INSTR` para correspondência parcial literal entre nome ou SKU. O filtro de alerta compara `quantity <= minimum`. Para o histórico, `JOIN products` recupera o nome atual do item pelo ID; um nome editado aparece com seu valor mais recente, não como uma fotografia do cadastro antigo.

`BEGIN IMMEDIATE` reserva a escrita antes de ler o saldo. Se duas saídas de 5 chegam para um saldo 6, a segunda precisa esperar ou falhar; não consegue confirmar outra retirada usando o saldo antigo. Uma exceção faz rollback do saldo e do movimento juntos. A atualização não deve depender somente de validação visual.

## 3. Como testar

`tests/test_estoque.py` usa SQLite temporário para validar cadastro, edição, exclusão lógica, indicadores, CSV, entradas e saídas. O teste concorrente espera uma saída válida e outra rejeitada. `tests/test_app.py` executa o script do Streamlit, cadastra um produto, movimenta e verifica a mensagem de erro e o histórico. Os testes não usam o banco da demonstração.

## 4. Exercícios

1. Faça uma consulta com `GROUP BY category` para comparar quantidade de produtos e total de unidades de cada categoria.
2. Adicione um filtro de intervalo de datas ao histórico. Primeiro defina em um teste se as datas inicial e final entram no período. Use parâmetros SQL.
3. Acrescente um filtro de mínimo e uma mensagem quando o CSV filtrado não tiver linhas. Verifique que o cabeçalho continua presente.
4. Teste um produto cujo nome tem acento e uma observação com ponto e vírgula. Leia o CSV com `csv.DictReader(..., delimiter=";")`.
5. Use `git switch -c estudo/filtro-periodo`. Depois rode `python -m pytest -q` e faça um commit descrevendo por que a mudança foi feita.

## 5. Para entrevista

- **Qual problema resolve?** Explicar o saldo e a reposição sem sobrescrever a trilha de movimentações.
- **Por que SQLite?** É um banco relacional em arquivo e não precisa de servidor. Para uso de várias lojas, eu avaliaria concorrência, permissões, backups e hospedagem.
- **Por que não apagar produtos?** Para manter o vínculo com os movimentos. O saldo zerado evita remover unidades da visão operacional sem registro.
- **Como sabe que uma saída inválida não foi gravada?** Mostre o teste que confere separadamente a mensagem, o saldo e a quantidade de linhas no histórico.
- **O que ainda não existe?** Usuários, permissões, rastreio de edição de cada campo e backups automáticos. Não apresente isso como pronto.

Rodrigo definiu o problema, os requisitos e a stack. A implementação, os testes e o guia foram produzidos com assistência de IA. Depois de estudar o fluxo e implementar um exercício, descreva na entrevista exatamente o que você executou, revisou ou mudou pessoalmente.
