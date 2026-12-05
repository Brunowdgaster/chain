#!/usr/bin/env bash
# verifica.sh — a suíte do p11-chain.
#
#     ./verifica.sh                 tudo
#     ./verifica.sh --rapido        sem o fuzzing longo
#
# ## O instrumento é comparação na MESMA EVM
#
# Os dois contratos compilam para o mesmo conjunto de instruções e são
# executados no mesmo estado, em processo. Qualquer divergência que apareça não
# é de plataforma: é do que cada compilador decidiu gerar para a mesma intenção
# escrita.
#
# ## E duas verificações EXIGEM divergência
#
# `laco_ilimitado.py` e `reentrancia.py` não perguntam "as duas concordam?".
# Elas afirmam uma diferença específica e falham se ela desaparecer:
#
#   * o Vyper **tem** de recusar `for i in range(n)` com `n` variável;
#   * o cofre Solidity **sem** guarda tem de ser drenável, e o **com** guarda
#     e o Vyper não.
#
# Se uma versão futura mudar isso, a suíte falha — e a afirmação publicada no
# README precisa ser reescrita em vez de continuar no ar como verdade.
set -uo pipefail
cd "$(dirname "$0")"

OK=0
FALHOU=0
PULADO=0

# P11_EXIGE=1 transforma todo "pulado" em FALHA.
#
# Local, pular é razoável: o ambiente precisa de um venv com `vyper`,
# `py-solc-x` e `titanoboa`, e de uma rede na primeira execução (o `solc` é
# baixado). No CI, pular é PERIGOSO — a suíte passaria verde tendo verificado
# nada, e o log esconderia isso entre os `ok`.
EXIGE="${P11_EXIGE:-0}"

verde()    { printf '\033[32m%s\033[0m' "$1"; }
vermelho() { printf '\033[31m%s\033[0m' "$1"; }
cinza()    { printf '\033[90m%s\033[0m' "$1"; }

passa() { printf '  %s    %s\n' "$(verde ok)" "$1"; OK=$((OK+1)); }
falha() { printf '  %s %s\n' "$(vermelho FALHA)" "$1"; FALHOU=$((FALHOU+1)); }
pula() {
    if [ "$EXIGE" = "1" ]; then
        printf '  %s  %s\n' "$(vermelho FALHA)" "$1 (P11_EXIGE=1)"
        FALHOU=$((FALHOU+1))
    else
        printf '  %s  %s\n' "$(cinza pulado)" "$1"
        PULADO=$((PULADO+1))
    fi
}
secao() { printf '\n%s\n' "$(cinza "$1")"; }

RAPIDO=0
[ "${1:-}" = '--rapido' ] && RAPIDO=1

printf '\n%s\n' '=============================================================='
printf '%s\n'   'chain — o mesmo cofre em Solidity e Vyper, comparado na EVM'
printf '%s\n'   '=============================================================='

# ---------------------------------------------------------------------------
# O venv.
#
# O projeto não usa o Python do sistema: o Ubuntu 26.04 marca o dele como
# externally-managed (PEP 668) e recusa `pip install`. O venv é criado na
# primeira execução, e o `vyper` é o marcador de que ele está pronto.
PY=".venv/bin/python3"

if [ ! -x "$PY" ]; then
    pula 'o venv não existe: rode bash prepara.sh'
    pula 'compilação dos dois contratos'
    pula 'comparação diferencial'
    pula 'contra a aritmética exata (PARI/GP)'
    pula 'laço ilimitado (divergência exigida)'
    pula 'reentrância (divergência exigida)'
