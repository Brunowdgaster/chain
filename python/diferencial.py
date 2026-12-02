#!/usr/bin/env python3
"""diferencial.py — executa os dois contratos na MESMA EVM e compara.

    python3 python/diferencial.py              # casos dirigidos + fuzzing
    python3 python/diferencial.py --casos      # só os casos dirigidos
    python3 python/diferencial.py --fuzz 500   # só fuzzing, 500 sequências
    python3 python/diferencial.py --semente 7  # fixa a semente

## O que é comparado

Depois de **cada** chamada, os dois contratos têm de concordar em três coisas:

1. **reverteu ou não** — e as duas têm de reverter nos mesmos casos;
2. **o valor devolvido**, quando não reverteu;
3. **o estado inteiro** (`saldo`, `operacoes`), lido numa única chamada
   `estado()` para que os dois campos venham do mesmo instante.

O que **não** é comparado: os bytes do revert. Solidity 0.8.4+ tem erros
customizados (quatro bytes de seletor) e Vyper grava a string da mensagem.
Exigir bytes iguais mediria a escolha de representação de erro, não o
comportamento — então o harness compara *se* reverteu e, separadamente,
registra o motivo que cada um deu.

## Por que na mesma EVM, e em processo

As duas compilam para o mesmo conjunto de instruções. Executá-las em nós
diferentes, ou em momentos diferentes, introduziria diferença de ambiente onde
o projeto quer medir diferença de **compilador**.

A EVM aqui é a do `py-evm`, embutida pelo `titanoboa`, rodando em memória: os
dois contratos são implantados no mesmo estado, e cada sequência começa de
contratos novos.

## O fuzzing é SEMEADO, e isso não é detalhe

Uma divergência encontrada por fuzzing sem semente é uma divergência que não se
reproduz. Cada sequência aqui é gerada de uma semente derivada da semente
global, e o relatório de falha imprime **a semente e a sequência exata** — o
que transforma "achei um bug" em "rode isto".
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUILD = RAIZ / "build"

# As cinco operações, com a faixa de argumento que faz sentido para cada uma.
#
# As faixas são estreitas de propósito: o objetivo é exercitar os CAMINHOS
# (positivo, negativo, zero, limite), não achar estouro de int256 por sorte. O
# estouro tem casos dirigidos próprios, com os valores exatos.
OPERACOES = ("depositar", "sacar", "render", "dividir", "resto")


def carrega(nome: str) -> dict:
    caminho = BUILD / f"{nome}.json"
    if not caminho.exists():
        print(f"falta {caminho}: rode python3 python/compila.py primeiro",
              file=sys.stderr)
        raise SystemExit(1)
    return json.loads(caminho.read_text(encoding="utf-8"))


def implanta(boa, dados: dict):
    """Implanta o bytecode e devolve um objeto chamável pela ABI."""
    endereco, _ = boa.env.deploy_code(bytecode=bytes.fromhex(dados["bytecode"]))
    return boa.loads_abi(json.dumps(dados["abi"])).at(endereco)


def chama(contrato, op: str, arg: int):
    """Executa uma operação e devolve (reverteu, retorno, motivo).

    O `except Exception` é largo de propósito, e isto merece explicação porque
    normalmente seria um defeito.

    O `titanoboa` levanta tipos diferentes conforme a origem da falha, e os
    nomes dessas exceções **não são parte da API estável** — `BoaError` numa
    versão, uma subclasse de `eth_utils` em outra. Capturar por tipo
    específico faria o harness falhar com `NameError` numa atualização, e o
    sintoma seria "o teste quebrou", não "a biblioteca mudou".
    """
    try:
        ret = getattr(contrato, op)(arg)
        return (False, ret, None)
    except Exception as e:
        # O motivo é guardado como texto só para o relatório. Ele NÃO entra na
        # comparação: as duas linguagens representam o revert de formas
        # diferentes, e exigir texto igual mediria a representação.
        return (True, None, f"{type(e).__name__}: {e}"[:160])


def compara_sequencia(sol, vy, sequencia: list[tuple[str, int]]) -> list[str]:
    """Aplica a mesma sequência nos dois e devolve a lista de divergências."""
    problemas = []
    for i, (op, arg) in enumerate(sequencia):
        rs, vs, ms = chama(sol, op, arg)
        rv, vv, mv = chama(vy, op, arg)

        if rs != rv:
            quem = "só o Solidity" if rs else "só o Vyper"
            problemas.append(
                f"passo {i} {op}({arg}): {quem} reverteu "
                f"(solidity={ms or 'ok'} | vyper={mv or 'ok'})")
            # Depois de uma divergência de revert os estados já diferem, e
            # continuar a sequência produziria uma cascata de erros derivados
            # do primeiro. Parar aqui mantém o relatório apontando a CAUSA.
            break

        if not rs and vs != vv:
            problemas.append(
                f"passo {i} {op}({arg}): retorno {vs} != {vv}")
            break

        es, ev = sol.estado(), vy.estado()
        if es != ev:
            problemas.append(
                f"passo {i} {op}({arg}): estado {es} != {ev}")
            break

    return problemas


def novos(boa, d_sol, d_vy):
    return implanta(boa, d_sol), implanta(boa, d_vy)


# ---------------------------------------------------------------- dirigidos
#
# Os casos escolhidos à mão, cada um com a razão de existir. São eles que
# distinguem truncamento de piso — e um deles existe porque minha primeira
# sonda NÃO distinguia.
#
# ## Cada caso declara o que ESPERA, e o harness verifica
#
# A terceira coluna é `ops_final`: quantas operações têm de ter sido aplicadas
# ao fim da sequência. Como `operacoes` só incrementa quando a operação NÃO
# reverte, esse número diz exatamente quais passos reverteram.
#
# **Isto existe porque a primeira versão não tinha, e um caso mentiu.** O caso
# "estouro do produto intermediário" usava `2^200 * 10000` e passou com
# `ops=2` — ou seja, as duas operações tiveram sucesso e não houve estouro
# nenhum. `2^200 × 10^4 ≈ 1,6e64`, e o teto do `int256` é `5,8e76`: faltavam
# doze ordens de grandeza.
#
# O caso concordava entre as duas linguagens, então o harness dizia `ok`. A
# comparação diferencial estava certa; o que estava errado era **a afirmação
# de que aquele caso testava estouro**.
#
# Com `ops_final` declarado, um caso rotulado "reverte" que não reverte agora
# FALHA — e o rótulo deixa de poder mentir.

CASOS_DIRIGIDOS = [
    (
        "divisão com sinal, numerador ÍMPAR", 3,
        # A primeira sonda deste projeto usou `-98 // 2` e deu -49 nas duas,
        # igual ao Python -- o que não provava NADA, porque -98 é par e
        # truncamento e piso coincidem em divisão exata.
        #
        # Com numerador ímpar os três se separam: SDIV trunca para zero (-3),
        # o `//` do Python arredonda para baixo (-4).
        [("depositar", 7), ("sacar", 14), ("dividir", 2)],
    ),
    (
        "resto com sinal", 3,
        # SMOD dá o sinal do DIVIDENDO: -7 % 2 = -1. O `%` do Python dá +1,
        # porque lá o sinal segue o divisor.
        [("depositar", 7), ("sacar", 14), ("resto", 2)],
    ),
    (
        "divisor negativo com dividendo positivo", 2,
        # O outro lado do mesmo eixo: 7 / -2. Truncamento dá -3, piso dá -4.
        [("depositar", 7), ("dividir", -2)],
    ),
    (
        "render com taxa negativa", 2,
        # Taxa de -2,5% sobre 1000: (1000 * -250) / 10000 = -25 exato, sem
        # resto -- então este caso NÃO testa arredondamento, testa só o sinal
        # do produto intermediário. O caso seguinte testa o arredondamento.
        [("depositar", 1000), ("render", -250)],
    ),
    (
        "render com taxa que NÃO divide exato", 2,
        # (3 * 250) / 10000 = 750/10000 = 0 por truncamento. O saldo não muda,
        # e `operacoes` incrementa -- que é a diferença entre "não fez nada" e
        # "não foi chamada".
        [("depositar", 3), ("render", 250)],
    ),
    (
        "render negativo que não divide exato", 2,
        # (3 * -250) / 10000 = -750/10000. Truncamento dá 0; piso daria -1.
        # É o caso mais fino do conjunto.
        [("depositar", 3), ("render", -250)],
    ),
    (
        "valor não positivo reverte nas duas", 0,
        [("depositar", 0)],
    ),
    (
        "valor negativo em depositar reverte nas duas", 0,
        [("depositar", -5)],
    ),
    (
        "divisão por zero reverte nas duas", 1,
        [("depositar", 10), ("dividir", 0)],
    ),
    (
        "resto por zero reverte nas duas", 1,
        [("depositar", 10), ("resto", 0)],
    ),
    (
        "taxa abaixo do limite reverte nas duas", 1,
        [("depositar", 10), ("render", -10001)],
    ),
    (
        "taxa exatamente no limite NÃO reverte", 2,
        # -10000 é permitido: zera o saldo. O limite é `< -BASE`, não `<=`.
        [("depositar", 100), ("render", -10000)],
    ),
    (
        "produto intermediário que NÃO estoura", 2,
        # Mantido de propósito, com o rótulo corrigido.
        #
        # Esta era a primeira versão do caso de estouro, e ela **não estoura**:
        # `2^200 × 10^4 ≈ 1,6e64`, contra um teto de `5,8e76` no `int256`.
        # Faltavam doze ordens de grandeza, e o caso passava dizendo que
        # testava estouro.
        #
        # Fica no conjunto porque ele testa algo de valor: um produto
        # intermediário GRANDE que cabe, onde as duas linguagens têm de dar o
        # mesmo resultado sem reverter.
        [("depositar", 2 ** 200), ("render", 10000)],
    ),
    (
        "estouro do produto intermediário, de verdade", 1,
        # `saldo * taxa` estoura `int256` muito antes de `saldo` estourar.
        #
        # A conta: `int256` vai até `2^255 - 1 ≈ 5,79e76`. Com `taxa = 10000`,
        # o produto estoura para `saldo > 5,79e72`. E `2^242 ≈ 7,07e72`, que
        # multiplicado por `10^4` dá `7,07e76` — acima do teto.
        #
        # `ops_final = 1` é a asserção que importa: o `depositar` passa (o
        # valor cabe) e o `render` REVERTE. Se um dia passar a não reverter,
        # este caso falha em vez de dizer `ok`.
        #
        # As duas revertem por razões diferentes na história das linguagens:
        # Solidity ganhou a verificação de estouro na 0.8.0 (antes era a
        # biblioteca `SafeMath`, e esquecê-la era a vulnerabilidade mais comum
        # da época); Vyper sempre a teve.
        [("depositar", 2 ** 242), ("render", 10000)],
    ),
]


def roda_dirigidos(boa, d_sol, d_vy) -> int:
    falhas = 0
    print()
    print("casos dirigidos")
    for titulo, ops_esperadas, seq in CASOS_DIRIGIDOS:
        sol, vy = novos(boa, d_sol, d_vy)
        problemas = compara_sequencia(sol, vy, seq)

        # A verificação de `ops_final`, que é o que impede um rótulo de mentir.
        #
        # Ela roda mesmo quando a comparação diferencial passou, porque as duas
        # perguntas são independentes: "as duas linguagens concordam?" e "o
        # caso testou o que o nome dele diz?".
        #
        # Um caso chamado "reverte nas duas" em que nada reverte satisfaz a
        # primeira e falha a segunda — e foi exatamente isso que aconteceu com
        # o caso de estouro na primeira versão deste arquivo.
        saldo, ops = sol.estado()
        if ops != ops_esperadas:
            problemas.append(
                f"esperava {ops_esperadas} operações aplicadas e houve {ops}: "
                f"o caso não exercita o que o nome dele afirma")

        if problemas:
            falhas += 1
            print(f"  FALHA  {titulo}")
            for p in problemas:
                print(f"         {p}")
        else:
            print(f"  ok     {titulo:<44} saldo={saldo} ops={ops}")
    return falhas


def roda_fuzz(boa, d_sol, d_vy, n: int, semente: int) -> int:
    print()
    print(f"fuzzing diferencial: {n} sequências, semente {semente}", flush=True)
    rng = random.Random(semente)
    falhas = 0
    passos_totais = 0

    for k in range(n):
        # Semente própria por sequência, derivada da global. É o que torna uma
        # falha reproduzível isoladamente: o relatório imprime esta semente, e
        # `--semente <ela>` com `--fuzz 1` repete só a sequência que falhou.
        s_local = rng.randrange(2 ** 32)
        r = random.Random(s_local)
        tamanho = r.randint(1, 8)
        seq = []
        for _ in range(tamanho):
            op = r.choice(OPERACOES)
            if op in ("depositar", "sacar"):
                arg = r.choice([
                    r.randint(1, 1000),
                    r.randint(-5, 5),          # inclui 0 e negativos: revertem
                    r.randint(1, 10 ** 18),
                ])
            elif op == "render":
                arg = r.choice([
                    r.randint(-10000, 10000),
                    r.randint(-10100, -9900),  # em volta do limite
                    r.randint(-3, 3),
                ])
            else:
                arg = r.choice([
                    r.randint(-10, 10),        # inclui 0: reverte
                    r.choice([-3, -2, -1, 1, 2, 3, 7, -7]),
                ])
            seq.append((op, arg))

        sol, vy = novos(boa, d_sol, d_vy)
        problemas = compara_sequencia(sol, vy, seq)
        passos_totais += len(seq)

        # Sinal de vida a cada 100 sequências, COM `flush`.
        #
        # Isto existe por uma medição: no CI, este laço rodou 12 min 47 s e
        # imprimiu ZERO linhas, porque o Python bloqueia o buffer de stdout
        # quando ele não é um terminal — e o GitHub Actions captura por cano.
        # Toda a saída ficava no buffer até o fim.
        #
        # A consequência é pior que estética: **um passo longo que não imprime
        # nada é indistinguível de um passo travado.** Quando ele foi
        # cancelado, não havia como saber se tinha feito 10 ou 1900
        # sequências.
        #
        # `flush=True` força a escrita. A alternativa seria `python3 -u`, que
        # resolve do lado de quem chama -- e depender de quem chama é o que
        # deixou este laço mudo no CI.
        if (k + 1) % 100 == 0:
            print(f"         {k + 1}/{n} sequências, {passos_totais} chamadas",
                  flush=True)

        if problemas:
            falhas += 1
            print(f"  FALHA  sequência {k} (semente local {s_local})")
            print(f"         {seq}")
            for p in problemas:
                print(f"         {p}")
            if falhas >= 5:
                print("  (parando após 5 divergências)")
                break

    if falhas == 0:
        print(f"  ok     {n} sequências, {passos_totais} chamadas, "
              f"nenhuma divergência")
    return falhas


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--casos", action="store_true", help="só os dirigidos")
    ap.add_argument("--fuzz", type=int, default=200,
                    help="quantas sequências de fuzzing (padrão 200)")
    ap.add_argument("--semente", type=int, default=20261201,
                    help="semente global, para reprodutibilidade")
    args = ap.parse_args(argv)

    import boa

    d_sol, d_vy = carrega("solidity"), carrega("vyper")

    print("==============================================================")
    print("  chain — o mesmo cofre em Solidity e Vyper, na mesma EVM")
    print("==============================================================")
    print(f"  solidity: {len(d_sol['bytecode']) // 2} bytes de bytecode")
    print(f"  vyper:    {len(d_vy['bytecode']) // 2} bytes de bytecode")

    falhas = roda_dirigidos(boa, d_sol, d_vy)
    if not args.casos:
        falhas += roda_fuzz(boa, d_sol, d_vy, args.fuzz, args.semente)

    print()
    print("==============================================================")
    if falhas:
        print(f"  {falhas} divergência(s).")
    else:
        print("  As duas implementações concordam em tudo o que foi medido.")
    print("==============================================================")
    print()
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
