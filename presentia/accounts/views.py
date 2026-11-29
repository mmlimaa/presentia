from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views.generic import CreateView
from django.urls import reverse_lazy
from django import forms
from .models import Usuario, SolicitacaoAcesso, Aluno
from presentia.courses.models import Nucleo, Curso
from presentia.attendance.models import Matricula, AlunoExperimental, Aula, Frequencia
from django.contrib.auth.hashers import make_password

# --- FORMULÃƒÆ’Ã‚ÂRIO DE SOLICITAÃƒÆ’Ã¢â‚¬Â¡ÃƒÆ’Ã†â€™O DE ACESSO ---
class SolicitacaoAcessoForm(forms.ModelForm):
    nome_completo = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': 'NOME COMPLETO'}))
    login = forms.CharField(max_length=30, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': 'login'}))
    senha = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': 'Senha (6 a 16 caracteres)'}), min_length=6, max_length=16, required=True)
    email = forms.EmailField(max_length=100, required=True, widget=forms.EmailInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': 'email@exemplo.com'}))
    telefone = forms.CharField(max_length=15, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': '(11) 99999-9999'}))

    class Meta:
        model = SolicitacaoAcesso
        fields = ['nome_completo', 'login', 'email', 'telefone']

    def clean_nome_completo(self):
        nome = self.cleaned_data.get('nome_completo')
        return nome.upper() if nome else nome

    def clean_login(self):
        login = self.cleaned_data.get('login')
        if login:
            login = login.lower()
            if Usuario.objects.filter(login=login).exists() or SolicitacaoAcesso.objects.filter(login=login).exists():
                raise forms.ValidationError("Este login jÃƒÆ’Ã‚Â¡ estÃƒÆ’Ã‚Â¡ em uso ou em anÃƒÆ’Ã‚Â¡lise.")
        return login

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            email = email.lower()
            if Usuario.objects.filter(email=email).exists() or SolicitacaoAcesso.objects.filter(email=email).exists():
                raise forms.ValidationError("Este e-mail jÃƒÆ’Ã‚Â¡ estÃƒÆ’Ã‚Â¡ cadastrado ou em anÃƒÆ’Ã‚Â¡lise.")
        return email

    def save(self, commit=True):
        solicitacao = super().save(commit=False)
        solicitacao.senha_hash = make_password(self.cleaned_data['senha'])
        if commit:
            solicitacao.save()
        return solicitacao

# --- VIEWS DE AUTENTICAÃƒÆ’Ã¢â‚¬Â¡ÃƒÆ’Ã†â€™O ---
def login_view(request):
    if request.session.get('usuario_id'):
        return redirect('dashboard')

    if request.method == 'POST':
        login_digitado = request.POST.get('username', '').strip().lower()
        senha_digitada = request.POST.get('password', '').strip()

        if not login_digitado or not senha_digitada:
            messages.error(request, "Por favor, preencha todos os campos.")
            return render(request, 'login.html')

        try:
            user = Usuario.objects.get(login=login_digitado)
            if user.check_senha(senha_digitada):
                request.session['usuario_id'] = user.id
                request.session['usuario_nome'] = user.nome_completo
                request.session['usuario_is_admin'] = user.is_admin
                return redirect('dashboard')
            else:
                messages.error(request, "Senha incorreta.")
        except Usuario.DoesNotExist:
            messages.error(request, "UsuÃƒÆ’Ã‚Â¡rio nÃƒÆ’Ã‚Â£o encontrado.")
            
    return render(request, 'login.html')

def logout_view(request):
    request.session.flush()
    return redirect('login')

class SolicitacaoAcessoView(CreateView):
    form_class = SolicitacaoAcessoForm
    template_name = 'solicitar_acesso.html'
    success_url = reverse_lazy('login')

    def form_valid(self, form):
        messages.success(self.request, "SolicitaÃƒÆ’Ã‚Â§ÃƒÆ’Ã‚Â£o enviada com sucesso! Aguarde a aprovaÃƒÆ’Ã‚Â§ÃƒÆ’Ã‚Â£o.")
        return super().form_valid(form)

# --- FORMULÃƒÆ’Ã‚ÂRIO E VIEWS DE ALUNO ---
class AlunoForm(forms.ModelForm):
    nome = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500', 'placeholder': 'Nome completo'}))
    telefone = forms.CharField(max_length=11, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500', 'placeholder': '11999999999'}))
    email = forms.EmailField(max_length=100, required=True, widget=forms.EmailInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500', 'placeholder': 'email@exemplo.com'}))
    data_inicio = forms.DateField(
        widget=forms.DateInput(
            format='%Y-%m-%d', 
            attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500', 'type': 'date'}
        ), 
        label="Data de MatrÃƒÆ’Ã‚Â­cula"
    )

    class Meta:
        model = Aluno
        fields = ['nome', 'telefone', 'email', 'data_inicio']

    def clean_telefone(self):
        tel = self.cleaned_data.get('telefone')
        if tel:
            tel = ''.join(filter(str.isdigit, tel))
            if len(tel) != 11:
                raise forms.ValidationError("O telefone deve ter 11 dÃƒÆ’Ã‚Â­gitos (DDD + nÃƒÆ’Ã‚Âºmero).")
        return tel

def alunos_nucleo(request, nucleo_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    nucleo = get_object_or_404(Nucleo, id=nucleo_id)
    cursos = Curso.objects.all().order_by('ordem')
    
    # Se nenhum curso foi selecionado, pega o primeiro por padrao
    curso_id = request.GET.get('curso')
    if curso_id:
        curso_selecionado = get_object_or_404(Curso, id=curso_id)
    else:
        curso_selecionado = cursos.first()
        
    if curso_selecionado:
        matriculas = Matricula.objects.filter(nucleo=nucleo, curso=curso_selecionado).select_related('aluno').order_by('aluno__nome')
        experimentais = AlunoExperimental.objects.filter(nucleo=nucleo, curso=curso_selecionado).order_by('-data_visita')
    else:
        matriculas = Matricula.objects.none()
        experimentais = AlunoExperimental.objects.none()
    
    return render(request, 'alunos_nucleo.html', {
        'nucleo': nucleo, 
        'matriculas': matriculas, 
        'experimentais': experimentais,
        'cursos': cursos,
        'curso_selecionado': curso_selecionado
    })


def novo_aluno_nucleo(request, nucleo_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    nucleo = get_object_or_404(Nucleo, id=nucleo_id)
    curso_id = request.GET.get('curso')
    curso = get_object_or_404(Curso, id=curso_id) if curso_id else None
    
    if not curso:
        messages.error(request, "Por favor, selecione um perÃƒÆ’Ã‚Â­odo antes de matricular.")
        return redirect('alunos_nucleo', nucleo_id=nucleo.id)
    
    if request.method == 'POST':
        form = AlunoForm(request.POST)
        if form.is_valid():
            aluno = form.save()
            Matricula.objects.create(aluno=aluno, nucleo=nucleo, curso=curso)
            messages.success(request, f"Aluno matriculado com sucesso no perÃƒÆ’Ã‚Â­odo {curso.nome}!")
            return redirect(f"/nucleos/{nucleo.id}/alunos/?curso={curso.id}")
    else:
        form = AlunoForm()
        
    return render(request, 'aluno_form.html', {'form': form, 'nucleo': nucleo, 'curso': curso})

def editar_aluno(request, aluno_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    aluno = get_object_or_404(Aluno, id=aluno_id)
    nucleo_id = request.GET.get('nucleo_id') or request.POST.get('nucleo_id')
    turma_id = request.GET.get('turma_id') or request.POST.get('turma_id')
    origem = request.GET.get('origem') or request.POST.get('origem')
    
    nucleo = get_object_or_404(Nucleo, id=nucleo_id) if nucleo_id else None
    
    if request.method == 'POST':
        form = AlunoForm(request.POST, instance=aluno)
        if form.is_valid():
            form.save()
            messages.success(request, "Dados do aluno atualizados com sucesso!")
            
            # Redirecionamento inteligente baseado na origem
            if origem == 'frequencia' and turma_id:
                # Volta para a frequencia
                data_hoje = __import__('datetime').date.today().strftime('%Y-%m-%d')
                return redirect(f"/turmas/{turma_id}/frequencia/?data={data_hoje}")
            elif turma_id:
                return redirect('alunos_turma', turma_id=turma_id)
            elif nucleo_id:
                return redirect('alunos_nucleo', nucleo_id=nucleo_id)
            return redirect('dashboard')
    else:
        form = AlunoForm(instance=aluno)
        
    return render(request, 'aluno_editar.html', {
        'form': form, 
        'aluno': aluno, 
        'nucleo': nucleo,
        'turma_id': turma_id,
        'origem': origem
    })




class AlunoExperimentalForm(forms.ModelForm):
    nome_completo = forms.CharField(
        max_length=150, 
        required=True, 
        widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg uppercase', 'placeholder': 'Nome completo'})
    )
    celular = forms.CharField(
        max_length=11, 
        required=True, 
        widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': '11999999999', 'maxlength': '11'})
    )

    class Meta:
        model = AlunoExperimental
        fields = ['nome_completo', 'celular']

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
            if AlunoExperimental.objects.filter(celular=celular).exists():
                raise forms.ValidationError("Este celular já foi utilizado em uma aula experimental anteriormente. O aluno deve ser matriculado como regular.")
        return celular

    

# --- VIEWS DE ALUNO EXPERIMENTAL ---
def novo_aluno_experimental(request, nucleo_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    nucleo = get_object_or_404(Nucleo, id=nucleo_id)
    curso_id = request.GET.get('curso')
    curso = get_object_or_404(Curso, id=curso_id) if curso_id else None
    
    if not curso:
        messages.error(request, "Por favor, selecione um perÃƒÆ’Ã‚Â­odo antes de cadastrar um aluno experimental.")
        return redirect('alunos_nucleo', nucleo_id=nucleo.id)

    if request.method == 'POST':
        form = AlunoExperimentalForm(request.POST)
        if form.is_valid():
            aluno = form.save(commit=False)
            aluno.nucleo = nucleo
            aluno.curso = curso
            aluno.save()
            messages.success(request, f"Aula experimental registrada com sucesso no perÃƒÆ’Ã‚Â­odo {curso.nome}!")
            return redirect(f"/nucleos/{nucleo.id}/alunos/?curso={curso.id}")
    else:
        form = AlunoExperimentalForm()
        
    return render(request, 'experimental_form.html', {'form': form, 'nucleo': nucleo, 'curso': curso})


# --- GESTAO DE SOLICITACOES DE ACESSO ---
def gerenciar_solicitacoes(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    # Apenas admin pode acessar
    if not request.session.get('usuario_is_admin'):
        messages.error(request, "Acesso negado. Apenas administradores podem gerenciar solicitaÃƒÆ’Ã‚Â§ÃƒÆ’Ã‚Âµes.")
        return redirect('dashboard')
        
    solicitacoes = SolicitacaoAcesso.objects.all().order_by('-data_solicitacao')
    return render(request, 'gerenciar_solicitacoes.html', {'solicitacoes': solicitacoes})

def aprovar_solicitacao(request, solicitacao_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    solicitacao = get_object_or_404(SolicitacaoAcesso, id=solicitacao_id)
    
    if request.method == 'POST':
        # Cria o usuario na tabela oficial
        novo_usuario = Usuario(
            nome_completo=solicitacao.nome_completo,
            login=solicitacao.login,
            senha_hash=solicitacao.senha_hash, # Ja esta criptografada
            email=solicitacao.email,
            telefone=solicitacao.telefone,
            is_admin=False # Por padrao nao e admin
        )
        novo_usuario.save()
        
        # Apaga a solicitacao para nao acumular lixo
        solicitacao.delete()
        
        messages.success(request, f"UsuÃƒÆ’Ã‚Â¡rio {novo_usuario.nome_completo} aprovado com sucesso!")
        return redirect('gerenciar_solicitacoes')
        
    return render(request, 'confirmar_aprovacao.html', {'solicitacao': solicitacao})

def recusar_solicitacao(request, solicitacao_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    solicitacao = get_object_or_404(SolicitacaoAcesso, id=solicitacao_id)
    
    if request.method == 'POST':
        nome = solicitacao.nome_completo
        solicitacao.delete()
        messages.warning(request, f"SolicitaÃƒÆ’Ã‚Â§ÃƒÆ’Ã‚Â£o de {nome} recusada e removida.")
        return redirect('gerenciar_solicitacoes')
        
    return render(request, 'confirmar_recusa.html', {'solicitacao': solicitacao})


# --- ADMINISTRACAO DE USUARIOS ---
def gerenciar_usuarios(request):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    usuarios = Usuario.objects.all().order_by('nome_completo')
    return render(request, 'gerenciar_usuarios.html', {'usuarios': usuarios})

def resetar_senha(request, usuario_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    if request.method == 'POST':
        nova_senha = request.POST.get('nova_senha')
        if len(nova_senha) < 6 or len(nova_senha) > 16:
            messages.error(request, "A senha deve ter entre 6 e 16 caracteres.")
        else:
            usuario.set_senha(nova_senha)
            usuario.save()
            messages.success(request, f"Senha do usuÃƒÆ’Ã‚Â¡rio {usuario.nome_completo} redefinida com sucesso!")
            return redirect('gerenciar_usuarios')
            
    return render(request, 'resetar_senha.html', {'usuario': usuario})

def alternar_admin(request, usuario_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    # Nao permite que o admin logado remova seu proprio privilegio
    if usuario.id == request.session.get('usuario_id'):
        messages.error(request, "VocÃƒÆ’Ã‚Âª nÃƒÆ’Ã‚Â£o pode remover seu prÃƒÆ’Ã‚Â³prio status de administrador.")
        return redirect('gerenciar_usuarios')
        
    usuario.is_admin = not usuario.is_admin
    usuario.save()
    
    status = "promovido a" if usuario.is_admin else "rebaixado de"
    messages.success(request, f"UsuÃƒÆ’Ã‚Â¡rio {usuario.nome_completo} {status} Administrador.")
    return redirect('gerenciar_usuarios')

def excluir_usuario(request, usuario_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    if usuario.id == request.session.get('usuario_id'):
        messages.error(request, "VocÃƒÆ’Ã‚Âª nÃƒÆ’Ã‚Â£o pode excluir sua prÃƒÆ’Ã‚Â³pria conta.")
        return redirect('gerenciar_usuarios')
        
    if request.method == 'POST':
        nome = usuario.nome_completo
        usuario.delete()
        messages.warning(request, f"UsuÃƒÆ’Ã‚Â¡rio {nome} excluÃƒÆ’Ã‚Â­do do sistema.")
        return redirect('gerenciar_usuarios')
        
    return render(request, 'confirmar_exclusao_usuario.html', {'usuario': usuario})


# --- EDICAO DE USUARIO ---
class EditarUsuarioForm(forms.ModelForm):
    nome_completo = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    login = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    email = forms.EmailField(max_length=100, required=True, widget=forms.EmailInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    telefone = forms.CharField(max_length=15, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))

    class Meta:
        model = Usuario
        fields = ['nome_completo', 'login', 'email', 'telefone']

    def clean_login(self):
        login = self.cleaned_data.get('login', '').lower()
        # Verifica se o login ja existe em outro usuario
        if Usuario.objects.filter(login=login).exclude(id=self.instance.id).exists():
            raise forms.ValidationError("Este login ja esta em uso por outro usuario.")
        return login

    def clean_email(self):
        email = self.cleaned_data.get('email', '').lower()
        if Usuario.objects.filter(email=email).exclude(id=self.instance.id).exists():
            raise forms.ValidationError("Este e-mail ja esta cadastrado para outro usuario.")
        return email

def editar_usuario(request, usuario_id):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    if request.method == 'POST':
        form = EditarUsuarioForm(request.POST, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, f"Dados do usuario {usuario.nome_completo} atualizados com sucesso!")
            return redirect('gerenciar_usuarios')
    else:
        form = EditarUsuarioForm(instance=usuario)
        
    return render(request, 'editar_usuario.html', {'form': form, 'usuario': usuario})




from presentia.courses.models import Turma

# --- ALUNOS DA TURMA ---
def alunos_turma(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    turma = get_object_or_404(Turma, id=turma_id)
    
    # Pega o filtro da URL
    status_filtro = request.GET.get('status', 'todos')
    
    # Busca TODAS as matriculas da turma (sem filtro de ativo aqui)
    matriculas = Matricula.objects.filter(turma=turma).select_related('aluno').order_by('aluno__nome')
    
    # Aplica o filtro de status
    if status_filtro == 'ativos':
        matriculas = matriculas.filter(ativo=True)
    elif status_filtro == 'desligados':
        matriculas = matriculas.filter(ativo=False)
    
    # Busca os experimentais
    experimentais = AlunoExperimental.objects.filter(nucleo=turma.nucleo, curso=turma.curso).order_by('-data_visita')
    
    return render(request, 'alunos_turma.html', {
        'turma': turma,
        'matriculas': matriculas,
        'experimentais': experimentais,
        'status_filtro': status_filtro
    })


def novo_aluno_turma(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    turma = get_object_or_404(Turma, id=turma_id)
    
    if request.method == 'POST':
        form = AlunoForm(request.POST)
        if form.is_valid():
            aluno = form.save()
            Matricula.objects.create(aluno=aluno, nucleo=turma.nucleo, curso=turma.curso, turma=turma)
            messages.success(request, f"Aluno matriculado com sucesso na turma {turma.nome}!")
            return redirect('alunos_turma', turma_id=turma.id)
    else:
        form = AlunoForm()
        
    return render(request, 'aluno_form.html', {'form': form, 'nucleo': turma.nucleo, 'curso': turma.curso, 'turma': turma})

import datetime
from django import forms

class CadastrarAlunoExperimentalForm(forms.ModelForm):
    class Meta:
        model = AlunoExperimental
        fields = ['nome_completo', 'celular', 'data_visita']
        widgets = {
            'nome_completo': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg uppercase', 'placeholder': 'NOME COMPLETO'}),
            'celular': forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'placeholder': '11999999999', 'maxlength': '11'}),
            'data_visita': forms.DateInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg', 'type': 'date'}, format='%Y-%m-%d'),
        }

    def clean_nome_completo(self):
        nome = self.cleaned_data.get('nome_completo')
        if nome: return nome.upper()
        return nome

    def clean_celular(self):
        celular = self.cleaned_data.get('celular')
        if celular:
            celular = ''.join(filter(str.isdigit, celular))
            if len(celular) != 11:
                raise forms.ValidationError("O celular deve ter exatamente 11 dígitos (DDD + número).")
        return celular

def novo_aluno_experimental_turma(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    turma = get_object_or_404(Turma, id=turma_id)
    origem = request.GET.get('origem') or request.POST.get('origem')
    data_str = request.GET.get('data') or request.POST.get('data')
    
    if request.method == 'POST':
        form = CadastrarAlunoExperimentalForm(request.POST)
        if form.is_valid():
            aluno = form.save(commit=False)
            aluno.nucleo = turma.nucleo
            aluno.curso = turma.curso
            aluno.save()
            messages.success(request, f"Aula experimental registrada com sucesso na turma {turma.nome}!")
            
            if origem == 'frequencia':
                data_hoje = data_str if data_str else datetime.date.today().strftime('%Y-%m-%d')
                return redirect(f"/turmas/{turma.id}/frequencia/?data={data_hoje}")
                
            return redirect('alunos_turma', turma_id=turma.id)
    else:
        # Preenche a data inicial com a data que veio da tela de frequência
        initial_data = {}
        if data_str:
            try:
                initial_data['data_visita'] = datetime.datetime.strptime(data_str, '%Y-%m-%d').date()
            except ValueError:
                pass
                
        form = CadastrarAlunoExperimentalForm(initial=initial_data)
        
    return render(request, 'experimental_form.html', {
        'form': form, 
        'nucleo': turma.nucleo, 
        'curso': turma.curso, 
        'turma': turma, 
        'origem': origem, 
        'data_str': data_str
    })
def alternar_status_aluno(request, matricula_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    matricula = get_object_or_404(Matricula, id=matricula_id)
    
    if request.method == 'POST':
        # Inverte o status
        novo_status = not matricula.ativo
        matricula.ativo = novo_status
        
        # Se estiver sendo REATIVADO, garante que o status de pagamento seja resetado
        # para que ele volte a integrar a planilha regular (Em dia por padrao)
        if novo_status == True:
            matricula.status_pagamento = 'Em dia'
            
        matricula.save(update_fields=['ativo', 'status_pagamento'])
        
        status_texto = "ativado" if novo_status else "desligado"
        messages.success(request, f"Aluno {matricula.aluno.nome} {status_texto} com sucesso!")
        
        if matricula.turma:
            return redirect('alunos_turma', turma_id=matricula.turma.id)
        return redirect('dashboard')
        
    return render(request, 'confirmar_status_aluno.html', {'matricula': matricula})


def frequencia_turma(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    turma = get_object_or_404(Turma, id=turma_id)
    data_str = request.GET.get('data')
    
    from datetime import datetime
    if not data_str:
        data_str = datetime.today().strftime('%Y-%m-%d')
        
    try:
        data_aula = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        data_aula = datetime.today().date()
        data_str = data_aula.strftime('%Y-%m-%d')

    from presentia.attendance.models import Aula as AulaModel, Frequencia as FreqModel
    
    # 1. Busca ou cria a Aula
    aula = AulaModel.objects.filter(nucleo=turma.nucleo, turma=turma, data=data_aula).first()
    if not aula:
        aula = AulaModel.objects.create(nucleo=turma.nucleo, turma=turma, data=data_aula, topico='Aula Regular', curso=turma.curso)
    
    # 2. Busca as frequencias existentes
    frequencias = FreqModel.objects.filter(aula=aula).select_related('matricula__aluno').order_by('matricula__aluno__nome')
    
    # 3. Se nao existirem, cria para os alunos ativos
    if not frequencias.exists():
        matriculas_ativas = Matricula.objects.filter(turma=turma, ativo=True).order_by('aluno__nome')
        novas_frequencias = [
            FreqModel(aula=aula, matricula=mat, status=FreqModel.Status.AUSENTE) 
            for mat in matriculas_ativas
        ]
        FreqModel.objects.bulk_create(novas_frequencias)
        frequencias = FreqModel.objects.filter(aula=aula).select_related('matricula__aluno').order_by('matricula__aluno__nome')

    # 4. Processa o POST
    if request.method == 'POST':
        for freq in frequencias:
            novo_status = request.POST.get(f'status_{freq.id}')
            if novo_status in [FreqModel.Status.PRESENTE, FreqModel.Status.AUSENTE, FreqModel.Status.JUSTIFICADA]:
                freq.status = novo_status
                freq.save()
        messages.success(request, "Chamada salva com sucesso!")
        return redirect(f"{request.path}?data={data_str}")

    # 5. Calcula % Frequencia (Presencas / Total de Aulas Lancadas)
    total_aulas_turma = AulaModel.objects.filter(turma=turma).count()
    
    for freq in frequencias:
        if total_aulas_turma > 0:
            presencas_aluno = FreqModel.objects.filter(
                matricula=freq.matricula, 
                status=FreqModel.Status.PRESENTE
            ).count()
            freq.percentual_frequencia = int((presencas_aluno / total_aulas_turma) * 100)
        else:
            freq.percentual_frequencia = 0

    # 6. Contadores
    total_alunos = frequencias.count()
    total_presentes = frequencias.filter(status=FreqModel.Status.PRESENTE).count()
    total_ausentes = frequencias.filter(status=FreqModel.Status.AUSENTE).count()
    total_justificadas = frequencias.filter(status=FreqModel.Status.JUSTIFICADA).count()

    # 7. Busca alunos experimentais
    experimentais = AlunoExperimental.objects.filter(nucleo=turma.nucleo, curso=turma.curso, data_visita__date=data_aula).order_by('nome_completo')
    
    # 8. Datas com frequencia para o calendario
    datas_com_frequencia = AulaModel.objects.filter(turma=turma).values_list('data', flat=True)
    datas_iso = [d.strftime('%Y-%m-%d') for d in datas_com_frequencia]
    
    return render(request, 'frequencia_turma.html', {
        'turma': turma,
        'frequencias': frequencias,
        'experimentais': experimentais,
        'data_str': data_str,
        'datas_com_frequencia': datas_iso,
        'total_alunos': total_alunos,
        'total_presentes': total_presentes,
        'total_ausentes': total_ausentes,
        'total_justificadas': total_justificadas,
    })


def copiar_alunos_turma(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    turma_destino = get_object_or_404(Turma, id=turma_id)
    turmas_origem = Turma.objects.filter(nucleo=turma_destino.nucleo).exclude(id=turma_destino.id).order_by('-data_inicio')
    
    turma_origem_id = request.GET.get('origem')
    alunos_origem = []
    
    if turma_origem_id:
        alunos_origem = Matricula.objects.filter(turma_id=turma_origem_id, ativo=True).select_related('aluno').order_by('aluno__nome')
        
    return render(request, 'copiar_alunos.html', {
        'turma_destino': turma_destino,
        'turmas_origem': turmas_origem,
        'turma_origem_id': turma_origem_id,
        'alunos_origem': alunos_origem
    })

def processar_copia_alunos(request, turma_id):
    if not request.session.get('usuario_id'):
        return redirect('login')
        
    if request.method == 'POST':
        turma_destino = get_object_or_404(Turma, id=turma_id)
        alunos_selecionados = request.POST.getlist('alunos_selecionados')
        
        matriculas_criadas = 0
        for aluno_id in alunos_selecionados:
            if not Matricula.objects.filter(aluno_id=aluno_id, turma=turma_destino).exists():
                Matricula.objects.create(
                    aluno_id=aluno_id,
                    nucleo=turma_destino.nucleo,
                    curso=turma_destino.curso,
                    turma=turma_destino,
                    ativo=True
                )
                matriculas_criadas += 1
                
        messages.success(request, f"{matriculas_criadas} alunos copiados com sucesso!")
        return redirect('alunos_turma', turma_id=turma_destino.id)
        
    return redirect('alunos_turma', turma_id=turma_id)


def selecionar_turma_chamada(request):
    if not request.session.get('usuario_id'):
        return redirect('login')
    
    from presentia.courses.models import Turma
    
    # Busca todas as turmas
    turmas = Turma.objects.all().select_related('nucleo', 'curso').order_by('-data_inicio')
    
    return render(request, 'selecionar_turma_chamada.html', {'turmas': turmas})


# --- NOVO USUARIO ---
class NovoUsuarioForm(forms.ModelForm):
    nome_completo = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    login = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    senha = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}), min_length=6, max_length=16, required=True, label="Senha (6 a 16 caracteres)")
    email = forms.EmailField(max_length=100, required=True, widget=forms.EmailInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    telefone = forms.CharField(max_length=15, required=True, widget=forms.TextInput(attrs={'class': 'w-full px-4 py-2 border rounded-lg focus:ring-blue-500'}))
    is_admin = forms.BooleanField(required=False, label="ÃƒÆ’Ã¢â‚¬Â° Administrador?", widget=forms.CheckboxInput(attrs={'class': 'w-5 h-5 text-blue-600 rounded'}))

    class Meta:
        model = Usuario
        fields = ['nome_completo', 'login', 'email', 'telefone']

    def clean_login(self):
        login = self.cleaned_data.get('login')
        if login:
            login = login.lower()
            if Usuario.objects.filter(login=login).exists():
                raise forms.ValidationError("Este login jÃƒÆ’Ã‚Â¡ estÃƒÆ’Ã‚Â¡ em uso.")
        return login

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            email = email.lower()
            if Usuario.objects.filter(email=email).exists():
                raise forms.ValidationError("Este e-mail jÃƒÆ’Ã‚Â¡ estÃƒÆ’Ã‚Â¡ cadastrado.")
        return email

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.senha_hash = make_password(self.cleaned_data['senha'])
        usuario.is_admin = self.cleaned_data.get('is_admin', False)
        if commit:
            usuario.save()
        return usuario

def novo_usuario(request):
    if not request.session.get('usuario_id') or not request.session.get('usuario_is_admin'):
        return redirect('login')
        
    if request.method == 'POST':
        form = NovoUsuarioForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "UsuÃƒÆ’Ã‚Â¡rio cadastrado com sucesso!")
            return redirect('gerenciar_usuarios')
    else:
        form = NovoUsuarioForm()
        
    return render(request, 'novo_usuario.html', {'form': form})
