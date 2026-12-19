---
name: benchmark
description: Use when uma mudança toca engine/src/pytime_engine/modelo.py, solver.py ou uma regra usada pelo gerador, ou quando o usuário pedir para rodar/comparar o benchmark do motor, medir desempenho ou verificar regressão de tempo nos casos 20/40/80 turmas.
---

# Benchmark do motor (20/40/80 turmas)

## Princípio

O número só vale **comparado na mesma máquina, na mesma hora**: rode a
`master` e a branch em sequência. Medições registradas em outra máquina
servem de referência de ordem de grandeza, não de critério (a VPS tem 2 vCPUs
e precisa de 180 s no caso 80; a máquina de desenvolvimento resolve em 60 s).

## Quando é obrigatório

- Mudança em `modelo.py` ou `solver.py`.
- Mudança em regra que o gerador (`pytime_engine/gerador.py`) ativa.
- Mudança no próprio `gerador.py` (altera as instâncias medidas).

Regra nova que o gerador não usa não muda o modelo do benchmark: dispensa.
Mudança só no avaliador da edição manual usa o outro script (ver abaixo).

## Passos

1. **Preparar**: feche o que disputa CPU (build do app, suíte de testes,
   outro solve). O solver usa 8 workers; ruído de carga vira "regressão".
2. **Linha de base (`master`)** numa worktree, sem mexer na árvore de trabalho:

   ```bash
   git worktree add ../pytime-bench-master master
   cd ../pytime-bench-master/engine
   PYTHONPATH=src python -c "import pytime_engine; print(pytime_engine.__file__)"
   PYTHONPATH=src python bench/benchmark.py
   ```

   O `print` deve apontar para a worktree. O motor está instalado em modo
   editável a partir da árvore principal; sem o `PYTHONPATH=src` você mede a
   branch duas vezes. No PowerShell: `$env:PYTHONPATH = "src"`.
3. **Branch**, logo em seguida, na árvore principal:

   ```bash
   cd engine && python bench/benchmark.py
   ```

4. **Variante com turmas sem aula** (só se a mudança envolve disponibilidade
   de turma/disciplina ou slots): `python bench/benchmark.py --sem-aula 0.25`.
5. **Limpar**: `git worktree remove ../pytime-bench-master`.

Cada execução leva cerca de 3 min (3 casos × budget de 60 s) e ocupa até
~2 GB de memória no caso 80. Rode em segundo plano e aguarde o término.

## Como ler o resultado

| Coluna | Critério |
|---|---|
| `status` | `otimo` ou `viavel` nos três casos. `sem_solucao_no_budget` ou `inviavel` onde a `master` resolve é regressão (o script sai com código 1). |
| `tempo(s)` | Compare com a `master`. Passar do budget em até ~10% no caso 80 é conhecido (construção do modelo e extração ficam fora do budget do CP-SAT). Aumento além disso em relação à `master` é regressão. |
| `custo` | **Não é critério sozinho.** Solução `viavel` não tem prova de ótimo e o custo oscila muito entre execuções (o caso 80 já mediu 8786 e 5648 com modelos idênticos). Só investigue se o custo piorar de forma consistente em duas execuções ou junto com o tempo. |
| `aulas` | Deve ser igual ao da `master`, salvo mudança intencional no gerador. |

Resultado duvidoso: repita as duas medições antes de concluir. Uma execução
isolada não distingue ruído de regressão.

## Última medição registrada

Não há arquivo único de medições. Procure a mais recente:

```bash
rg -n -i "benchmark" docs --glob "*.md"
```

Referências na data desta skill: seção "Execução" de
`docs/superpowers/plans/2026-10-19-disponibilidade-turma-disciplina.md`
(máquina de desenvolvimento) e "Limites e desempenho medidos" em
`docs/deploy-vps.md` (VPS).

## Registrar

Anote a comparação no documento do trabalho (plano em
`docs/superpowers/plans/` ou descrição do PR), no formato já usado:

```markdown
**Benchmark** (`bench/benchmark.py`, seed 7, budget 60 s, <máquina>;
master × branch rodados em sequência na mesma máquina):

| turmas | master: status / custo / tempo | branch |
|---|---|---|
| 20 | viavel / 471 / 60,4 s | viavel / 462 / 60,4 s |
```

Feche com uma frase de conclusão ("sem regressão de tempo" ou o que mudou e
por quê). Mudança que altera o desempenho na VPS pede atualizar também a
tabela de `docs/deploy-vps.md`.

## Avaliador da edição manual

Mudança em `avaliador.py` ou no caminho de `avaliar` usa
`python bench/benchmark_avaliar.py` (meta da spec: p95 ≤ 1 s em 80 turmas).
A mesma regra de comparar `master` × branch em sequência se aplica.

## Armadilhas

- `--budget` menor que 60 s serve para testar se o script roda, não para
  medir: o caso 80 não fecha e o resultado não é comparável.
- O gerador usa `seed=7` fixo; não troque a seed para "melhorar" o número.
- Não rode o benchmark na VPS sem necessidade: ela divide CPU e memória com
  outro site em produção.
