# chain — o mesmo cofre em Solidity e Vyper, comparado na mesma EVM

Dois contratos escritos para a **mesma especificação**, compilados para
bytecode EVM, e executados **no mesmo estado, em processo**, com as mesmas
sequências de chamadas. A prova de equivalência é comparação do estado e dos
retornos a cada passo.

> **Status:** 2 das 5 linguagens previstas. Solidity e Vyper completos, com
> **14 casos dirigidos + 200 sequências de fuzzing** e duas divergências
> **exigidas**. Faltam Move, Cairo e Rust — ver [Roadmap](#roadmap).

Projeto 11 de 14 de um portfólio poliglota — índice em
[Brunowdgaster/poliglota](https://github.com/Brunowdgaster/poliglota).

```
bash prepara.sh      # venv + compiladores (uma vez; baixa o solc)
./verifica.sh        # a suíte completa
./verifica.sh --rapido

# e o fuzzing longo, que o CI NÃO roda:
.venv/bin/python3 python/diferencial.py --fuzz 5000 --semente 12345
```

> O fuzzing longo fica fora do CI por medição, não por preguiça. Com 2000
> sequências, duas execuções no runner do GitHub não completaram: a primeira
> terminou como `cancelled` após 802 s com zero linhas de saída, e a segunda
> ficou **3 h 24 min** com um runner atribuído, apesar de o job declarar
> `timeout-minutes: 30`.
>
> Um timeout que não é respeitado indica runner que perdeu conexão sem
> reportar. O CI roda **400 sequências**, e o número maior fica aqui.
>
> **E uma estimativa minha que o próprio CI refutou:** eu havia calculado
> ~2,5 min para as 400, supondo o runner quatro vezes mais lento que esta
> máquina. O medido foi **13 segundos** — o runner é mais *rápido* aqui. Então
> as duas falhas de 2000 não eram de tempo: pelo ritmo medido, custariam
> ~65 s. O que as causou continua desconhecido, e está registrado como
> desconhecido.
>
> A primeira dessas falhas rendeu uma correção real: o laço imprimia **nada**
> durante doze minutos, porque o Python bloqueia o buffer de stdout quando ele
> não é um terminal. Um passo longo que não imprime nada é indistinguível de um
> passo travado — agora há um sinal de vida a cada 100 sequências, com `flush`
> explícito.

Nada aqui depende de uma rede, de um nó ou de uma carteira. A EVM é a do
`py-evm`, embutida pelo `titanoboa`, e roda em memória.

## O resultado, antes de tudo

| | bytecode | erros na ABI |
|---|---|---|
| **Solidity** 0.8.28 | 2010 bytes | `DivisaoPorZero`, `TaxaAbaixoDoLimite`, `ValorNaoPositivo` |
| **Vyper** 0.4.3 | **1278 bytes** | nenhum |

O Vyper gera **36 % menos bytecode** para o mesmo contrato. A causa é
identificável: Solidity 0.8.4+ tem erros customizados — quatro bytes de seletor
cada, mais a entrada na ABI — e o Vyper grava a string da mensagem no `assert`.

E nas 14 sequências dirigidas e 200 de fuzzing (mais de mil chamadas),
**nenhuma divergência de comportamento**.

## Por que Solidity *e* Vyper, e não uma delas

Porque as duas compilam para **o mesmo conjunto de instruções**. Qualquer
diferença de comportamento que apareça não é diferença de plataforma: é
diferença de **o que cada linguagem decide gerar** para a mesma intenção
escrita.

É o desenho do [`p01-metal-vm`](https://github.com/Brunowdgaster/metal-vm) (dez
implementações do mesmo bytecode) e do
[`p13-legacy-bridge`](https://github.com/Brunowdgaster/legacy-bridge) (quatro
implementações do mesmo lote), aplicado a um alvo onde um centavo errado é
dinheiro de verdade.

## A diferença de sintaxe que mais importa: Vyper não tem `/`

```vyper
self.saldo = self.saldo // n    # o único operador de divisão inteira
```

**`/` é erro de compilação em tipos inteiros no Vyper.** A barra simples sugere
divisão exata, e divisão exata não existe na EVM.

O operador é `//`, que vem do Python. **E não tem a semântica do Python:**

| | `-7 / 2` ou `-7 // 2` |
|---|---|
| Solidity (`SDIV`) | `-3` |
| Vyper (`//`, compila para `SDIV`) | `-3` |
| **Python (`//`)** | **`-4`** |

Um programador vindo de Python escreve `//` esperando arredondamento para baixo
e recebe truncamento para zero. O sinal sai errado, e **nada avisa** — porque
o operador é o mesmo.

O mesmo vale para `%`: `SMOD` dá o sinal do **dividendo** (`-7 % 2 == -1`),
enquanto o Python dá o sinal do **divisor** (`+1`).

## O caso que mentia, e a correção que o impede de mentir outra vez

A primeira execução dos casos dirigidos passou em 13 de 13. Um deles era:

```
ok  estouro do produto intermediário   saldo=3213876...602752  ops=2
```

`ops=2` significa que **as duas operações tiveram sucesso**. Não houve estouro
nenhum. Eu havia usado `2^200 × 10^4 ≈ 1,6e64` contra um teto de `5,8e76` no
`int256` — faltavam doze ordens de grandeza.

O caso passou porque as duas linguagens **concordavam**. A comparação
diferencial estava correta; o que estava errado era a afirmação de que aquele
caso testava estouro.

A correção tem duas partes, e a segunda é a que importa:

1. o valor certo — `2^242 × 10^4 ≈ 7,07e76`, que de fato passa do teto;
2. **cada caso dirigido agora declara quantas operações espera ter aplicado.**

Como `operacoes` só incrementa quando a operação **não** reverte, esse número
diz exatamente quais passos reverteram. Um caso rotulado *"reverte nas duas"*
em que nada reverte agora **falha** em vez de dizer `ok`.

> Sem a expectativa declarada, a pergunta *"as duas concordam?"* passava e a
> pergunta *"o caso testou o que o nome dele diz?"* nunca era feita. São
> independentes, e só uma delas estava sendo verificada.

O caso antigo ficou no conjunto, com o rótulo corrigido para *"produto
intermediário que NÃO estoura"* — ele testa algo de valor, só não o que o nome
dizia.

## As duas divergências que a suíte EXIGE

Estas não perguntam "as duas concordam?". Elas afirmam uma diferença específica
e **falham se ela desaparecer** — o mesmo desenho do `--double` no
`p13-legacy-bridge`.

### 1. Vyper recusa laço ilimitado

```
ok  o Vyper RECUSA `for i in range(n)` com n variável
    StructureException: Value must be a literal integer, unless a bound is specified
ok  e ACEITA o mesmo laço com `bound=1024` declarado
ok  o Solidity ACEITA o laço sem limite, sem aviso
```

Um laço cujo número de iterações vem de um argumento pode consumir todo o gás
do bloco. Num contrato que guarda fundos, isso não é lentidão — é um caminho
que nunca termina, e fundos que nunca saem.

O terceiro teste existe para distinguir *"o Vyper recusa laço variável"* de *"o
Vyper recusou este arquivo por outro motivo"*. Sem ele, um erro de sintaxe em
qualquer outra linha faria o primeiro passar pela razão errada.

### 2. Reentrância: o mesmo atacante contra três cofres

```
solidity SEM guarda    reentradas=4  drenado além do depósito=+3.00 ETH
solidity COM guarda    reentradas=1  drenado além do depósito=+0.00 ETH
vyper @nonreentrant    reentradas=1  drenado além do depósito=+0.00 ETH
```

O atacante deposita 1 ETH e **drena 3 ETH que não eram dele** do cofre Solidity
sem guarda. Os dois protegidos resistem.

O cofre em Vyper tem **a mesma ordem errada de operações** no corpo — envia
antes de zerar o saldo. O que o protege é a decoração:

```vyper
@external
@nonreentrant
def sacar():
```

contra as três linhas de `modifier` que o Solidity precisa:

```solidity
uint256 private _travado;
modifier naoReentrante() {
    require(_travado == 0, "reentrancia");
    _travado = 1;
    _;
    _travado = 0;
}
```

### E a conclusão honesta disso

**O Solidity com guarda é tão seguro quanto o Vyper.** A diferença medível não
é de segurança da linguagem — é de **quantas linhas separam o código correto do
código explorável**. Aqui são três linhas contra uma decoração, e três linhas
podem ser esquecidas.

Dizer que "Vyper é mais seguro" seria uma conclusão que os números não
sustentam. O que eles sustentam é que **o Vyper não deixa esquecer**, e isso é
uma propriedade do compilador, não de quem escreve.

## Decisões que mudariam a medição se fossem outras

| decisão | por quê |
|---|---|
| `pragma solidity 0.8.28` **exato** | `^0.8.0` deixaria o compilador escolher, e versões diferentes geram bytecode diferente — a comparação com o Vyper viraria comparação de versões |
| `optimize=False` nos dois | o otimizador muda o bytecode sem mudar o comportamento, e a comparação é de **comportamento**. Ligá-lo exigiria parâmetros equivalentes nos dois, que não existem: o `--optimize-runs` do Solidity não tem correspondente no Vyper |
| saldo `int256` e não `uint256` | com `uint256` as duas concordariam trivialmente; o interesse está em `SDIV`/`SMOD` |
| o fuzzing é **semeado** | uma divergência achada sem semente é uma divergência que não se reproduz. O relatório imprime a semente local, e `--semente <ela> --fuzz 1` repete só a sequência que falhou |
| `estado()` numa chamada | duas leituras separadas poderiam pegar estados de instantes diferentes; a função garante que `saldo` e `operacoes` vêm do mesmo |

## O que NÃO é comparado, e por quê

**Os bytes do revert.** Solidity usa seletores de erro customizado e Vyper
grava a string da mensagem. Exigir bytes iguais mediria a escolha de
representação de erro, não o comportamento — então o harness compara *se*
reverteu e registra, separadamente, o motivo que cada um deu.

**O gás.** Nenhum número deste projeto é um tempo ou um custo de gás. Medir gás
exigiria fixar otimizador, versão de EVM e padrão de acesso a armazenamento nos
dois de forma equivalente, e a equivalência não existe. Enquanto o procedimento
não estiver escrito, a tabela não existe — a mesma decisão que o
[`p04-webstack`](https://github.com/Brunowdgaster/webstack) tomou sobre tamanho
de bundle.

## Roadmap

| linguagem | o que vai mostrar | situação |
|---|---|---|
| **Solidity** | a referência, e o guarda de reentrância escrito à mão | ✅ feito |
| **Vyper** | `//` com semântica de EVM, laço limitado, `@nonreentrant` | ✅ feito |
| **Move** | recursos lineares: um valor que o **tipo** impede de duplicar | a fazer |
| **Cairo** | prova de execução, onde o custo é o número de passos provados | a fazer |
| **Rust** | contrato para uma VM não-EVM (Solana/CosmWasm), para sair da EVM | a fazer |

As três que faltam **não dependem de cadastro**: `scarb` (Cairo) e os CLIs de
Move e Solana são downloads públicos. Entram pela mesma porta das duas
primeiras — um contrato, uma suíte que compara, e a divergência medida em vez
de afirmada.

## Licença

MIT — ver [LICENSE](LICENSE).
