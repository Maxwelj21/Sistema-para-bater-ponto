from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, logout_user, current_user, login_required
from datetime import datetime
from flask import render_template, Blueprint
from models import Usuario, ControleDeAcessoProxy # Importa a classe Usuario e o Proxy
from database import criar_tabelas # Importa a função para criar o BD
# Importa os serviços (incluindo o que busca o status do dia)
from services import (
    UsuarioService, registrar_proximo_ponto, 
    buscar_historico, buscar_todos_registros, 
    buscar_pontos_de_hoje, adicionar_funcionario, 
    remover_funcionario
)


# --- Configuração Inicial ---

app = Flask(__name__)
app.secret_key = 'uma_chave_super_secreta_e_unica' # Chave secreta para sessões
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Rota para onde o usuário será redirecionado se não logado
login_manager.login_message = "Por favor, faça login para acessar esta página."
login_manager.login_message_category = "warning"

# Cria as tabelas do BD no início da aplicação (garante que está pronto)
criar_tabelas() 

# Inicializa o serviço que será usado para a busca
usuario_service = UsuarioService()

# --- Configuração do Flask-Login ---

@login_manager.user_loader
def load_user(user_id):
    """
    Função necessária para o Flask-Login. 
    Busca o usuário pelo ID da sessão (que é a matrícula).
    """
    if user_id is None:
        return None
    user_data = usuario_service.get_usuario_by_matricula(user_id)
    if user_data:
        # Retorna uma instância de Usuario
        return Usuario(
            id=user_data['id'],
            matricula=user_data['matricula'],
            nome=user_data['nome'],
            perfil=user_data['perfil'],
            setor=user_data['setor'],
            senha_hash=user_data['senha_hash']
        )
    return None

# --- ROTAS DE AUTENTICAÇÃO ---

