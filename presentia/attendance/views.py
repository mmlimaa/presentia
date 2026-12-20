from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from datetime import datetime, date
import calendar
import csv
import io
import re

from .models import Frequencia, Matricula, AlunoExperimental, Mensalidade
from presentia.courses.models import Nucleo, Aula, Curso, Turma
from presentia.churches.models import Igreja
from presentia.accounts.models import Aluno

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4, portrait
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# --- DASHBOARD ---
def dashboard_view(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    total_alunos = Aluno.objects.count()
    total_nucleos = Nucleo.objects.count()
    total_aulas = Aula.objects.count()
    
    ultimas_aulas = Aula.objects.filter(
        turma__isnull=False,
        frequencias__isnull=False
    ).distinct().select_related('turma', 'turma__curso', 'nucleo').order_by('-data', '-created_at')[:5]
    
    contexto = {
        'total_alunos': total_alunos,
        'total_nucleos': total_nucleos,
        'total_aulas': total_aulas,
        'ultimas_aulas': ultimas_aulas,
    }
    return render(request, 'dashboard.html', contexto)

# --- FREQUENCIA ---
def lista_frequencia(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    from django.db.models import Count
    from presentia.churches.models import Igreja
    from presentia.courses.models import Nucleo, Turma
    
    igreja_id = request.GET.get('igreja')
    nucleo_id = request.GET.get('nucleo')
    
    igrejas = Igreja.objects.all().order_by('nome')
    nucleos = Nucleo.objects.all().order_by('nome')
    
    if igreja_id:
        nucleos = nucleos.filter(igreja_id=igreja_id)
        
    turmas_dados = []
    
    if nucleo_id:
        # O ORM faz os JOINs e COUNTs (ativos, inativos, experimentais) de forma otimizada
        turmas = Turma.objects.filter(nucleo_id=nucleo_id).select_related('curso').annotate(
            ativos=Count('matriculas', filter=models.Q(matriculas__ativo=True), distinct=True),
            inativos=Count('matriculas', filter=models.Q(matriculas__ativo=False), distinct=True)
        ).order_by('-data_inicio')
        
        for turma in turmas:
            # Conta os experimentais no mesmo nucleo e curso da turma
            experimentais = AlunoExperimental.objects.filter(
                nucleo_id=turma.nucleo_id, 
                curso_id=turma.curso_id
            ).count()
            
            turmas_dados.append({
                'id': turma.id,
                'nome': turma.nome,
                'curso': turma.curso.nome,
                'data_inicio': turma.data_inicio,
                'data_fim': turma.data_fim,
                'ativos': turma.ativos,
                'inativos': turma.inativos,
                'experimentais': experimentais
            })
            
    return render(request, 'frequencia_lista.html', {
        'igrejas': igrejas,
        'nucleos': nucleos,
        'turmas': turmas_dados,
        'igreja_id': igreja_id,
        'nucleo_id': nucleo_id
    })
def chamada_nucleo(request, nucleo_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    nucleo = get_object_or_404(Nucleo, id=nucleo_id)
    turma_id = request.GET.get('turma')
    
    if not turma_id:
        messages.error(request, "Selecione uma turma.")
        return redirect('frequencia_lista')
        
    turma = get_object_or_404(Turma, id=turma_id)
    
    data_str = request.GET.get('data')
    if not data_str:
        data_str = datetime.today().strftime('%Y-%m-%d')
    
    data_aula = datetime.strptime(data_str, '%Y-%m-%d').date()

    aula, created = Aula.objects.get_or_create(
        nucleo=nucleo,
        data=data_aula,
        turma=turma,
        defaults={'topico': 'Aula Regular', 'curso': turma.curso}
    )
    
    frequencias = Frequencia.objects.filter(aula=aula).select_related('matricula__aluno')
    
    if not frequencias.exists():
        matriculas_ativas = Matricula.objects.filter(turma=turma, ativo=True)
        novas_frequencias = [
            Frequencia(aula=aula, matricula=mat, status=Frequencia.Status.AUSENTE) 
            for mat in matriculas_ativas
        ]
        Frequencia.objects.bulk_create(novas_frequencias)
        frequencias = Frequencia.objects.filter(aula=aula).select_related('matricula__aluno')

    if request.method == 'POST':
        for freq in frequencias:
            novo_status = request.POST.get(f'status_{freq.id}')
            if novo_status in [Frequencia.Status.PRESENTE, Frequencia.Status.AUSENTE, Frequencia.Status.JUSTIFICADA]:
                freq.status = novo_status
                freq.save()
        messages.success(request, "Chamada salva com sucesso!")
        return redirect(f"{request.path}?data={data_str}&turma={turma_id}")

    experimentais = AlunoExperimental.objects.filter(nucleo=nucleo, curso=turma.curso, data_visita__date=data_aula)
    
    return render(request, 'chamada.html', {
        'nucleo': nucleo,
        'turma': turma,
        'aula': aula,
        'frequencias': frequencias,
        'experimentais': experimentais,
        'data_str': data_str,
    })

# --- RELATORIOS ---
def consulta_frequencia(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    from presentia.churches.models import Igreja
    from presentia.courses.models import Nucleo, Turma
    
    igrejas = Igreja.objects.all().order_by('nome')
    nucleos = Nucleo.objects.all().order_by('nome')
    
    igreja_id = request.GET.get('igreja')
    nucleo_id = request.GET.get('nucleo')
    turma_id = request.GET.get('turma')
    aluno_nome = request.GET.get('aluno_nome')
    
    if igreja_id:
        nucleos = nucleos.filter(igreja_id=igreja_id)
        
    turmas = Turma.objects.none()
    if nucleo_id:
        turmas = Turma.objects.filter(nucleo_id=nucleo_id).order_by('-data_inicio')

    contexto = {
        'igrejas': igrejas, 
        'nucleos': nucleos, 
        'turmas': turmas,
        'igreja_id': igreja_id, 
        'nucleo_id': nucleo_id,
        'turma_id': turma_id,
        'aluno_nome': aluno_nome,
    }

    if turma_id:
        try:
            turma = get_object_or_404(Turma, id=turma_id)
            data_inicio = turma.data_inicio
            data_fim = turma.data_fim

            frequencias = Frequencia.objects.filter(
                aula__turma=turma,
                aula__data__gte=data_inicio,
                aula__data__lte=data_fim
            ).select_related('matricula__aluno', 'aula')

            if aluno_nome:
                frequencias = frequencias.filter(matricula__aluno__nome__icontains=aluno_nome)

            agrupado = {}
            for f in frequencias:
                mes_ano = f.aula.data.strftime('%Y-%m')
                nome = f.matricula.aluno.nome
                data_str = f.aula.data.strftime('%Y-%m-%d')
                
                if mes_ano not in agrupado:
                    agrupado[mes_ano] = {}
                if nome not in agrupado[mes_ano]:
                    agrupado[mes_ano][nome] = {}
                
                agrupado[mes_ano][nome][data_str] = f.status

            meses_pt = {'01': 'JAN', '02': 'FEV', '03': 'MAR', '04': 'ABR', '05': 'MAI', '06': 'JUN',
                        '07': 'JUL', '08': 'AGO', '09': 'SET', '10': 'OUT', '11': 'NOV', '12': 'DEZ'}

            blocos = []
            for mes in sorted(agrupado.keys()):
                aulas_mes = Aula.objects.filter(
                    turma=turma, 
                    data__year=int(mes.split('-')[0]), 
                    data__month=int(mes.split('-')[1])
                ).order_by('data')
                dias_do_mes = [a.data.day for a in aulas_mes]

                ano_mes = mes.split('-')
                mes_formatado = f"{meses_pt[ano_mes[1]]}/{ano_mes[0]}"

                alunos_do_mes = []
                for nome in sorted(agrupado[mes].keys()):
                    aluno_linha = {'nome': nome, 'dias': []}
                    for dia in dias_do_mes:
                        chave_data = f"{mes}-{dia:02d}"
                        status = agrupado[mes][nome].get(chave_data)
                        
                        if status == 'presente':
                            aluno_linha['dias'].append({'dia': dia, 'status': 'P', 'cor': 'text-green-600'})
                        elif status == 'ausente':
                            aluno_linha['dias'].append({'dia': dia, 'status': 'A', 'cor': 'text-red-600'})
                        elif status == 'justificada':
                            aluno_linha['dias'].append({'dia': dia, 'status': 'J', 'cor': 'text-black'})
                        else:
                            aluno_linha['dias'].append({'dia': dia, 'status': '-', 'cor': 'text-gray-400'})
                    
                    alunos_do_mes.append(aluno_linha)
                
                blocos.append({
                    'mes_ano': mes_formatado,
                    'dias': dias_do_mes,
                    'alunos': alunos_do_mes
                })

            contexto.update({
                'turma': turma,
                'blocos': blocos, 
                'gerado': True,
                'data_ini_formatada': data_inicio.strftime('%d/%m/%Y'),
                'data_fim_formatada': data_fim.strftime('%d/%m/%Y')
            })
        except Exception as e:
            messages.error(request, f"Erro no relatório: {e}")

    if request.GET.get('export') == 'pdf' and contexto.get('gerado'):
        return gerar_pdf_relatorio(contexto)

    return render(request, 'consulta_frequencia.html', contexto)

def gerar_pdf_relatorio(contexto):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="relatorio_{contexto["turma"].nome}.pdf"'
    
    page_width = landscape(A4)[0] - 60
    doc = SimpleDocTemplate(response, pagesize=landscape(A4), rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(name='TitleStyle', parent=styles['Heading1'], alignment=1)
    sub_style = ParagraphStyle(name='SubStyle', parent=styles['Normal'], alignment=1)
    
    elements.append(Paragraph("Lista de Presença - Extrato mensal", title_style))
    elements.append(Paragraph(f"Turma: {contexto['turma'].nome} - {contexto['turma'].curso.nome}", sub_style))
    elements.append(Paragraph(f"Período: {contexto['data_ini_formatada']} a {contexto['data_fim_formatada']}", sub_style))
    elements.append(Spacer(1, 20))

    for bloco in contexto['blocos']:
        elements.append(Paragraph(f"Mês/Ano: {bloco['mes_ano']}", ParagraphStyle(name='MesStyle', parent=styles['Heading2'])))
        elements.append(Spacer(1, 10))
        
        header = ["Aluno"] + [str(d) for d in bloco['dias']]
        data = [header]
        
        for aluno in bloco['alunos']:
            row = [aluno['nome']] + [d['status'] for d in aluno['dias']]
            data.append(row)
            
        table = Table(data, repeatRows=1)
        style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ])
        
        for r_idx, aluno in enumerate(bloco['alunos'], start=1):
            for c_idx, dia in enumerate(aluno['dias'], start=1):
                if dia['status'] == 'P':
                    style.add('TEXTCOLOR', (c_idx, r_idx), (c_idx, r_idx), colors.green)
                elif dia['status'] == 'A':
                    style.add('TEXTCOLOR', (c_idx, r_idx), (c_idx, r_idx), colors.red)
                elif dia['status'] == 'J':
                    style.add('TEXTCOLOR', (c_idx, r_idx), (c_idx, r_idx), colors.black)
                    
        table.setStyle(style)
        elements.append(table)
        elements.append(Spacer(1, 30))
    
    doc.build(elements)
    return response

# --- IMPORTACAO FINANCEIRA ---
def importar_planilha_financeira(request):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')

    turmas = Turma.objects.all().order_by('-data_inicio')

    if request.method == 'POST':
        turma_id = request.POST.get('turma')
        arquivo = request.FILES.get('planilha')

        if not turma_id or not arquivo:
            messages.error(request, "Selecione a turma e envie o arquivo CSV.")
            return render(request, 'importar_financeiro.html', {'turmas': turmas})

        try:
            turma = Turma.objects.get(id=turma_id)
            data = arquivo.read().decode('utf-8-sig')
            leitor = csv.reader(io.StringIO(data), delimiter=',')
            linhas = list(leitor)

            # Mapeia coluna -> numero do mes a partir do cabecalho (ex.: "2 MENSALIDADE")
            mapa_colunas = {}
            if linhas:
                cabecalho = linhas[0]
                for idx, col in enumerate(cabecalho):
                    m = re.search(r'(\d{1,2})\s*MENSALIDADE', col.strip().upper())
                    if m:
                        mapa_colunas[idx] = int(m.group(1))
                if cabecalho and "Nome" in cabecalho[0]:
                    linhas = linhas[1:]

            importados = 0
            alunos_cancelados = 0
            secao_atual = 'ativo'

            for linha in linhas:
                if not linha or len(linha) < 2:
                    continue

                linha_texto = " ".join(linha).upper()

                if "CANCELADO" in linha_texto:
                    if "CLIENTE" in linha_texto:
                        secao_atual = 'cancelado_cliente'
                    elif "INADIMPLENTE" in linha_texto:
                        secao_atual = 'cancelado_inadimplente'
                    else:
                        secao_atual = 'cancelado_generico'
                    continue

                email = ""
                for celula in linha:
                    if "@" in celula and "." in celula:
                        email = celula.strip().lower()
                        break

                if not email:
                    continue

                nome = linha[0].strip().upper() if len(linha) > 0 else "ALUNO SEM NOME"
                # Telefone: remove tudo que nao e digito (tira parenteses, espacos, hifen)
                telefone = re.sub(r'\D', '', linha[1]) if len(linha) > 1 else ""

                aluno, _ = Aluno.objects.get_or_create(
                    email=email,
                    defaults={'nome': nome, 'telefone': telefone, 'data_inicio': datetime.today().date()}
                )
                # Atualiza nome/telefone se o aluno ja existia e veio preenchido
                if aluno:
                    alterou = False
                    if nome and aluno.nome != nome:
                        aluno.nome = nome
                        alterou = True
                    if telefone and aluno.telefone != telefone:
                        aluno.telefone = telefone
                        alterou = True
                    if alterou:
                        aluno.save()

                matricula, _ = Matricula.objects.get_or_create(
                    aluno=aluno, turma=turma,
                    defaults={'nucleo': turma.nucleo, 'curso': turma.curso}
                )

                Mensalidade.objects.filter(matricula=matricula).delete()
                status_geral = 'Em dia'
                viu_vista = False

                if secao_atual.startswith('cancelado'):
                    matricula.ativo = False
                    if secao_atual == 'cancelado_inadimplente':
                        status_geral = 'Inadimplente'
                    alunos_cancelados += 1
                else:
                    matricula.ativo = True

                    # Primeiro, verifica se ha "A VISTA" em alguma coluna de mensalidade
                    for idx, valor_celula in enumerate(linha):
                        if idx not in mapa_colunas:
                            continue
                        valor = valor_celula.strip().upper()
                        if not valor:
                            continue
                        if 'VISTA' in valor or 'VISTA' in valor.encode('ascii', 'ignore').decode():
                            viu_vista = True
                            break

                    if viu_vista:
                        Mensalidade.objects.create(
                            matricula=matricula,
                            numero_mes=1,
                            status='À VISTA',
                            data_status=None
                        )
                        status_geral = 'Quitado'
                    else:
                        for idx, valor_celula in enumerate(linha):
                            if idx not in mapa_colunas:
                                continue
                            valor = valor_celula.strip().upper()
                            if not valor:
                                continue
                            numero_mes = mapa_colunas[idx]

                            if 'PAGO' in valor:
                                status = 'PAGO'
                            elif 'INADIMPLENTE' in valor:
                                status = 'INADIMPLENTE'
                                status_geral = 'Inadimplente'
                            elif 'AGUARDANDO' in valor:
                                status = 'AGUARDANDO'
                            else:
                                continue

                            data_status = None
                            match = re.search(r'(\d{2}/\d{2}/\d{4})', valor)
                            if match:
                                try:
                                    data_status = datetime.strptime(match.group(1), '%d/%m/%Y').date()
                                except ValueError:
                                    pass

                            Mensalidade.objects.create(
                                matricula=matricula,
                                numero_mes=numero_mes,
                                status=status,
                                data_status=data_status
                            )

                        if not Mensalidade.objects.filter(matricula=matricula).exists():
                            status_geral = 'Quitado'

                matricula.status_pagamento = status_geral
                matricula.save()
                importados += 1

            mensagem_resumo = f"{importados} alunos processados na turma {turma.nome} ({alunos_cancelados} desativados)."
            messages.success(request, mensagem_resumo)
            return render(request, 'importar_financeiro.html', {'turmas': turmas, 'resumo': mensagem_resumo})

        except Exception as e:
            messages.error(request, f"Erro ao importar: {e}")
            return render(request, 'importar_financeiro.html', {'turmas': turmas})

    return render(request, 'importar_financeiro.html', {'turmas': turmas})
def api_mensalidades_aluno(request, matricula_id):
    if not request.session.get('usuario_id'):
        return JsonResponse({'error': 'Nao autorizado'}, status=401)
        
    try:
        mensalidades = Mensalidade.objects.filter(
            matricula_id=matricula_id, 
            status='INADIMPLENTE'
        ).order_by('numero_mes')
        
        dados = []
        for m in mensalidades:
            dados.append({
                'mes': m.numero_mes,
                'status': m.status,
                'data': m.data_status.strftime('%d/%m/%Y') if m.data_status else 'Sem data'
            })
            
        return JsonResponse({'mensalidades': dados})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    elements.append(Paragraph("Relatório de Frequência das Aulas", title_style))
def relatorio_frequencia_aulas(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    from presentia.churches.models import Igreja
    from presentia.courses.models import Nucleo, Turma
    from presentia.accounts.models import Aluno
    from presentia.attendance.models import Matricula, Frequencia, Aula
    
    igrejas = Igreja.objects.all().order_by('nome')
    
    igreja_id = request.GET.get('igreja')
    nucleo_id = request.GET.get('nucleo')
    turma_id = request.GET.get('turma')
    pagamento_filtro = request.GET.get('pagamento', 'todos')
    
    # Se nao houver igreja, apenas mostra os filtros
    if not igreja_id:
        return render(request, 'relatorio_frequencia_aulas.html', {'igrejas': igrejas, 'gerado': False})
        
    # Busca os nucleos da igreja
    nucleos = Nucleo.objects.filter(igreja_id=igreja_id).order_by('nome')
    
    # Busca as turmas do nucleo ou da igreja
    turmas = Turma.objects.none()
    if nucleo_id:
        turmas = Turma.objects.filter(nucleo_id=nucleo_id).order_by('-data_inicio')
    else:
        turmas = Turma.objects.filter(nucleo__igreja_id=igreja_id).order_by('-data_inicio')

    # Define quais turmas serao processadas
    if turma_id:
        turmas_processar = Turma.objects.filter(id=turma_id)
    elif nucleo_id:
        turmas_processar = Turma.objects.filter(nucleo_id=nucleo_id)
    else:
        turmas_processar = Turma.objects.filter(nucleo__igreja_id=igreja_id)

    # Agrupamento
    dados_agrupados = {}
    for turma in turmas_processar:
        igreja_nome = turma.nucleo.igreja.nome
        nucleo_nome = turma.nucleo.nome
        
        if igreja_nome not in dados_agrupados:
            dados_agrupados[igreja_nome] = {}
        if nucleo_nome not in dados_agrupados[igreja_nome]:
            dados_agrupados[igreja_nome][nucleo_nome] = []
            
        total_aulas = Aula.objects.filter(turma=turma).count()
        matriculas = Matricula.objects.filter(turma=turma).select_related('aluno').order_by('aluno__nome')
        
        alunos_dados = []
        total_ativos = 0
        total_desligados = 0
        
        for mat in matriculas:
            # Filtro de pagamento
            if pagamento_filtro != 'todos':
                if pagamento_filtro == 'avista' and mat.status_pagamento != 'Quitado':
                    continue
                elif pagamento_filtro == 'adimplente' and mat.status_pagamento != 'Em dia':
                    continue
                elif pagamento_filtro == 'inadimplente' and mat.status_pagamento != 'Inadimplente':
                    continue

            if mat.ativo:
                total_ativos += 1
            else:
                total_desligados += 1
                
            percentual = 0
            total_presencas = Frequencia.objects.filter(matricula=mat, status=Frequencia.Status.PRESENTE).count()
            total_faltas = total_aulas - total_presencas
            if total_faltas < 0:
                total_faltas = 0
            if total_aulas > 0 and mat.ativo:
                percentual = int((total_presencas / total_aulas) * 100)
                
            status_pgto = mat.status_pagamento
            if status_pgto == 'Quitado':
                status_pgto = 'À Vista'
            elif status_pgto == 'Em dia':
                status_pgto = 'Adimplente'
                

            if not mat.ativo:
                status_pgto = ''
            alunos_dados.append({
                'nome': mat.aluno.nome,
                'ativo': mat.ativo,
                'aproveitamento': percentual,
                'total_presencas': total_presencas,
                'total_faltas': total_faltas,
                'status_pagamento': status_pgto,
            })
        
        # So adiciona a turma se tiver alunos depois do filtro
        if alunos_dados:
            dados_agrupados[igreja_nome][nucleo_nome].append({
                'nome': turma.nome,
                'curso': turma.curso.nome,
                'total_ativos': total_ativos,
                'total_desligados': total_desligados,
                'alunos': alunos_dados
            })

    # Verifica se o usuario clicou em "Exibir" ou "Gerar PDF"
    exibir_dados = request.GET.get('exibir') == 'true' or request.GET.get('export') == 'pdf'
    
    contexto = {
        'igrejas': igrejas,
        'nucleos': nucleos,
        'turmas': turmas,
        'igreja_id': igreja_id,
        'nucleo_id': nucleo_id,
        'turma_id': turma_id,
        'pagamento_filtro': pagamento_filtro,
        'dados_agrupados': dados_agrupados if exibir_dados else {},
        'gerado': exibir_dados
    }

    if request.GET.get('export') == 'pdf' and contexto.get('gerado'):
        return gerar_pdf_relatorio_frequencia(contexto)

    return render(request, 'relatorio_frequencia_aulas.html', contexto)


def gerar_pdf_relatorio_frequencia(contexto):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="relatorio_frequencia_aulas.pdf"'
    
    doc = SimpleDocTemplate(response, pagesize=portrait(A4), rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(name='TitleStyle', parent=styles['Heading1'], alignment=1)
    sub_style = ParagraphStyle(name='SubStyle', parent=styles['Normal'], alignment=1)
    
    elements.append(Paragraph("Relatório de Frequência das Aulas", title_style))
    elements.append(Paragraph("Presentia - Controle de Frequência", sub_style))
    elements.append(Spacer(1, 20))

    for igreja_nome, nucleos in contexto['dados_agrupados'].items():
        elements.append(Paragraph(f"Igreja: {igreja_nome}", ParagraphStyle(name='IgrejaStyle', parent=styles['Heading2'])))
        elements.append(Spacer(1, 10))
        
        for nucleo_nome, turmas in nucleos.items():
            elements.append(Paragraph(f"Núcleo: {nucleo_nome}", ParagraphStyle(name='NucleoStyle', parent=styles['Heading3'])))
            elements.append(Spacer(1, 10))
            
            for turma in turmas:
                elements.append(Paragraph(f"Turma: {turma['nome']} ({turma['curso']}) - Ativos: {turma['total_ativos']} | Desligados: {turma['total_desligados']}", ParagraphStyle(name='TurmaStyle', parent=styles['Normal'])))
                elements.append(Spacer(1, 5))
                
                # Tabela de Alunos
                header = ["Aluno", "Total de Presenças", "Total de Faltas", "Aproveitamento", "Pagamento", "Status"]
                data = [header]
                
                for aluno in turma['alunos']:
                    status = "Ativo" if aluno['ativo'] else "Desligado"
                    data.append([aluno['nome'], str(aluno.get('total_presencas', 0)), str(aluno.get('total_faltas', 0)), f"{aluno['aproveitamento']}%", aluno['status_pagamento'], status])
                    
                table = Table(data, colWidths=[180, 60, 55, 60, 70, 55])
                style = TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                    ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ])
                
                # Colorir aproveitamento
                for r_idx, aluno in enumerate(turma['alunos'], start=1):
                    if aluno['aproveitamento'] >= 75:
                        style.add('TEXTCOLOR', (3, r_idx), (3, r_idx), colors.green)
                    elif aluno['aproveitamento'] >= 50:
                        style.add('TEXTCOLOR', (3, r_idx), (3, r_idx), colors.orange)
                    else:
                        style.add('TEXTCOLOR', (3, r_idx), (3, r_idx), colors.red)
                        
                    # Colorir status
                    if aluno['status_pagamento'] == 'Inadimplente':
                        style.add('TEXTCOLOR', (4, r_idx), (4, r_idx), colors.red)
                        
                table.setStyle(style)
                elements.append(table)
                elements.append(Spacer(1, 20))
    
    doc.build(elements)
    return response

# --- ADMINISTRACAO DE ALUNOS EXPERIMENTAIS ---
def lista_alunos_experimentais(request):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        messages.error(request, "Acesso negado.")
        return redirect('dashboard')

    # Captura os filtros
    igreja_id = request.GET.get('igreja')
    turma_id = request.GET.get('turma')

    igrejas = Igreja.objects.all().order_by('nome')
    
    # Filtra as turmas baseado na igreja selecionada
    turmas = Turma.objects.none()
    if igreja_id:
        turmas = Turma.objects.filter(nucleo__igreja_id=igreja_id).select_related('nucleo', 'curso').order_by('-data_inicio')
        
    if not turma_id and turmas.exists():
        turma_id = str(turmas.first().id)

    alunos_experimentais = AlunoExperimental.objects.none()
    
    if turma_id:
        turma = get_object_or_404(Turma, id=turma_id)
        alunos_experimentais = AlunoExperimental.objects.filter(
            nucleo=turma.nucleo, 
            curso=turma.curso
        ).order_by('nome_completo')

    contexto = {
        'igrejas': igrejas,
        'turmas': turmas,
        'alunos_experimentais': alunos_experimentais,
        'igreja_id': igreja_id,
        'turma_id': turma_id,
    }
    
    return render(request, 'admin_alunos_experimentais.html', contexto)

# --- EDICAO E EXCLUSAO DE ALUNO EXPERIMENTAL ---
from presentia.accounts.views import AlunoExperimentalForm

from django import forms

class EditarAlunoExperimentalForm(forms.ModelForm):
    class Meta:
        model = AlunoExperimental
        fields = ['nome_completo', 'celular', 'data_visita']
        widgets = {
            'nome_completo': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg uppercase', 'placeholder': 'Nome completo'}),
            'celular': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': '11999999999', 'maxlength': '11'}),
            'data_visita': forms.DateInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'type': 'date'}, format='%Y-%m-%d'),
        }

    def clean_nome_completo(self):
        nome = self.cleaned_data.get('nome_completo')
        if nome:
            return nome.upper()
        return nome

    def clean_celular(self):
        celular = self.cleaned_data.get('celular')
        if celular:
            celular = ''.join(filter(str.isdigit, celular))
            if len(celular) != 11:
                raise forms.ValidationError("O celular deve ter exatamente 11 dígitos (DDD + número).")
        return celular

def editar_aluno_experimental(request, aluno_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    aluno = get_object_or_404(AlunoExperimental, id=aluno_id)
    turma_id = request.GET.get('turma')
    
    if request.method == 'POST':
        form = EditarAlunoExperimentalForm(request.POST, instance=aluno)
        if form.is_valid():
            form.save()
            messages.success(request, "Aluno experimental atualizado com sucesso!")
            return redirect(f"/admin/alunos-experimentais/?turma={turma_id}")
    else:
        form = EditarAlunoExperimentalForm(instance=aluno)
        
    return render(request, 'experimental_editar.html', {'form': form, 'aluno': aluno, 'turma_id': turma_id})
def excluir_aluno_experimental(request, aluno_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    aluno = get_object_or_404(AlunoExperimental, id=aluno_id)
    turma_id = request.GET.get('turma')
    
    if request.method == 'POST':
        nome = aluno.nome_completo
        aluno.delete()
        messages.success(request, f"Aluno experimental {nome} excluído com sucesso!")
        return redirect(f"/admin/alunos-experimentais/?turma={turma_id}")
        
    return render(request, 'experimental_excluir.html', {'aluno': aluno, 'turma_id': turma_id})

# --- Consulta publica de frequencia (sem autenticacao) ---
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import ensure_csrf_cookie
from django.core.cache import cache, caches

from presentia.accounts.models import Aluno
from presentia.attendance.services.token_service import gerar_token, validar_token
from presentia.common.services.sms_service import enviar_sms
from presentia.attendance.selectors import obter_relatorio_aluno


def _rate_limit_ok(ip: str) -> bool:
    chave = f"rate_consulta:{ip}"
    _token_cache = caches['token_cache']
    count = _token_cache.get(chave, 0)
    if count >= 5:
        return False
    _token_cache.set(chave, count + 1, timeout=60)
    return True


@ensure_csrf_cookie
@require_http_methods(["GET", "POST"])
def consulta_frequencia_view(request):
    if request.method == "GET":
        return render(request, "attendance/consulta_frequencia.html")

    ip = request.META.get("REMOTE_ADDR", "desconhecido")
    if not _rate_limit_ok(ip):
        return JsonResponse({"erro": "Muitas tentativas. Aguarde 1 minuto."}, status=429)

    telefone = request.POST.get("telefone", "").strip()
    if not telefone.isdigit() or len(telefone) != 11:
        return JsonResponse({"erro": "Formato inválido. Use 11 dígitos."}, status=400)

    aluno = Aluno.objects.filter(telefone=telefone).first()
    if not aluno:
        return JsonResponse({"erro": "Telefone não cadastrado como aluno."}, status=404)

    if request.POST.get("acao") == "validar":
        token = request.POST.get("token", "").strip()
        if not validar_token(telefone, token):
            return JsonResponse({"erro": "Token inválido ou expirado."}, status=400)
        dados = obter_relatorio_aluno(telefone)
        return render(request, "attendance/relatorio_frequencia.html", {"dados": dados})

    token = gerar_token(telefone)
    numero_whatsapp = f"55{telefone}"
    ok, motivo = enviar_sms(telefone, f"Seu token Presentia: {token}")
    if not ok:
        mensagens = {
            "numero_invalido": "Número de telefone inválido para envio de SMS. Verifique o cadastro.",
            "opt_out": "Este número optou por não receber SMS. Entre em contato com a coordenação.",
            "limite_excedido": "Limite de envio de SMS excedido. Tente novamente em alguns minutos.",
            "nao_autorizado": "Falha de autenticação no serviço de SMS. Avise a coordenação.",
            "geo_bloqueado": "Envio de SMS para esta região não está habilitado. Avise a coordenação.",
            "sem_conexao": "Falha de comunicação com o serviço de SMS. Tente novamente em alguns minutos.",
            "indisponivel": "Serviço de SMS indisponível no momento. Tente novamente mais tarde.",
        }
        return JsonResponse({"erro": mensagens.get(motivo, "Falha ao enviar token. Tente novamente.")}, status=503 if motivo in ("limite_excedido", "indisponivel") else 500)

    return JsonResponse({"mensagem": f"Token enviado por SMS para {telefone}. Digite-o em até 2 minutos."})

# --- PDF do relatorio de frequencia (publico) ---
from django.http import HttpResponse
from presentia.attendance.services.pdf_service import gerar_pdf_relatorio


@require_http_methods(["GET"])
def consulta_frequencia_pdf(request):
    telefone = request.GET.get("telefone", "").strip()
    if not telefone.isdigit() or len(telefone) != 11:
        return HttpResponse("Telefone inválido", status=400)
    dados = obter_relatorio_aluno(telefone)
    pdf = gerar_pdf_relatorio(dados)
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="frequencia_{telefone}.pdf"'
    return resp