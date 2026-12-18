from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def gerar_pdf_relatorio(dados: dict) -> bytes:
    """Gera o PDF do relatorio de frequencia a partir do dict do selector."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles = getSampleStyleSheet()
    titulo = ParagraphStyle("titulo", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#1a3a5c"))
    subtitulo = ParagraphStyle("subtitulo", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1a3a5c"))
    normal = styles["Normal"]

    story = []
    story.append(Paragraph("Frequência a Aulas Presenciais", titulo))
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph(f"<b>Aluno:</b> {dados['aluno'].nome}", normal))
    story.append(Paragraph(f"<b>Telefone:</b> {dados['telefone']}", normal))
    nucleo = dados.get("nucleo_relatorio", "")
    igreja = dados.get("igreja_relatorio", "")
    if nucleo or igreja:
        story.append(Paragraph(f"<b>Núcleo/Igreja :</b> {nucleo}{' - ' + igreja if igreja else ''}", normal))
    story.append(Spacer(1, 0.5*cm))

    for t in dados["turmas"]:
        turma_nome = t["turma"].nome
        curso = getattr(t["turma"], "curso", None)
        titulo_turma = f"{turma_nome} ({curso.nome})" if curso else turma_nome
        story.append(Paragraph(titulo_turma, subtitulo))
        story.append(Spacer(1, 0.2*cm))

        story.append(Paragraph("Frequência", subtitulo))
        story.append(Spacer(1, 0.2*cm))

        linhas = [["ANO", "MÊS", "PRESENÇA"]]
        for linha in t["linhas"]:
            linhas.append([str(linha["ano"]), linha.get("mes_nome", str(linha["mes"])), ", ".join(str(d) for d in linha["dias"])])
        if len(linhas) == 1:
            linhas.append(["-", "-", "Sem presenças registradas"])
        tabela = Table(linhas, colWidths=[2*cm, 3*cm, 11*cm])
        tabela.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a5c")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(tabela)
        story.append(Spacer(1, 0.2*cm))

        story.append(Paragraph(f"<b>Assiduidade % :</b> {t['assiduidade']}%", normal))
        story.append(Paragraph(f"<b>Total de presenças :</b> {t['total_presencas']}", normal))
        story.append(Paragraph(f"<b>Total de aulas :</b> {t['total_aulas']}", normal))
        story.append(Spacer(1, 0.4*cm))

        story.append(Paragraph("Financeiro", subtitulo))
        fin = [["Mês", "Status", "Data Pagamento"]]
        for m in t["mensalidades"]:
            fin.append([m["mes_nome"], m["status"], m["data_status"].strftime("%d/%m/%Y") if m["data_status"] else "-"])
        if len(fin) == 1:
            fin.append(["-", "Sem mensalidades registradas", "-"])
        tabela_fin = Table(fin, colWidths=[3*cm, 6*cm, 7*cm])
        tabela_fin.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a5c")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story.append(tabela_fin)
        story.append(Spacer(1, 0.6*cm))

    doc.build(story)
    return buffer.getvalue()