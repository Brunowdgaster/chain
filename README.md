# chain — o mesmo cofre em Solidity e Vyper, comparado na mesma EVM

<!-- APRESENTACAO: gerado por p12-toolbelt/lua/apresenta.lua -->

## Sobre este repositório — **P11 de 14**

### O que este projeto faz

**Um programa que guarda dinheiro e não pode ser consertado depois.**

Um *contrato inteligente* é um programa que vive numa blockchain. Ele recebe e
devolve dinheiro de verdade, e tem uma característica brutal: **depois de
publicado, não dá para corrigir**. Um erro de arredondamento vira prejuízo
permanente.

Aqui um "cofre" simples — que aceita depósitos e saques — é escrito **duas
vezes**, em duas linguagens diferentes com filosofias de segurança opostas, e
as duas são executadas **no mesmo estado, lado a lado**, com milhares de
sequências de operações sorteadas.

E há uma **terceira voz**: um sistema de álgebra que calcula o valor
**exato**. Porque quando as duas versões concordam, elas podem estar erradas
**juntas** — e aritmética com casas decimais truncadas é exatamente onde
contratos perdem dinheiro.

### Por que ele existe

Este é o **projeto P11 — `chain`**, o décimo primeiro de **catorze projetos** de um portfólio
cuja finalidade é demonstrar domínio do **maior número possível de
linguagens de programação** — hoje **102 linguagens distintas**, e cada
uma **verificada por execução**, não por aparecer numa lista.

São catorze projetos em **quinze repositórios**: o décimo quinto é o **índice**, que guarda o
plano, o ambiente e a contagem do conjunto — e não é um projeto.

O que isso quer dizer, concretamente: nenhuma linguagem entra na contagem
por ter um arquivo no repositório. Ela entra quando existe uma suíte que a
**roda** e compara o resultado com uma referência independente — e quando
essa suíte passa na integração contínua, numa máquina limpa. São
**121 de 132** itens feitos no conjunto.

