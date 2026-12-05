#!/usr/bin/env python3
"""contra_exato.py -- os dois contratos contra aritmetica EXATA, nao entre si.

    .venv/bin/python3 python/contra_exato.py
    .venv/bin/python3 python/contra_exato.py --mutante   (a guarda pode falhar?)

## O que isto acrescenta ao projeto

O `diferencial.py` compara Solidity com Vyper na mesma EVM. E forte, e nao e
suficiente: e CONCORDANCIA, nao correcao. Se as duas linguagens compilassem a
mesma leitura errada da especificacao, a suite ficaria verde.

E ha motivo concreto para desconfiar: as duas emitem as MESMAS instrucoes SDIV
e SMOD. Um erro de entendimento sobre o que elas fazem com negativos
apareceria identico nas duas, e a comparacao diferencial nao tem como ve-lo.

O `gp/exato.gp` nao executa EVM nenhuma. Ele calcula o saldo esperado em
inteiros exatos e ILIMITADOS, a partir da especificacao escrita, e e a
autoridade aqui -- os contratos sao conferidos contra ele.

## O cuidado que o proprio arquivo de referencia exigiu

A tentacao e escrever `a \\ b` e `a % b` no PARI, que e o que qualquer um
escreveria. Medido na versao 2.17.3:

    -7 \\ 2 = -4    (piso)        |  SDIV(-7,2) = -3   (trunca para zero)
    -7 % 2  =  1    (nao-negativo)|  SMOD(-7,2) = -1   (sinal do dividendo)

Os dois operadores obvios do PARI discordam da EVM, e discordam exatamente
nos casos negativos -- que sao os que este projeto existe para testar. Uma
"verdade de referencia" assim seria PIOR que nenhuma, porque carregaria
autoridade.

E o mesmo tipo de erro que o proprio README do projeto registra do lado
Python: `-98 // 2` deu -49 nas tres linguagens e nao provava nada, porque -98
e par. A ferramenta nova trouxe a mesma armadilha por outro caminho.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from diferencial import CASOS_DIRIGIDOS, carrega, chama, novos  # noqa: E402

BUILD = RAIZ / "build"


def emite_casos(caminho: Path) -> None:
    """Escreve os casos dirigidos como codigo GP.

    As chaves `{ }` em volta nao sao estilo: o GP le arquivos por LINHA
    LOGICA, e uma expressao que atravessa linhas precisa estar entre chaves.
    Sem elas o parser para na primeira linha, PULA o arquivo inteiro -- e o
    erro seguinte e pior que o primeiro, porque em PARI uma variavel
    indefinida nao e erro: e um POLINOMIO na propria incognita. O sintoma vira
    `incorrect type in gtos (t_POL)` numa linha que nao tem nada de errado.
    """
    linhas = ["{", "listaCasos = ["]
    corpo = []
    for titulo, _ops, seq in CASOS_DIRIGIDOS:
        # O titulo vai sem acento e sem tabulacao: ele e a CHAVE de juncao com
        # a saida do gp, que e separada por tabulacao.
        nome = re.sub(r"[^A-Za-z0-9 _-]", "", titulo).strip()
        ops = ",".join('["%s",%d]' % (o, a) for o, a in seq)
        corpo.append('  ["%s", [%s]]' % (nome, ops))
    linhas.append(",\n".join(corpo))
    linhas += ["];", "}"]
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")


def roda_gp(casos: Path, modelo: Path) -> dict[str, tuple[int, int, str]]:
    """Devolve {nome: (saldo, passos_ok, motivo)} segundo a aritmetica exata."""
    proc = subprocess.run(
        ["gp", "-q", "-f", str(casos), str(modelo)],
        capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or "syntax error" in proc.stderr:
        print("o gp falhou:", file=sys.stderr)
        print((proc.stderr or proc.stdout)[:800], file=sys.stderr)
        sys.exit(2)
    fora = {}
    for linha in proc.stdout.splitlines():
        if not linha.strip():
            continue
        partes = linha.split("\t")
        if len(partes) < 3:
            print(f"linha inesperada do gp: {linha!r}", file=sys.stderr)
            sys.exit(2)
        nome, saldo, passos = partes[0], partes[1], partes[2]
        motivo = partes[3] if len(partes) > 3 else ""
        fora[nome] = (int(saldo), int(passos), motivo)
    return fora


def observa(boa, d_sol, d_vy, seq):
    """Roda a sequencia nos dois e devolve {impl: (saldo, ops)}."""
    sol, vy = novos(boa, d_sol, d_vy)
    fora = {}
    for nome, c in (("solidity", sol), ("vyper", vy)):
        for op, arg in seq:
            chama(c, op, arg)          # revert e esperado em varios casos
        saldo, ops = c.estado()
        fora[nome] = (int(saldo), int(ops))
    return fora


def gera_mutante(origem: Path, destino: Path) -> Path:
    """Troca o truncamento por PISO, e devolve o caminho do mutante.

    GERADO por substituicao em vez de versionado como arquivo paralelo: um
    `exato_piso.gp` commitado ficaria defasado na primeira mudanca do modelo,
    e um mutante defasado pode passar a ser detectado por outro motivo -- ou a
    nao ser detectado por nenhum. O que se quer medir e UMA diferenca.

    O que ele vira e exatamente o erro que qualquer um cometeria: usar o
    operador de divisao inteira do PARI (uma barra invertida) em vez de
    truncar o racional. O `smod` deriva do `sdiv`, entao os dois mudam de
    uma vez -- o que e fiel, porque na EVM eles tambem sao a mesma decisao.
    """

    texto = origem.read_text(encoding="utf-8")
    alvo = "sdiv(a, b) = truncate(a/b);"
    if texto.count(alvo) != 1:
        print(f"a ancora do mutante nao esta unica em {origem}", file=sys.stderr)
        sys.exit(2)
    mutado = texto.replace(alvo, r"sdiv(a, b) = a \ b;", 1)
    destino.write_text(mutado, encoding="utf-8", newline="\n")
    return destino


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mutante", action="store_true",
                    help="usa gp/exato_piso.gp, que troca o truncamento por "
                         "piso -- a guarda TEM de acusar")
    args = ap.parse_args()

    import boa  # tardio: importar titanoboa custa segundos

    BUILD.mkdir(exist_ok=True)
    casos = BUILD / "casos.gp"
    emite_casos(casos)

    modelo = RAIZ / "gp" / "exato.gp"
    if not modelo.exists():
        print(f"falta {modelo}", file=sys.stderr)
        return 2
    if args.mutante:
        modelo = gera_mutante(modelo, BUILD / "exato_piso.gp")

    exato = roda_gp(casos, modelo)
    d_sol, d_vy = carrega("solidity"), carrega("vyper")

    falhas = 0
    print()
    print("os dois contratos contra a aritmetica exata (PARI/GP)")
    for titulo, _ops, seq in CASOS_DIRIGIDOS:
        nome = re.sub(r"[^A-Za-z0-9 _-]", "", titulo).strip()
        if nome not in exato:
            print(f"  FALHA  {titulo}: o gp nao devolveu este caso")
            falhas += 1
            continue
        saldo_ex, passos_ex, motivo = exato[nome]
        vistos = observa(boa, d_sol, d_vy, seq)

        ruins = [f"{impl} saldo={s} ops={o}"
                 for impl, (s, o) in vistos.items()
                 if s != saldo_ex or o != passos_ex]
        if ruins:
            print(f"  FALHA  {titulo}")
            print(f"           exato: saldo={saldo_ex} ops={passos_ex}"
                  + (f" ({motivo})" if motivo else ""))
            for r in ruins:
                print(f"           {r}")
            falhas += 1
        else:
            extra = f"  [{motivo}]" if motivo else ""
            print(f"  ok     {titulo}: saldo={saldo_ex} ops={passos_ex}{extra}")

    print()
    if args.mutante:
        # Com o modelo mutado a ESPERATIVA inverte: o certo e falhar.
        if falhas > 0:
            print(f"  ok  o mutante de piso foi detectado em {falhas} caso(s)")
            return 0
        print("  FALHA  o mutante de piso passou -- a guarda nao mede nada")
        return 1

    if falhas:
        print(f"  {falhas} caso(s) divergiram da aritmetica exata")
        return 1
    print("  os dois contratos concordam com a aritmetica exata, e nao apenas")
    print("  entre si.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
