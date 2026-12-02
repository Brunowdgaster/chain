#!/usr/bin/env bash
# prepara.sh — monta o ambiente do p11-chain.
#
#     bash prepara.sh
#
# ## Por que um venv, e não o Python do sistema
#
# O Ubuntu 26.04 marca o Python do sistema como *externally-managed* (PEP 668)
# e **recusa** `pip install` nele. Isso é correto: um `pip install` global pode
# substituir uma biblioteca que o apt gerencia, e o estrago aparece em outro
# programa.
#
# ## O que entra, e o que cada um faz
#
# | pacote | para quê |
# |---|---|
# | `vyper` | o compilador, que é um pacote Python |
# | `py-solc-x` | **baixa** o `solc`, que é um binário C++ |
# | `titanoboa` | a EVM em processo (traz o `py-evm`) |
#
# A assimetria entre os dois compiladores é a razão de o `python/compila.py`
# ser um passo separado: o `solc` vem da rede na primeira execução, e uma falha
# de rede no meio de um teste apareceria como "divergiu".
set -uo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo 'python3 ausente' >&2
    exit 127
fi

if [ ! -d .venv ]; then
    echo '--- criando o venv ---'
    python3 -m venv .venv || exit 1
fi

echo '--- instalando (vyper, py-solc-x, titanoboa) ---'
# `titanoboa` arrasta a árvore inteira do `eth-*`: são mais de cem pacotes, e
# a instalação leva minutos. Sem `-q` o log fica ilegível; com ele, parece
# travado — por isso a mensagem acima.
.venv/bin/pip install -q --disable-pip-version-check \
    vyper py-solc-x titanoboa || exit 1

echo '--- versões ---'
.venv/bin/python3 - <<'PY'
import vyper
print(f"  vyper      {vyper.__version__}")
import solcx
print(f"  py-solc-x  presente")
import boa
print(f"  titanoboa  presente")
PY

echo
echo '--- baixando o solc 0.8.28 e compilando os dois contratos ---'
# Feito aqui, uma vez, para que o `verifica.sh` não precise de rede.
.venv/bin/python3 python/compila.py --mostrar || exit 1

echo
echo 'pronto. agora: ./verifica.sh'