O índice — o plano dos catorze projetos, o ambiente completo e a contagem
auditável — está em
**[poliglota](https://github.com/Brunowdgaster/poliglota)**, onde este repositório
aparece como **P11**.

### As três linguagens deste projeto

- **PARI/GP**
- **Solidity**
- **Vyper**

O plano deste projeto previa **cinco**, e **três** estão feitas. O que falta
está nomeado no `ROADMAP.md` do índice, com o motivo — e o motivo nunca
é *"depois eu vejo"*: é hardware que não existe aqui, conta paga, ou
permissão que o ambiente nega.

### As ferramentas usadas, e por quê

O mesmo cofre em **Solidity e Vyper**, com *fuzzing* diferencial. As duas
rodam na mesma EVM, então a comparação isola a **linguagem** — e o modelo de
segurança diferente de cada uma é exatamente o que o `diff` revela.

A ferramenta mais importante é a terceira: **`pari-gp`**, um sistema de
álgebra computacional, serve de **autoridade aritmética**. Quando Solidity e
Vyper concordam, podem estar errados juntos — aritmética de ponto fixo com
divisão truncada é onde contratos perdem dinheiro. O PARI/GP calcula o valor
**exato**, e não tem como errar do mesmo jeito.

Toda ferramenta instalada para este portfólio está registrada no
**[AMBIENTE.md](https://github.com/Brunowdgaster/poliglota/blob/main/AMBIENTE.md)**
do índice — com versão, tamanho em disco, **o comando que a desinstala**
e o motivo de ela existir. **Nada foi pago**: a regra declarada do
portfólio é usar apenas o que é gratuito e sem cadastro.

### Como foi desenvolvido

Catorze casos dirigidos e **200 sequências de fuzzing semeado** (2000 na
CI, com outra semente — porque reusar a semente é testar o mesmo caminho duas
vezes). E **duas divergências são exigidas**: o Vyper *tem de* recusar laço
ilimitado, e o cofre sem guarda *tem de* ser drenável. Um verificador que só
confirma o que já funciona não mede nada.

Este repositório era um esqueleto vazio até 2026-12-01. Três itens do plano
(Move, Cairo, Rust/Solana) seguem pendentes, e o motivo está declarado: eles
exigem **executar binários de toolchain baixados**, o que o ambiente de
desenvolvimento nega por política de permissão — não por custo.

O método é o mesmo nos catorze repositórios: **a afirmação
vem sempre com o comando que a verifica**. Quando uma ferramenta falta, a
suíte diz `pulado` em vez de passar em silêncio — e a variável de
ambiente **`P11_EXIGE=1`** transforma pulo em falha, que é o modo que a
integração contínua usa. *Verde porque a ferramenta faltou* não é verde.

<!-- FIM APRESENTACAO -->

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
| **PARI/GP** (`\\`, o operador óbvio) | **`-4`** |

Um programador vindo de Python escreve `//` esperando arredondamento para baixo
e recebe truncamento para zero. O sinal sai errado, e **nada avisa** — porque
o operador é o mesmo.

O PARI/GP, trazido depois como **autoridade exata**, cai no mesmo lado errado
que o Python — e com o `%` também. Ver a seção dele abaixo: uma verdade de
referência com o operador óbvio seria **pior que nenhuma**.

O mesmo vale para `%`: `SMOD` dá o sinal do **dividendo** (`-7 % 2 == -1`),
enquanto o Python dá o sinal do **divisor** (`+1`).

## PARI/GP: a terceira voz, porque concordância não é correção

Comparar Solidity com Vyper na mesma EVM é forte — e **não é suficiente**. É
concordância. Se as duas linguagens compilassem a **mesma leitura errada** da
especificação, esta suíte ficaria verde.

E há motivo concreto para desconfiar: as duas emitem as **mesmas instruções**
`SDIV` e `SMOD`. Um erro de entendimento sobre o que elas fazem com negativos
apareceria **idêntico nas duas**, invisível ao diferencial.

O [`gp/exato.gp`](gp/exato.gp) não executa EVM nenhuma. Ele calcula o saldo
esperado em **inteiros exatos e ilimitados**, a partir da especificação
escrita, e é a **autoridade**: os contratos são conferidos contra ele.

Os **14 casos dirigidos concordam com a aritmética exata**, e não apenas entre
si.

### O achado: a ferramenta trazida como verdade exata discorda da EVM

A tentação é escrever `a \ b` e `a % b` no PARI — é o que qualquer um
escreveria. Medido na versão 2.17.3:

| operação | PARI/GP (padrão) | EVM |
|---|---|---|
| `-7` ÷ `2` | **−4** (piso) | **−3** (trunca para zero) |
| `-7` mod `2` | **1** (sempre não-negativo) | **−1** (sinal do dividendo) |

**Os dois operadores óbvios do PARI discordam da EVM** — e discordam
exatamente nos casos negativos, que são os que este projeto existe para
testar. Uma "verdade de referência" assim seria **pior que nenhuma**, porque
carregaria autoridade.

O modelo usa `truncate(a/b)` sobre o **racional exato**, e deriva o resto daí:

```gp
sdiv(a, b) = truncate(a/b);
smod(a, b) = a - b*sdiv(a, b);
```

> É a mesma armadilha que este README já registra do lado Python: `-98 // 2`
> deu `-49` nas três linguagens e **não provava nada**, porque −98 é par. A
> ferramenta nova trouxe o mesmo erro por outro caminho.

### E a guarda pode falhar

`python/contra_exato.py --mutante` troca o truncamento por **piso** no modelo
— exatamente o erro acima — e exige que os casos negativos acusem. **Detectado
em 3 casos.** O mais claro: `render(-250)` sobre saldo 3 dá `3 + ⌊−0,075⌋ = 2`
com piso, e `3 + 0 = 3` com truncamento.

O mutante é **gerado por substituição**, não versionado como arquivo paralelo:
um `exato_piso.gp` commitado ficaria defasado na primeira mudança do modelo, e
um mutante defasado pode passar a ser detectado por outro motivo — ou por
nenhum.

### O que só a aritmética ilimitada enxerga

Dois lugares onde um inteiro de 256 bits não consegue decidir sobre si mesmo:

- **o produto intermediário.** `saldo * taxa` estoura por si no Solidity 0.8,
  mesmo quando o resultado final caberia. Decidir isso exige o **produto
  exato**, que é justamente o que a linguagem de inteiro limitado não pode
  calcular.
- **`int256.min / -1`** vale `2²⁵⁵`, que **não cabe** em `int256` — o Solidity
  reverte com `Panic(0x11)`. Sem o teto imposto à mão, o modelo diria `2²⁵⁵` e
  **acusaria os dois contratos de estarem errados**, quando o errado seria o
  modelo.

### As chaves `{ }` não são estilo, são sintaxe

O GP lê arquivos por **linha lógica**: uma expressão que atravessa linhas
precisa estar entre chaves. Sem elas o parser para na primeira linha e **pula o
arquivo inteiro** — e o erro seguinte é pior que o primeiro, porque em PARI uma
variável indefinida **não é erro: é um polinômio** na própria incógnita. O
sintoma vira `incorrect type in gtos (t_POL)` numa linha que não tem nada de
errado.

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
| **PARI/GP** | aritmética exata e ilimitada como **autoridade**, em vez de concordância entre as duas EVMs | ✅ feito |
| **Move** | recursos lineares: um valor que o **tipo** impede de duplicar | a fazer |
| **Cairo** | prova de execução, onde o custo é o número de passos provados | a fazer |
| **Rust** | contrato para uma VM não-EVM (Solana/CosmWasm), para sair da EVM | a fazer |

As três que faltam **não dependem de cadastro**: `scarb` (Cairo) e os CLIs de
Move e Solana são downloads públicos. Entram pela mesma porta das duas
primeiras — um contrato, uma suíte que compara, e a divergência medida em vez
de afirmada.

## Licença

MIT — ver [LICENSE](LICENSE).
