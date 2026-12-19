from ..modelo import ContextoModelo
from .base import Regra, registrar


@registrar
class RegraFolgasProfessor(Regra):
    """Garante a cada professor `dias_folga` dias da semana sem nenhuma aula.

    O motor escolhe quais dias; a escola só informa a quantidade
    (`Professor.dias_folga`; 0 = sem exigência). Hard: o professor trabalha
    em no máximo `dias da semana - dias_folga` dias, com um literal por
    professor no núcleo de conflito (`folgas:<professor_id>`). Soft: cobra
    1×peso por dia de folga que faltou, numa ocorrência por professor cujas
    `unidades` são as folgas que faltaram (a tela mostra "×N" ao lado).

    Os dias da semana são os dias com horário em qualquer turno da
    instância. Folga é o dia inteiro: um professor de dois turnos só folga
    no dia em que não tem aula em nenhum deles. Dia em que as turmas do
    professor não têm horário já conta como folga.

    Pedido maior que os dias da semana vale como a semana inteira (6 folgas
    em 5 dias = 5): no hard é inviável para quem tem aula, no soft cobra
    cada dia trabalhado.

    As ocorrências não marcam células: a folga que faltou não tem um dia
    próprio (qualquer dia trabalhado poderia ser o excedente).

    Limitação: o núcleo de conflito diz quais professores não cabem, não
    quantas folgas faltam; a contagem exata só existe no modo soft.
    """

    tipo = "folgas_professor"

    def aplicar(self, ctx: ContextoModelo) -> None:
        dias_semana = len({s.dia for s in ctx.instancia.slots})
        for prof in ctx.instancia.professores:
            if prof.dias_folga <= 0:
                continue
            slots_por_dia: dict[int, set[str]] = {}
            for a in ctx.instancia.atribuicoes:
                if a.professor_id == prof.id:
                    for s in ctx.slots_da_turma(a.turma_id):
                        slots_por_dia.setdefault(s.dia, set()).add(s.id)
            if not slots_por_dia:
                continue  # sem aulas: todos os dias são folga
            trabalha = []
            for dia, slot_ids in sorted(slots_por_dia.items()):
                trab_dia = ctx.model.new_bool_var(
                    f"{self.config.id}_trab_{prof.id}_{dia}"
                )
                ocupacoes = [
                    ctx.occ_professor(prof.id, sid) for sid in sorted(slot_ids)
                ]
                for ocupacao in ocupacoes:
                    ctx.model.add(ocupacao <= trab_dia)
                if not self.config.hard:
                    # amarrado por cima: o custo é exato mesmo em solução
                    # só viável (sem prova de ótimo)
                    ctx.model.add(trab_dia <= sum(ocupacoes))
                trabalha.append(trab_dia)
            # pedido acima da semana vale como a semana inteira: sem o piso,
            # o teto de `faltaram` proibiria dias de trabalho no modo soft
            limite = max(0, dias_semana - prof.dias_folga)
            if self.config.hard:
                lit = ctx.assumption(f"folgas:{prof.id}")
                ctx.model.add(sum(trabalha) <= limite).only_enforce_if(lit)
            else:
                faltaram = ctx.model.new_int_var(
                    0, len(trabalha), f"{self.config.id}_falta_{prof.id}"
                )
                ctx.model.add_max_equality(faltaram, [sum(trabalha) - limite, 0])
                ctx.adicionar_custo(
                    self.config.id,
                    self.tipo,
                    faltaram,
                    self.config.peso,
                    f"{prof.nome}: dia de folga não cumprido"
                    f" (pedidos: {prof.dias_folga})",
                )
