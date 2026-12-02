#!/usr/bin/env python3
"""laco_ilimitado.py — Vyper RECUSA laço ilimitado; Solidity aceita.

    python3 python/laco_ilimitado.py

## O que este arquivo verifica, e por que ele é uma asserção e não um teste

Não é "as duas concordam". É o contrário: **as duas têm de divergir**, e numa
direção específica.

Um laço cujo número de iterações vem de um argumento pode consumir todo o gás
do bloco. Num contrato que guarda fundos, isso não é lentidão — é um caminho
que **nunca termina**, e fundos que nunca saem.

* **Vyper torna isso inexpressível.** `for i in range(n)` com `n` variável é
  **erro de compilação**. O limite tem de ser constante, ou declarado com
  `bound=`.
* **Solidity compila sem aviso.** O mesmo laço vira bytecode, e o problema só
  aparece em produção, quando alguém chama com `n` grande.

Este arquivo **exige** que o Vyper recuse. Se uma versão futura passar a
aceitar, o teste falha — e a afirmação do `CONTRATO.md` precisa ser reescrita
em vez de continuar publicada como verdade.

É o mesmo desenho do `--double` no `p13-legacy-bridge` e das equações normais
no `p05-datalab`: uma previsão de **divergência**, verificada.
"""
from __future__ import annotations

import sys

SOLC = "0.8.28"

# O mesmo laço, nas duas linguagens. Nada além dele muda.
VYPER_ILIMITADO = """# pragma version ~=0.4.0

@external
def soma_ate(n: uint256) -> uint256:
    total: uint256 = 0
    for i: uint256 in range(n):
        total += i
    return total
"""

# E a forma que o Vyper ACEITA: com um limite declarado.
#
# `bound=` diz ao compilador o máximo de iterações, e o bytecode gerado inclui
# a verificação. O laço continua dependendo de `n` em tempo de execução — o que
# muda é que o pior caso passa a ser conhecido em tempo de compilação.
VYPER_LIMITADO = """# pragma version ~=0.4.0

@external
def soma_ate(n: uint256) -> uint256:
    total: uint256 = 0
    for i: uint256 in range(n, bound=1024):
        total += i
    return total
"""

SOLIDITY_ILIMITADO = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

contract Laco {
    function somaAte(uint256 n) external pure returns (uint256) {
        uint256 total = 0;
        for (uint256 i = 0; i < n; i++) {
            total += i;
        }
        return total;
    }
}
"""


def tenta_vyper(fonte: str) -> tuple[bool, str]:
    """Compila e devolve (compilou, mensagem)."""
    import vyper
    try:
        vyper.compile_code(fonte, output_formats=["bytecode"])
        return (True, "")
    except Exception as e:
        # O tipo da exceção do Vyper muda entre versões (`StructureException`,
        # `TypeMismatch`, `VyperException`), e capturar por tipo faria este
        # arquivo quebrar numa atualização com `NameError` — um sintoma que
        # fala de nome e não de compilação.
        return (False, f"{type(e).__name__}: {str(e).splitlines()[0][:120]}")


def tenta_solidity(fonte: str) -> tuple[bool, str]:
    import solcx
    try:
        solcx.compile_source(fonte, output_values=["bin"],
                             solc_version=SOLC, optimize=False)
        return (True, "")
    except Exception as e:
        return (False, f"{type(e).__name__}: {str(e).splitlines()[0][:120]}")


def main() -> int:
    print()
    print("laço ilimitado: o que cada linguagem deixa escrever")
    falhas = 0

    # 1. Vyper TEM de recusar o laço sem limite.
    compilou, msg = tenta_vyper(VYPER_ILIMITADO)
    if compilou:
        print("  FALHA  o Vyper ACEITOU `for i in range(n)` com n variável")
        print("         a afirmação do CONTRATO.md ficou obsoleta e precisa")
        print("         ser reescrita — não é mais verdade que ele recusa")
        falhas += 1
    else:
        print("  ok     o Vyper RECUSA `for i in range(n)` com n variável")
        print(f"         {msg}")

    # 2. E TEM de aceitar o mesmo laço com `bound=`.
    #
    # Este caso existe para distinguir "o Vyper recusa laço variável" de "o
    # Vyper recusa este arquivo por outro motivo". Sem ele, um erro de sintaxe
    # em qualquer outra linha faria o teste 1 passar pela razão errada.
    compilou, msg = tenta_vyper(VYPER_LIMITADO)
    if compilou:
        print("  ok     e ACEITA o mesmo laço com `bound=1024` declarado")
    else:
        print("  FALHA  o Vyper recusou TAMBÉM a forma com `bound=`:")
        print(f"         {msg}")
        print("         então o teste 1 passou por outro motivo, e não pela")
        print("         regra de laço ilimitado")
        falhas += 1

    # 3. E o Solidity TEM de aceitar o laço sem limite.
    compilou, msg = tenta_solidity(SOLIDITY_ILIMITADO)
    if compilou:
        print("  ok     o Solidity ACEITA o laço sem limite, sem aviso")
    else:
        print("  FALHA  o Solidity recusou o laço sem limite:")
        print(f"         {msg}")
        print("         a comparação perde o sentido: os dois recusariam")
        falhas += 1

    print()
    if falhas:
        print(f"  {falhas} divergência(s) com o esperado.")
    else:
        print("  A divergência prevista se confirmou nos três sentidos.")
    print()
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
