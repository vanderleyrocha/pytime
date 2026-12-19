import pytest
from conftest import grade_fixa, instancia_minima
from pydantic import ValidationError

from pytime_engine import avaliar, resolver
from pytime_engine.instancia import Professor, RegraConfig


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