@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        # Se já estiver logado, redireciona para o dashboard correto
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        matricula = request.form.get('matricula')
        senha = request.form.get('senha')
        
        # Tenta autenticar
        user = Usuario.login(matricula, senha)
        
        if user:
            login_user(user) # Inicia a sessão
            flash(f"Bem-vindo(a), {user.nome}!", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash("Matrícula ou senha inválidas.", 'error')
            
    # GET: Exibe a tela de login
    return render_template('tela_login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Sessão encerrada com sucesso.", 'info')
    return redirect(url_for('login'))

# --- ROTA DE REDIRECIONAMENTO GERAL ---

@app.route('/dashboard')
@login_required
def dashboard():
    """ 
    Redireciona o usuário para o dashboard apropriado 
    com base no seu perfil (nivel_acesso).
    """
    user = current_user
    if user.perfil == 'RH':
        return redirect(url_for('dashboard_rh'))
    elif user.perfil == 'Encarregado':
        return redirect(url_for('dashboard_encarregado'))
    else: # Funcionario (e qualquer outro caso)
        return redirect(url_for('tela_funcionario'))

# --- ROTAS DE DASHBOARD E FUNCIONALIDADES ---

# Rota para o Dashboard de RH
@app.route('/dashboard_rh')
@login_required
def dashboard_rh():
    user = current_user
    
    # 1. Verificação de Acesso (Apenas RH)
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
    
    # Cria o proxy (RH vê todos)
    proxy = ControleDeAcessoProxy(
        user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash
    )
    
    # 2. Busca de Dados
    
    # CORRIGIDO: Busca a lista de funcionários (RH vê todos)
    funcionarios = proxy.get_funcionarios_do_setor() 
    
    # CORRIGIDO: Busca o status de ponto do dia para o RH (Todos os funcionários)
    status_dia = buscar_pontos_de_hoje(setor=None)
    
    # 3. Renderiza o template
    return render_template('RH.html', 
                           username=user.nome, 
                           funcionarios=funcionarios, 
                           status=status_dia,
                           user=user) # Passa o objeto user para checagens de perfil

# Rota para o Dashboard de Encarregado
@app.route('/dashboard_encarregado')
@login_required
def dashboard_encarregado():
    user = current_user
    
    if user.perfil != 'Encarregado':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
        
    proxy = ControleDeAcessoProxy(
        user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash
    )
    
    # Busca a lista de funcionários do setor do encarregado
    funcionarios = proxy.get_funcionarios_do_setor()
    
    # Busca o status de ponto do dia para o setor
    status_dia = buscar_pontos_de_hoje(setor=user.setor)
    
    return render_template('Encarregado.html', 
                           username=user.nome, 
                           setor=user.setor, 
                           funcionarios=funcionarios, 
                           status=status_dia)


# Rota para o Dashboard do Funcionário (Acesso compartilhado para todos, mas com visão individual)
@app.route('/tela_funcionario')
@login_required
def tela_funcionario():
    user = current_user
    
    # CORRIGIDO: Usa o ID do usuário para buscar os pontos de hoje
    pontos_de_hoje = buscar_pontos_de_hoje(funcionario_id=user.id) 
    
    return render_template('tela_funcionario.html', 
                           username=user.nome, 
                           user=user,
                           pontos=pontos_de_hoje)

@app.route('/bater_ponto', methods=['POST'])
@login_required
def bater_ponto():
    """ Rota para registrar o próximo ponto do funcionário logado. """
    user = current_user
    try:
        # Chama a função de serviço que registra o ponto
        pontos_status, mensagem = registrar_proximo_ponto(user.id)
        flash(mensagem, 'success')
    except Exception as e:
        flash(f"Erro ao registrar ponto: {e}", 'error')
        
    # Redireciona de volta para a tela do funcionário (que buscará o status atualizado)
    return redirect(url_for('tela_funcionario'))


# Rota para ver o histórico (Compartilhada: Funcionário, Encarregado, RH)
@app.route('/historico')
@login_required
def ver_historico():
    user = current_user
    
    # Cria o proxy para buscar o histórico de forma controlada
    proxy = ControleDeAcessoProxy(
        user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash
    )
    
    # Usa o proxy para obter o histórico (respeitando o perfil)
    historico = proxy.ver_historico()
    
    # O template a ser renderizado depende do perfil (RH e Encarregado usam o mesmo)
    if user.perfil == 'Funcionario':
        return render_template('Historico_Funcionario.html',
                               nome=user.nome, 
                               historico=historico)
    
    elif user.perfil in ['Encarregado', 'RH']:
        # CORRIGIDO: Usando o template mais completo (Encarregado_Funcionario.html)
        return render_template('Encarregado_Funcionario.html',
                               historico=historico,
                               perfil=user.perfil,
                               setor=user.setor)
                               
    return redirect(url_for('index'))


@app.route('/abonar_falta/<int:ponto_id>', methods=['POST'])
@login_required
def abonar_falta(ponto_id):
    user = current_user
    
    # 1. Verificação de Acesso (Apenas RH ou Encarregado)
    if user.perfil not in ['Encarregado', 'RH']:
        flash("Acesso não autorizado para abonar faltas.", 'error')
        return redirect(url_for('ver_historico'))
        
    # 2. Usa o Proxy para executar a ação com controle de acesso
    proxy = ControleDeAcessoProxy(
        user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash
    )
    
    try:
        mensagem, categoria = proxy.abonar_falta(ponto_id)
        flash(mensagem, categoria)
    except PermissionError as e:
        flash(str(e), 'error')
    except Exception as e:
        flash(f"Erro inesperado ao abonar falta: {e}", 'error')
        
    return redirect(url_for('ver_historico'))


# --- ROTA: GESTÃO DE FUNCIONÁRIOS (RH) ---

# Rota para a tela de Adicionar/Remover Funcionários (RH)
@app.route('/gestao_funcionarios', methods=['GET'])
@login_required
def adicionar_remover_funcionario():
    user = current_user
    
    # 1. Verificação de Acesso (Apenas RH)
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
    
    # Cria o proxy
    proxy = ControleDeAcessoProxy(user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash)
    
    # CORRIGIDO: Busca a lista de funcionários
    funcionarios = proxy.get_funcionarios_do_setor() 
    
    # Adicionando o 'user_id' na sessão para o template saber quem está logado (para não poder se remover)
    session['user_id'] = user.id
    
    return render_template('RH_adic_remov.html', 
                           funcionarios=funcionarios, 
                           username=user.nome)
    
# --- 1. Rota GET: Tela Principal de Gestão de Funcionários ---

@app.route('/gestao-funcionarios', methods=['GET'])
@login_required
def gestao_funcionarios():
    """
    Exibe a tela para Adicionar e Remover Funcionários. Endpoint chamado pelo botão do RH.
    """
    user = current_user
    
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
    
    # Cria o proxy para buscar a lista de todos os funcionários (RH vê todos)
    proxy = ControleDeAcessoProxy(user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash)
    
    # Busca a lista de todos os funcionários
    funcionarios = proxy.get_funcionarios_do_setor() 
    
    # Armazena o ID do usuário logado na sessão (necessário para o template evitar a auto-remoção)
    session['user_id'] = user.id
    
    return render_template('RH_adic_remov.html', 
                           funcionarios=funcionarios, 
                           username=user.nome, 
                           user=user)

# --- 2. Rota POST: Adicionar Novo Funcionário ---

@app.route('/adicionar-funcionario', methods=['POST'])
@login_required
def adicionar_novo_funcionario(): # Este nome corresponde ao url_for no RH_adic_remov.html
    user = current_user
    
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
    
    # Coleta os dados do formulário
    cadastro = request.form.get('cadastro')
    nome = request.form.get('nome')
    nivel_acesso = request.form.get('nivel_acesso')
    setor = request.form.get('setor')
    senha = request.form.get('senha')
    
    # Chama o serviço para adicionar (a lógica de hash da senha está em services.py)
    mensagem, categoria = adicionar_funcionario(cadastro, nome, nivel_acesso, setor, senha)
    
    flash(mensagem, categoria)
    # Redireciona de volta para a página de gestão
    return redirect(url_for('gestao_funcionarios'))

# --- 3. Rota POST: Remover Funcionário ---

@app.route('/remover-funcionario/<int:id>', methods=['POST'])
@login_required
def remover_funcionario_route(id): # Este nome corresponde ao url_for no RH_adic_remov.html
    user = current_user
    
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
        
    # Prevenção: Não permitir que o RH se remova
    if id == current_user.id:
        flash("Você não pode remover sua própria conta.", 'error')
        return redirect(url_for('gestao_funcionarios'))

    # Chama o serviço para remover
    mensagem, categoria = remover_funcionario(id)
    
    flash(mensagem, categoria)
    # Redireciona de volta para a página de gestão
    return redirect(url_for('gestao_funcionarios'))

# --- ROTA: GESTÃO DE DESCONTO SALARIAL (RH) ---

# Rota para a tela de Lançamento de Desconto (RH)
@app.route('/descontar_salario', methods=['GET', 'POST'])
@login_required
def descontar_salario():
    user = current_user
    
    # 1. Verificação de Acesso (Apenas RH)
    if user.perfil != 'RH':
        flash("Acesso não autorizado.", 'error')
        return redirect(url_for('index'))
    
    # Cria o proxy para acessar a lista de funcionários (RH vê todos)
    proxy = ControleDeAcessoProxy(user.matricula, user.nome, user.perfil, user.setor, user.id, user.senha_hash)
    
    # 2. GET: Exibe a tela do formulário de desconto
    if request.method == 'GET':
        # CORRIGIDO: Busca a lista de funcionários
        funcionarios = proxy.get_funcionarios_do_setor() 
        return render_template('RH_desconto.html', 
                                funcionarios=funcionarios, 
                                username=user.nome)
                                
    # 3. POST: Processa o envio do formulário (simulação)
    elif request.method == 'POST':
        matricula_desconto = request.form.get('matricula_desconto')
        valor_desconto = request.form.get('valor_desconto')
        motivo_desconto = request.form.get('motivo_desconto')
        
        # Lógica de simulação de processamento
        flash(f"SIMULAÇÃO: Desconto de R${valor_desconto} para o funcionário de matrícula {matricula_desconto} por motivo: {motivo_desconto} foi processado.", 'info')
        
        # Redireciona de volta para o Dashboard RH
        return redirect(url_for('dashboard_rh')) 

# --- INICIALIZAÇÃO CORRETA (Mantido como no original) ---

if __name__ == '__main__':
    app.run(debug=True)