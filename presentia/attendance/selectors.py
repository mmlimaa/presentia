from datetime import date
from django.db.models import Count

from presentia.accounts.models import Aluno
from presentia.attendance.models import Matricula, Frequencia, Mensalidade
from presentia.courses.models import Aula

MESES_PT = [
    "", "JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO",
    "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO",
]


def obter_relatorio_aluno(telefone: str) -> dict:
    """Monta o relatorio de frequencia e financeiro do aluno pelo telefone."""
    aluno = Aluno.objects.filter(telefone=telefone).order_by("-criado_em").first()
    if not aluno:
        return {"aluno": None, "telefone": telefone, "turmas": [],
                "nucleo_relatorio": "", "igreja_relatorio": ""}

    matriculas = (
        Matricula.objects.filter(aluno=aluno, ativo=True, deleted_at__isnull=True)
        .select_related("turma", "turma__curso", "turma__nucleo", "turma__nucleo__igreja")
        .order_by("turma__nome")
    )

    relatorio = {
        "aluno": aluno,
        "telefone": telefone,
        "turmas": [],
        "nucleo_relatorio": "",
        "igreja_relatorio": "",
    }

    for matricula in matriculas:
        turma = matricula.turma
        if not turma:
            continue

        aulas = Aula.objects.filter(turma=turma).order_by("data")
        total_aulas = aulas.count()

        presencas = (
            Frequencia.objects.filter(
                matricula=matricula,
                status=Frequencia.Status.PRESENTE,
                deleted_at__isnull=True,
            )
            .select_related("aula")
            .order_by("aula__data")
        )

        dias_por_mes = {}
        for f in presencas:
            chave = (f.aula.data.year, f.aula.data.month)
            dias_por_mes.setdefault(chave, []).append(f.aula.data.day)

        linhas = [
            {
                "ano": ano,
                "mes": mes,
                "mes_nome": MESES_PT[mes] if 1 <= mes <= 12 else str(mes),
                "dias": sorted(set(dias)),
            }
            for (ano, mes), dias in sorted(dias_por_mes.items())
        ]

        total_presencas = presencas.count()
        assiduidade = (total_presencas / total_aulas * 100) if total_aulas else 0

        mensalidades = [
            {
                "numero_mes": m.numero_mes,
                "mes_nome": MESES_PT[m.numero_mes] if 1 <= m.numero_mes <= 12 else str(m.numero_mes),
                "status": m.status,
                "data_status": m.data_status,
            }
            for m in Mensalidade.objects.filter(matricula=matricula).order_by("numero_mes")
        ]

        nucleo_nome = turma.nucleo.nome if turma.nucleo else ""
        igreja_nome = (
            turma.nucleo.igreja.nome
            if (turma.nucleo and turma.nucleo.igreja)
            else ""
        )

        if not relatorio["nucleo_relatorio"]:
            relatorio["nucleo_relatorio"] = nucleo_nome
            relatorio["igreja_relatorio"] = igreja_nome

        relatorio["turmas"].append({
            "turma": turma,
            "nucleo_nome": nucleo_nome,
            "igreja_nome": igreja_nome,
            "linhas": linhas,
            "total_presencas": total_presencas,
            "total_aulas": total_aulas,
            "assiduidade": round(assiduidade, 1),
            "mensalidades": mensalidades,
        })

    return relatorio