else
    secao 'compilação — os dois compiladores, versões fixas'

    # O retorno capturado ANTES de qualquer cano: medir `$?` depois de um
    # `| grep` mede o grep. Esse erro já apareceu três vezes neste portfólio.
    saida=$("$PY" python/compila.py --mostrar 2>&1); ret=$?
    if [ $ret -ne 0 ]; then
        falha 'a compilação falhou'
        printf '%s\n' "$saida" | sed 's/^/        /' | tail -6
    else
        printf '%s\n' "$saida" | sed 's/^/        /'
        passa 'os dois compilam, e as duas ABIs expõem as mesmas funções'
    fi

    # ------------------------------------------------------------------------
    secao 'diferencial — a mesma sequência nos dois, na mesma EVM'

    if [ $RAPIDO -eq 1 ]; then
        saida=$("$PY" python/diferencial.py --casos 2>&1); ret=$?
    else
        saida=$("$PY" python/diferencial.py --fuzz 200 2>&1); ret=$?
    fi

    if [ $ret -eq 0 ]; then
        # As linhas de resultado entram no log: são os números que o README
        # cita, e tê-los aqui impede que o README afirme um valor que o código
        # não produz.
        printf '%s\n' "$saida" | grep -E '^  (ok|FALHA)' | sed 's/^/      /'
        passa 'as duas implementações concordam em tudo o que foi medido'
    else
        falha 'as duas implementações divergiram'
        printf '%s\n' "$saida" | grep -E 'FALHA|passo|sequência' \
            | sed 's/^/        /' | head -10
    fi

    # ------------------------------------------------------------------------
    # ------------------------------------------------------------------------
    # Esta secao muda o INSTRUMENTO, e nao acrescenta mais um caso.
    #
    # Ate aqui o projeto compara Solidity com Vyper na mesma EVM: forte, e
    # insuficiente. E CONCORDANCIA, nao correcao -- e as duas emitem as MESMAS
    # instrucoes SDIV e SMOD, entao um erro de entendimento sobre o que elas
    # fazem com negativos apareceria identico nas duas, invisivel ao
    # diferencial.
    #
    # O gp/exato.gp nao executa EVM nenhuma: calcula o saldo esperado em
    # inteiros exatos e ILIMITADOS, a partir da especificacao escrita.
    secao 'contra a aritmetica exata -- PARI/GP como autoridade'

    if ! command -v gp >/dev/null 2>&1; then
        pula 'gp ausente (sudo apt-get install --no-install-recommends pari-gp)'
    else
        saida=$("$PY" python/contra_exato.py 2>&1); ret=$?
        if [ $ret -ne 0 ]; then
            falha 'um ou mais casos divergiram da aritmetica exata'
            printf '%s
' "$saida" | sed 's/^/        /' | tail -12
        else
            printf '%s
' "$saida" | grep -E '^  (ok|FALHA)' | sed 's/^/      /'
            passa 'os dois concordam com a aritmetica exata, e nao apenas entre si'
        fi

        # A guarda pode falhar? Troca o truncamento por PISO no modelo -- o
        # erro que qualquer um cometeria usando o operador de divisao inteira
        # do PARI -- e exige que os casos negativos ACUSEM.
        saida=$("$PY" python/contra_exato.py --mutante 2>&1); ret=$?
        if [ $ret -ne 0 ]; then
            falha 'o mutante de piso passou: a comparacao exata nao mede nada'
            printf '%s
' "$saida" | sed 's/^/        /' | tail -8
        else
            printf '%s
' "$saida" | tail -1 | sed 's/^/      /'
            passa 'o mutante de piso e detectado'
        fi
    fi

    secao 'o que cada linguagem NÃO deixa escrever (divergência exigida)'

    saida=$("$PY" python/laco_ilimitado.py 2>&1); ret=$?
    if [ $ret -eq 0 ]; then
        printf '%s\n' "$saida" | grep -E '^  (ok|FALHA)' | sed 's/^/      /'
        passa 'o Vyper recusa laço ilimitado e o Solidity aceita'
    else
        falha 'a divergência do laço ilimitado não se confirmou'
        printf '%s\n' "$saida" | sed 's/^/        /' | tail -8
    fi

    saida=$("$PY" python/reentrancia.py 2>&1); ret=$?
    if [ $ret -eq 0 ]; then
        printf '%s\n' "$saida" | grep -E 'reentradas=|^  (ok|FALHA)' \
            | sed 's/^/      /'
        passa 'o cofre sem guarda é drenável; o com guarda e o Vyper não'
    else
        falha 'a demonstração de reentrância não se confirmou'
        printf '%s\n' "$saida" | sed 's/^/        /' | tail -10
    fi
fi

printf '\n%s\n' '=============================================================='
resumo="$(verde "$OK") passaram, $FALHOU falharam"
[ "$PULADO" -gt 0 ] && resumo="$resumo, $(cinza "$PULADO") pulado(s)"
printf '  %s\n' "$resumo"
printf '%s\n\n' '=============================================================='

[ "$FALHOU" -eq 0 ]
