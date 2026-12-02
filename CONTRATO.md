# O contrato que as duas linguagens têm de satisfazer

Este projeto escreve **o mesmo cofre** em Solidity e em Vyper, compila os dois
para bytecode EVM, e os executa **na mesma máquina virtual, em processo**, com
as mesmas sequências de chamadas. A prova de equivalência é **comparação byte a
byte** do estado e dos retornos.

Nada aqui depende de uma rede, de um nó ou de uma carteira: a EVM é a do
`py-evm`, embutida pelo `titanoboa`, e roda em memória.

## Por que Solidity *e* Vyper, e não uma delas

Porque as duas compilam para **o mesmo conjunto de instruções**. Qualquer
diferença de comportamento que apareça não é diferença de plataforma: é
diferença de **o que cada linguagem decide gerar** para a mesma intenção
escrita.

É o mesmo desenho do `p01-metal-vm` (dez implementações do mesmo bytecode) e do
`p13-legacy-bridge` (quatro implementações do mesmo lote), aplicado a um alvo
onde um centavo errado é dinheiro de verdade.

## O estado

| campo | tipo | significado |
|---|---|---|
| `saldo` | `int256` | o saldo, que **pode ser negativo** |
| `operacoes` | `uint256` | quantas operações foram aplicadas |

O saldo é **assinado** de propósito. Com `uint256` as duas linguagens
concordariam trivialmente; o interesse está em divisão e resto com sinal, onde
a EVM tem `SDIV`/`SMOD` com semântica própria e cada linguagem decide se a
expõe ou não.

## As operações

Cada uma recebe um `int256` e devolve o saldo novo.

| operação | regra | revete quando |
|---|---|---|
| `depositar(v)` | `saldo += v` | `v <= 0` |
| `sacar(v)` | `saldo -= v` | `v <= 0` |
| `render(taxa)` | `saldo += saldo * taxa / 10000` | `taxa < -10000` |
| `dividir(n)` | `saldo = saldo / n` | `n == 0` |
| `resto(n)` | `saldo = saldo % n` | `n == 0` |

E `operacoes` incrementa em **toda** operação que não reverte.

### Por que `render` divide por 10000 e não multiplica por uma fração

Porque não há ponto flutuante na EVM. `taxa` está em pontos-base (`250` =
2,5 %), e a ordem é `saldo * taxa / 10000` — multiplicar **antes** de dividir,
que é a única ordem que preserva precisão em aritmética inteira.

Inverter a ordem (`saldo * (taxa / 10000)`) daria **zero** para qualquer taxa
menor que 10000, porque `taxa / 10000` é divisão inteira. É o mesmo erro que o
`p13-legacy-bridge` documenta no SQLite, aqui com consequência de dinheiro.

### E o limite de `render` existe para não esconder o teste

`taxa < -10000` reverte porque uma taxa de `-10001` levaria o saldo a trocar de
sinal, e o que o projeto quer medir é **divisão com sinal**, não troca de sinal
por acidente. O limite mantém o sinal do saldo estável e deixa a divisão
visível.

## Onde as duas linguagens podem divergir, e o que a suíte faz com isso

A suíte **não assume** que elas concordam. Ela mede, e cada divergência
encontrada entra aqui com o número ao lado.

| eixo | o que se espera | medido |
|---|---|---|
| divisão com sinal (`-7 / 2`) | as duas truncam para zero (`SDIV`) | ver README |
| resto com sinal (`-7 % 2`) | o sinal segue o **dividendo** (`SMOD`) | ver README |
| estouro de `int256` | as duas revertem | ver README |
| divisão por zero | as duas revertem | ver README |

O que **não** é hipótese e sim fato da linguagem:

* **Vyper não aceita laço ilimitado.** `for i in range(n)` com `n` variável é
  erro de compilação — o limite tem de ser constante. Em Solidity o mesmo laço
  compila e pode consumir todo o gás do bloco. Isso é medido em
  `python/laco_ilimitado.py`, que **exige** que o Vyper recuse;
* **Vyper tem `@nonreentrant` na linguagem.** Em Solidity, a proteção é um
  modificador escrito à mão, e esquecê-la é explorável. Está medido em
  `python/reentrancia.py` com um atacante que funciona contra uma e falha
  contra a outra.

## O que esta comparação NÃO prova

Que uma linguagem é mais segura que a outra. Prova que **as duas geram o mesmo
comportamento para a mesma intenção aritmética**, e que **uma delas recusa
construções que a outra aceita** — o que é informação sobre o compilador, não
sobre quem escreve.

Um contrato Solidity com o guarda de reentrância escrito corretamente é tão
seguro quanto o Vyper. A diferença é que o Vyper **não deixa esquecer**, e essa
diferença é medível.
