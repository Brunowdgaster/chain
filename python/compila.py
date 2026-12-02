#!/usr/bin/env python3
"""compila.py — compila os dois contratos e guarda o bytecode e a ABI.

    python3 python/compila.py            # compila os dois
    python3 python/compila.py --mostrar  # e imprime um resumo comparável

Saída em `build/`: um JSON por contrato, com `bytecode` (o do deploy) e `abi`.

## Por que um passo de compilação separado

Porque os dois compiladores são obtidos de formas diferentes, e misturar isso
com a execução esconderia qual dos dois falhou:

* **Vyper** é um pacote Python. `pip install vyper` e a API está em processo.
* **Solidity** é um binário em C++. O `py-solc-x` **baixa** o `solc` da página
  de releases oficial na primeira execução e o guarda em `~/.solcx`.

Esse download é a única parte deste projeto que precisa de rede, e ele acontece
aqui — não no meio de um teste. Um teste que falhasse por rede diria
"divergiu", e a causa estaria a três camadas de distância.

## E a versão do solc é FIXA

`0.8.28`, a mesma do `pragma` em `solidity/Cofre.sol`. O `py-solc-x` instalaria
a mais nova por padrão, e aí duas execuções em dias diferentes compararia
compiladores diferentes contra o mesmo Vyper — o que mediria a evolução do
`solc` em vez de medir a diferença entre as linguagens.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUILD = RAIZ / "build"

# A versão do solc, fixa e igual ao `pragma` do contrato. Ver o cabeçalho.
SOLC = "0.8.28"


def compila_solidity() -> dict:
    """Compila `solidity/Cofre.sol` e devolve {bytecode, abi}."""
    import solcx

    # `install_solc` é idempotente: se a versão já estiver em `~/.solcx`, ele
    # não baixa de novo. A checagem explícita existe só para a mensagem — sem
    # ela, a primeira execução parece travada por vinte segundos sem dizer que
    # está baixando um compilador de 15 MB.
    instaladas = [str(v) for v in solcx.get_installed_solc_versions()]
    if SOLC not in instaladas:
        print(f"  baixando solc {SOLC} (uma vez, para ~/.solcx)...",
              file=sys.stderr)
        solcx.install_solc(SOLC)

    fonte = (RAIZ / "solidity" / "Cofre.sol").read_text(encoding="utf-8")

    saida = solcx.compile_source(
        fonte,
        output_values=["abi", "bin"],
        solc_version=SOLC,
        # `optimize=False` de propósito.
        #
        # O otimizador mudaria o bytecode sem mudar o comportamento, e a
        # comparação com o Vyper é de COMPORTAMENTO. Ligá-lo só faria sentido
        # se o projeto medisse gás — e aí teria de ser ligado nos dois com
        # parâmetros equivalentes, que não existem: o `--optimize-runs` do
        # Solidity não tem correspondente no Vyper.
        optimize=False,
    )

    # `compile_source` devolve {"<stdin>:Cofre": {...}}. A chave tem o nome do
    # arquivo na frente, e procurar por sufixo é mais robusto que montar a
    # chave à mão.
    chave = next(k for k in saida if k.endswith(":Cofre"))
    c = saida[chave]
    return {"bytecode": c["bin"], "abi": c["abi"]}


def compila_vyper() -> dict:
    """Compila `vyper/cofre.vy` e devolve {bytecode, abi}."""
    import vyper

    fonte = (RAIZ / "vyper" / "cofre.vy").read_text(encoding="utf-8")

    # A API do Vyper 0.4 mudou em relação à 0.3: `compile_code` recebe o fonte
    # e uma lista de formatos de saída. Pedir os dois numa chamada garante que
    # a ABI e o bytecode vêm da MESMA compilação — pedir em duas chamadas
    # compilaria duas vezes, e um fonte alterado entre elas daria um par
    # inconsistente sem nenhum erro.
    saida = vyper.compile_code(fonte, output_formats=["bytecode", "abi"])

    bytecode = saida["bytecode"]
    if bytecode.startswith("0x"):
        bytecode = bytecode[2:]
    return {"bytecode": bytecode, "abi": saida["abi"]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mostrar", action="store_true",
                    help="imprime um resumo comparável dos dois")
    args = ap.parse_args(argv)

    BUILD.mkdir(exist_ok=True)

    resultados = {}
    for nome, fn in (("solidity", compila_solidity), ("vyper", compila_vyper)):
        try:
            r = fn()
        except Exception as e:
            print(f"ERRO ao compilar {nome}: {type(e).__name__}: {e}",
                  file=sys.stderr)
            return 1
        resultados[nome] = r
        destino = BUILD / f"{nome}.json"
        with open(destino, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(r, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print(f"  {nome:<9} {len(r['bytecode']) // 2:5d} bytes de bytecode, "
              f"{len(r['abi']):2d} entradas de ABI")

    if args.mostrar:
        print()
        print("  as funções que cada ABI expõe:")
        for nome, r in resultados.items():
            fns = sorted(e["name"] for e in r["abi"] if e.get("type") == "function")
            print(f"    {nome:<9} {', '.join(fns)}")

        # As duas ABIs têm de expor as MESMAS funções, senão o fuzzer
        # diferencial compararia chamadas diferentes e reportaria divergência
        # de comportamento onde há divergência de interface.
        #
        # Isto é verificado aqui e não no fuzzer, porque é uma propriedade dos
        # ARTEFATOS e não da execução — e falhar cedo põe a mensagem perto da
        # causa.
        conj = {
            nome: {e["name"] for e in r["abi"] if e.get("type") == "function"}
            for nome, r in resultados.items()
        }
        if conj["solidity"] != conj["vyper"]:
            so_sol = conj["solidity"] - conj["vyper"]
            so_vy = conj["vyper"] - conj["solidity"]
            print()
            print("  AS ABIs DIVERGEM:")
            if so_sol:
                print(f"    só em Solidity: {', '.join(sorted(so_sol))}")
            if so_vy:
                print(f"    só em Vyper:    {', '.join(sorted(so_vy))}")
            return 1
        print()
        print(f"  as duas ABIs expõem as mesmas {len(conj['vyper'])} funções")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
