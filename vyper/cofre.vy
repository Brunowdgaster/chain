# pragma version ~=0.4.0
"""
@title Cofre — o cofre do `CONTRATO.md`, em Vyper.

Compilado para bytecode EVM e executado na MESMA máquina virtual que a versão
em Solidity (`solidity/Cofre.sol`), com as mesmas sequências de chamadas. A
prova de equivalência é comparação byte a byte do estado e dos retornos.

## O que Vyper faz diferente, e está visível neste arquivo

**1. `@external` é obrigatório e não há padrão.** Em Solidity, uma função sem
modificador de visibilidade era `public` até a 0.5 — e a mudança para
obrigatório foi uma correção de segurança. Em Vyper, a decoração sempre foi
obrigatória: não existe função cuja visibilidade se deduza de omissão.

**2. Não há herança, não há `modifier`, não há sobrecarga.** O arquivo é plano.
Isso custa reuso e compra uma propriedade concreta: para saber o que uma função
faz, não é preciso procurar em outro arquivo o que um modificador silencioso
acrescentou.

**3. Os erros são strings, e não seletores.** Vyper não tem `error` customizado
como Solidity 0.8.4+; `raise "mensagem"` grava a string. A consequência para
este projeto está medida no `README.md`: os dois contratos revertem nos mesmos
casos, mas **o dado do revert é diferente** — quatro bytes de seletor contra a
string. O harness compara "reverteu ou não" e o motivo em cada um, não os bytes
do revert.

## E o que o Vyper NÃO deixa escrever

`for i in range(n)` com `n` variável **não compila**. O limite de um laço tem de
ser uma constante conhecida em compilação, porque um laço ilimitado pode
consumir todo o gás do bloco — e um contrato que pode ficar sem gás no meio de
uma operação é um contrato que pode travar fundos.

Em Solidity o mesmo laço compila sem aviso. Isso está medido em
`python/laco_ilimitado.py`, que **exige** que o Vyper recuse: se uma versão
futura passar a aceitar, o teste falha e esta afirmação precisa ser reescrita.
"""

saldo: public(int256)
operacoes: public(uint256)

# `taxa` em pontos-base: 250 = 2,5 %.
BASE: constant(int256) = 10000


@external
def depositar(v: int256) -> int256:
    # `assert` com mensagem em vez de `raise`: as duas revertem, e o `assert`
    # deixa a condição ao lado do erro. A mensagem é a mesma string nos três
    # pontos onde o valor não é positivo, de propósito -- o harness compara o
    # MOTIVO do revert, e dois motivos iguais têm de ter o mesmo texto.
    assert v > 0, "valor nao positivo"
    self.saldo += v
    self.operacoes += 1
    return self.saldo


@external
def sacar(v: int256) -> int256:
    assert v > 0, "valor nao positivo"
    self.saldo -= v
    self.operacoes += 1
    return self.saldo


@external
def render(taxa: int256) -> int256:
    """
    Rende `taxa` pontos-base sobre o saldo.

    A ordem é `saldo * taxa / BASE`: multiplicar ANTES de dividir é a única
    ordem que preserva precisão em aritmética inteira. Inverter daria zero para
    qualquer taxa abaixo de 10000.

    E o produto intermediário pode estourar `int256` para saldos grandes. Vyper
    verifica estouro em TODA operação aritmética, desde sempre — não houve uma
    era de `SafeMath` aqui, porque a verificação nunca foi opcional.
    """
    assert taxa >= -BASE, "taxa abaixo do limite"
    self.saldo += (self.saldo * taxa) // BASE
    self.operacoes += 1
    return self.saldo


@external
def dividir(n: int256) -> int256:
    """
    Divisão com sinal.

    O operador é `//` e não `/`, e isto é a diferença de sintaxe mais
    importante deste arquivo: **Vyper não tem `/` para inteiros**. A barra
    simples é erro de compilação em tipos inteiros, porque ela sugere divisão
    exata — e divisão exata não existe na EVM.

    O `//` vem do Python, onde ele é divisão para baixo (*floor*). **Aqui não
    é:** o Vyper compila para `SDIV`, que trunca para zero. Então `-7 // 2` dá
    `-3` neste arquivo e `-4` em Python, com o mesmo operador.

    Essa discrepância com o Python é o eixo que o fuzzer diferencial mais
    exercita, porque é onde um programador vindo de Python erraria o sinal sem
    perceber.
    """
    assert n != 0, "divisao por zero"
    self.saldo = self.saldo // n
    self.operacoes += 1
    return self.saldo


@external
def resto(n: int256) -> int256:
    """
    Resto com sinal.

    `%` compila para `SMOD`, cujo resultado tem o sinal do **dividendo**:
    `-7 % 2` é `-1`. O `%` do Python daria `1`, porque lá o sinal segue o
    divisor.

    É a mesma armadilha do `//`, pelo mesmo motivo: o operador é o do Python e
    a semântica é a da EVM.
    """
    assert n != 0, "divisao por zero"
    self.saldo = self.saldo % n
    self.operacoes += 1
    return self.saldo


@external
@view
def estado() -> (int256, uint256):
    """
    Lê o estado inteiro numa chamada.

    Existe para o harness diferencial: duas leituras separadas poderiam pegar
    estados de blocos diferentes num nó real, e aqui a função garante que os
    dois campos vêm do mesmo instante.
    """
    return self.saldo, self.operacoes
