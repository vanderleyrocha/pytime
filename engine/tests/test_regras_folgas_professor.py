import pytest
from conftest import grade_fixa, instancia_minima, slots_semana
from pydantic import ValidationError

from pytime_engine import avaliar, resolver
from pytime_engine.instancia import (
    Atribuicao,
    Disciplina,
    Instancia,
    Professor,
    RegraConfig,
    Turma,
    Turno,
)
from pytime_engine.resultado import AulaAlocada


def dias_trabalhados(grade, atribuicao_id):
    """Dias em que a atribuição tem aula (slot "manha-d{dia}-h{ordem}")."""
    return {a.slot_id.split("-")[1] for a in grade if a.atribuicao_id == atribuicao_id}


def regra(hard, peso=1):
    return RegraConfig(id="r-fol", tipo="folgas_professor", hard=hard, peso=peso)


def test_professor_recusa_dias_de_folga_negativos():
    with pytest.raises(ValidationError):
        Professor(id="p", nome="P", dias_folga=-1)


def test_folgas_hard_concentra_as_aulas_nos_dias_permitidos():
    # his: 4 aulas, 4 horários por dia; 4 folgas em 5 dias = tudo num dia só
    inst = instancia_minima(dias_folga={"prof-his": 4}, regras=[regra(hard=True)])
    r = resolver(inst)
    assert r.status == "otimo"
    assert len(dias_trabalhados(r.grade, "a-his")) == 1


def test_folgas_hard_impossivel_gera_inviavel_com_o_professor_no_nucleo():
    # mat: 8 aulas em 4 horários por dia ocupam ao menos 2 dias; 4 folgas
    # em 5 dias deixam só 1
    inst = instancia_minima(dias_folga={"prof-mat": 4}, regras=[regra(hard=True)])
    r = resolver(inst)
    assert r.status == "inviavel"
    assert "folgas:prof-mat" in r.nucleo_conflito


def test_folgas_soft_cumpridas_tem_custo_zero():
    inst = instancia_minima(dias_folga={"prof-mat": 3}, regras=[regra(hard=False)])
    r = resolver(inst)
    assert r.status == "otimo"
    assert len(dias_trabalhados(r.grade, "a-mat")) == 2
    assert sum(c.custo for c in r.custos) == 0


def test_folgas_soft_cobra_cada_folga_que_faltou():
    inst = instancia_minima(
        dias_folga={"prof-mat": 4}, regras=[regra(hard=False, peso=5)]
    )
    r = resolver(inst)
    assert r.status == "otimo"
    trabalhados = len(dias_trabalhados(r.grade, "a-mat"))
    assert trabalhados == 2
    [custo] = r.custos
    faltaram = trabalhados - (5 - 4)
    assert custo.custo == 5 * faltaram
    [ocorrencia] = custo.ocorrencias
    assert ocorrencia.unidades == faltaram


def test_folgas_soft_descreve_quantas_folgas_faltaram_ao_professor():
    inst = instancia_minima(
        dias_folga={"prof-his": 4, "prof-por": 1}, regras=[regra(hard=False, peso=2)]
    )
    # his em 3 dias (cabia 1): faltam 2 das 4 folgas; por em 4 dias: cumpre
    grade = grade_fixa(
        [
            "por por por por",
            "por por mat mat",
            "por mat mat his",
            "por mat mat his",
            "mat mat his his",
        ]
    )

    [custo] = avaliar(inst, grade).custos

    assert custo.custo == 4
    [ocorrencia] = custo.ocorrencias
    assert ocorrencia.descricao == "prof-his: dia de folga não cumprido (pedidos: 4)"
    assert ocorrencia.unidades == 2
    assert ocorrencia.celulas == []


def test_folgas_ignora_professor_sem_dias_de_folga():
    inst = instancia_minima(regras=[regra(hard=True)])
    r = resolver(inst)
    assert r.status == "otimo"
    assert r.nucleo_conflito == []


def test_folgas_soft_acima_da_semana_nao_torna_o_horario_inviavel():
    # 6 folgas numa semana de 5 dias valem como 5: a regra preferencial só
    # cobra, nunca proíbe. mat (17 aulas, 4 por dia) ocupa os 5 dias.
    inst = instancia_minima(
        cargas={"mat": 17, "por": 3},
        dias_folga={"prof-mat": 6},
        regras=[regra(hard=False, peso=2)],
    )
    r = resolver(inst)
    assert r.status == "otimo"
    assert len(dias_trabalhados(r.grade, "a-mat")) == 5
    [custo] = r.custos
    assert custo.custo == 2 * 5

    [reavaliado] = avaliar(inst, r.grade).custos
    assert reavaliado.custo == 2 * 5


def test_folgas_hard_acima_da_semana_aponta_o_professor():
    inst = instancia_minima(dias_folga={"prof-his": 6}, regras=[regra(hard=True)])
    r = resolver(inst)
    assert r.status == "inviavel"
    assert "folgas:prof-his" in r.nucleo_conflito


def test_folgas_hard_violadas_na_grade_editada_aparecem_no_avaliador():
    inst = instancia_minima(dias_folga={"prof-his": 4}, regras=[regra(hard=True)])
    grade = grade_fixa(
        [
            "por por por por",
            "por por mat mat",
            "por mat mat his",
            "por mat mat his",
            "mat mat his his",
        ]
    )
    assert avaliar(inst, grade).violacoes_hard == ["folgas:prof-his"]


