from pytime_engine.instancia import (
    Atribuicao,
    Disciplina,
    Instancia,
    Professor,
    Recurso,
    RegraConfig,
    Slot,
    Turma,
    Turno,
)
from pytime_engine.resultado import AulaAlocada


def slots_semana(turno_id: str, dias: int = 5, por_dia: int = 4) -> list[Slot]:
    return [
        Slot(id=f"{turno_id}-d{d}-h{h}", dia=d, ordem=h, turno_id=turno_id)
        for d in range(dias)
        for h in range(por_dia)
    ]


def instancia_minima(
    dias: int = 5,
    por_dia: int = 4,
    cargas: dict[str, int] | None = None,  # disciplina -> carga da turma única
    professores_por_disciplina: dict[str, str] | None = None,
    regras: list[RegraConfig] | None = None,
    recursos: list[Recurso] | None = None,
    geminadas: dict[str, int] | None = None,  # disciplina -> nº pares
    recurso_ids: dict[str, list[str]] | None = None,  # disciplina -> recursos
    disponibilidade: dict[str, dict] | None = None,  # professor -> {slot: status}
    dias_folga: dict[str, int] | None = None,  # professor -> dias sem aula
) -> Instancia:
    """Uma turma, um turno; cargas devem somar dias*por_dia (matriz cheia)."""
    cargas = cargas or {"mat": 8, "por": 8, "his": 4}
    assert sum(cargas.values()) == dias * por_dia
    profs = professores_por_disciplina or {d: f"prof-{d}" for d in cargas}
    geminadas = geminadas or {}
    recurso_ids = recurso_ids or {}
    disponibilidade = disponibilidade or {}
    dias_folga = dias_folga or {}
    return Instancia(
        turnos=[Turno(id="manha", nome="Manhã")],
        slots=slots_semana("manha", dias, por_dia),
        turmas=[Turma(id="t1", nome="Turma 1", turno_id="manha")],
        disciplinas=[Disciplina(id=d, nome=d.capitalize()) for d in cargas],
        professores=[
            Professor(
                id=p,
                nome=p,
                disponibilidade=disponibilidade.get(p, {}),
                dias_folga=dias_folga.get(p, 0),
            )
            for p in sorted(set(profs.values()))
        ],
        atribuicoes=[
            Atribuicao(
                id=f"a-{d}",
                professor_id=profs[d],
                disciplina_id=d,
                turma_id="t1",
                carga_semanal=c,
                geminadas=geminadas.get(d, 0),
                recurso_ids=recurso_ids.get(d, []),
            )
            for d, c in cargas.items()
        ],
        recursos=recursos or [],
        regras=regras or [],
        budget_segundos=10,
    )


def grade_fixa(
    dias: list[str], turma_atrib: str = "", turno_id: str = "manha"
) -> list[AulaAlocada]:
    """Grade escrita à mão: uma linha por dia, uma disciplina por horário.

    `["mat mat por his", ...]` põe a atribuição `a-mat` + `turma_atrib` em
    `manha-d0-h0`, `manha-d0-h1` etc.
    """
    return [
        AulaAlocada(
            atribuicao_id=f"a-{disciplina}{turma_atrib}",
            slot_id=f"{turno_id}-d{d}-h{h}",
        )
        for d, linha in enumerate(dias)
        for h, disciplina in enumerate(linha.split())
    ]
