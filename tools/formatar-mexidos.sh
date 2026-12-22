#!/usr/bin/env bash
# Formata só os arquivos que mudaram em relação ao main (recomendação 5 do parecer técnico de 21/12/2026): o Python
# com o `ruff format` (pyproject.toml) e o Kotlin com o ktlint (.editorconfig). Nunca o projeto inteiro de uma vez,
# para o histórico não virar uma reformatação só.
#
#   tools/formatar-mexidos.sh            # formata o que mudou desde origin/main (commits, alterações e arquivos novos)
#   tools/formatar-mexidos.sh main       # outra base
#   tools/formatar-mexidos.sh --check    # só confere, não muda nada (sai com erro se algo precisar de formatação)
#
# Rode antes do commit, num commit próprio ou junto da mudança, nunca misturado com reformatação de arquivo não mexido.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."

base=origin/main
check=0
for arg in "$@"; do
    case $arg in
        --check) check=1 ;;
        -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
        *) base=$arg ;;
    esac
done

# Mudou desde a base: commits do branch, alterações ainda não commitadas e arquivos novos ainda fora do Git.
mexidos() {
    { git diff --name-only --diff-filter=AMR "$base"...HEAD -- "$@"
      git diff --name-only --diff-filter=AMR HEAD -- "$@"
      git ls-files --others --exclude-standard -- "$@"; } | sort -u
}

mapfile -t py < <(mexidos '*.py')
mapfile -t kt < <(mexidos '*.kt' '*.kts')
falhou=0

if [ ${#py[@]} -gt 0 ]; then
    if ! command -v ruff >/dev/null 2>&1; then
        echo "ruff não encontrado: instale com 'pipx install ruff' (a CI usa a 0.16.9)." >&2
        falhou=1
    elif [ $check -eq 1 ]; then
        ruff format --check "${py[@]}" || falhou=1
    else
        ruff format "${py[@]}"
    fi
fi

if [ ${#kt[@]} -gt 0 ]; then
    if ! command -v ktlint >/dev/null 2>&1; then
        echo "ktlint não encontrado: Kotlin mexido ficou sem formatar (${#kt[@]} arquivo(s))." >&2
        # No --check, não conseguir conferir não pode passar.
        if [ $check -eq 1 ]; then falhou=1; fi
    elif [ $check -eq 1 ]; then
        ktlint "${kt[@]}" || falhou=1
    else
        ktlint -F "${kt[@]}" || falhou=1
    fi
fi

[ ${#py[@]} -eq 0 ] && [ ${#kt[@]} -eq 0 ] && echo "Nenhum arquivo Python ou Kotlin mudou desde $base."
exit $falhou