def test_folgas_ignora_professor_com_folga_e_sem_aulas():
    inst = instancia_minima(regras=[regra(hard=True)])
    inst.professores.append(Professor(id="prof-novo", nome="Novo", dias_folga=5))
    r = resolver(inst)
    assert r.status == "otimo"
    assert r.nucleo_conflito == []


def dois_turnos(dias_folga, regras, sem_aula_tarde=()):
    """3 dias × 2 horários em cada turno; "x" dá aula nas duas turmas.

    Turma M (manhã) e turma T (tarde): disciplina "a" com x (2 aulas em
    cada) e "b" com um professor próprio de cada turma, que completa a
    grade. `sem_aula_tarde` tira horários da turma T.
    """
    slots = slots_semana("manha", 3, 2) + slots_semana("tarde", 3, 2)
    carga_b_tarde = 4 - len(sem_aula_tarde)
    return Instancia(
        turnos=[Turno(id="manha", nome="Manhã"), Turno(id="tarde", nome="Tarde")],
        slots=slots,
        turmas=[
            Turma(id="m", nome="M", turno_id="manha"),
            Turma(
                id="t",
                nome="T",
                turno_id="tarde",
                disponibilidade={s: "indisponivel" for s in sem_aula_tarde},
            ),
        ],
        disciplinas=[Disciplina(id="a", nome="A"), Disciplina(id="b", nome="B")],
        professores=[
            Professor(id=p, nome=p, dias_folga=dias_folga.get(p, 0))
            for p in ("x", "prof-m", "prof-t")
        ],
        atribuicoes=[
            Atribuicao(
                id="a-m",
                professor_id="x",
                disciplina_id="a",
                turma_id="m",
                carga_semanal=2,
            ),
            Atribuicao(
                id="b-m",
                professor_id="prof-m",
                disciplina_id="b",
                turma_id="m",
                carga_semanal=4,
            ),
            Atribuicao(
                id="a-t",
                professor_id="x",
                disciplina_id="a",
                turma_id="t",
                carga_semanal=2,
            ),
            Atribuicao(
                id="b-t",
                professor_id="prof-t",
                disciplina_id="b",
                turma_id="t",
                carga_semanal=carga_b_tarde,
            ),
        ],
        regras=regras,
        budget_segundos=10,
    )


def test_folga_e_o_dia_inteiro_para_professor_de_dois_turnos():
    # 2 folgas em 3 dias: as 4 aulas de x (manhã e tarde) no mesmo dia
    inst = dois_turnos({"x": 2}, [regra(hard=True)])
    r = resolver(inst)
    assert r.status == "otimo"
    dias = dias_trabalhados(r.grade, "a-m") | dias_trabalhados(r.grade, "a-t")
    assert len(dias) == 1


def test_dia_sem_horario_da_turma_conta_como_folga_e_sobra_nao_vira_credito():
    # turma T sem aula na quarta: prof-t (só na T) trabalha segunda e terça
    # e já tem a folga pedida, numa semana que continua tendo 3 dias. x
    # trabalha 1 dia e pediu 1 folga (tem 2): custo 0, nunca negativo.
    inst = dois_turnos(
        {"prof-t": 1, "x": 1},
        [regra(hard=False, peso=3)],
        sem_aula_tarde=("tarde-d2-h0", "tarde-d2-h1"),
    )
    grade = [
        AulaAlocada(atribuicao_id=atrib, slot_id=slot)
        for atrib, slot in [
            ("a-m", "manha-d0-h0"),
            ("a-m", "manha-d0-h1"),
            ("b-m", "manha-d1-h0"),
            ("b-m", "manha-d1-h1"),
            ("b-m", "manha-d2-h0"),
            ("b-m", "manha-d2-h1"),
            ("b-t", "tarde-d0-h0"),
            ("b-t", "tarde-d1-h0"),
            ("a-t", "tarde-d0-h1"),
            ("a-t", "tarde-d1-h1"),
        ]
    ]
    av = avaliar(inst, grade)
    assert av.violacoes_hard == []
    assert [c.custo for c in av.custos] == [0]


def test_folgas_soft_conta_a_folga_perdida_por_trabalhar_nos_dois_turnos():
    # x pediu 2 folgas em 3 dias; manhã na segunda e tarde na terça = 2 dias
    inst = dois_turnos({"x": 2}, [regra(hard=False, peso=3)])
    grade = [
        AulaAlocada(atribuicao_id=atrib, slot_id=slot)
        for atrib, slot in [
            ("a-m", "manha-d0-h0"),
            ("a-m", "manha-d0-h1"),
            ("b-m", "manha-d1-h0"),
            ("b-m", "manha-d1-h1"),
            ("b-m", "manha-d2-h0"),
            ("b-m", "manha-d2-h1"),
            ("b-t", "tarde-d0-h0"),
            ("b-t", "tarde-d0-h1"),
            ("a-t", "tarde-d1-h0"),
            ("a-t", "tarde-d1-h1"),
            ("b-t", "tarde-d2-h0"),
            ("b-t", "tarde-d2-h1"),
        ]
    ]
    [custo] = avaliar(inst, grade).custos
    assert custo.custo == 3
    [ocorrencia] = custo.ocorrencias
    assert ocorrencia.unidades == 1
