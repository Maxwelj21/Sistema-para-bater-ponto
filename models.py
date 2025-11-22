import bcrypt
from flask_login import UserMixin
import sys # Adicionado para logging

# NOTA CRÍTICA: Removendo o 'from services import UsuarioService' do topo
# para resolver a dependência circular. Agora, UsuarioService é importado
# DENTRO do método Usuario.login().

# --- Classe Base: Usuario ---

class Usuario(UserMixin):
    """
    Representa o usuário no sistema, herda de UserMixin para o Flask-Login.
    Os dados do BD (tabela 'funcionarios') são mapeados aqui.
    """
    def __init__(self, id, matricula, nome, perfil, setor, senha_hash):
        self.id = str(id) # ID interno do BD
        self.matricula = matricula # Usado como ID de sessão no Flask-Login (get_id())
        self.nome = nome
        self.perfil = perfil # Ex: 'RH', 'Encarregado', 'Funcionario'
        self.setor = setor
        # Garante que senha_hash é uma string, evitando problemas com bcrypt
        self.senha_hash = senha_hash if isinstance(senha_hash, str) else str(senha_hash)

    def get_id(self):
        """Retorna a matrícula como ID de sessão para o Flask-Login."""
        return self.matricula

    @classmethod
    def login(cls, matricula, senha):
        """
        Método de classe para autenticar o usuário.
        Busca o usuário no BD e verifica a senha.
        """
        # IMPORTAÇÃO LOCAL para que 'models.py' não precise de 'services.py' no momento da carga inicial.
        from services import UsuarioService
        
        # 1. Busca os dados do usuário pela matrícula
        usuario_data = UsuarioService().get_usuario_by_matricula(matricula)
        
        if usuario_data:
            # 2. Verifica a senha
            # Converte a senha em hash do banco para bytes
            hashed_senha_bytes = usuario_data['senha_hash'].encode('utf-8')
            # Converte a senha fornecida para bytes
            senha_fornecida_bytes = senha.encode('utf-8')
            
            # Compara
            if bcrypt.checkpw(senha_fornecida_bytes, hashed_senha_bytes):
                # Autenticação bem-sucedida, retorna a instância do Usuário
                return cls(
                    id=usuario_data['id'],
                    matricula=usuario_data['matricula'],
                    nome=usuario_data['nome'],
                    perfil=usuario_data['perfil'],
                    setor=usuario_data['setor'],
                    senha_hash=usuario_data['senha_hash']
                )
        
        # Se não encontrou ou a senha é inválida
        return None

# --- Padrão de Projeto: Proxy (Controle de Acesso) ---

class ControleDeAcessoProxy(Usuario):
    """ 
    Extende a classe Usuario para aplicar regras de acesso baseadas no perfil,
    delegando operações de persistência a funções de serviço.
    As funções de serviço são importadas LOCALMENTE nos métodos para 
    evitar a dependência circular na inicialização do Flask.
    """
    
    def __init__(self, matricula, nome, perfil, setor, id, senha_hash):
        # Chama o construtor da classe base (Usuario)
        super().__init__(id, matricula, nome, perfil, setor, senha_hash)
        
    def ver_historico(self):
        """
        Retorna o histórico de ponto do usuário (Funcionário) ou do setor/geral (Encarregado/RH).
        """
        # Importação local (necessária para evitar circularidade)
        from services import buscar_historico, buscar_todos_registros
        
        if self.perfil == 'Funcionario':
            # Funcionário vê apenas o seu histórico
            return buscar_historico(self.id)
        
        if self.perfil == 'RH':
            # RH vê o histórico de todos os funcionários
            # A função buscar_todos_registros() já traz os dados enriquecidos (id, cadastro, nome, setor)
            return buscar_todos_registros()
        
        if self.perfil == 'Encarregado':
            # Encarregado vê o histórico do seu setor
            todos_registros = buscar_todos_registros()
            # Filtra registros pelo setor do Encarregado
            registros_setor = [
                registro for registro in todos_registros
                if registro.get('setor') == self.setor
            ]
            return registros_setor
        
        return [] # Caso inesperado

    def abonar_falta(self, ponto_id):
        """ Delega o abono de falta para o serviço, garantindo o controle de setor. """
        # Importação local (necessária para evitar circularidade)
        from services import abonar_registro_ponto
        
        if self.perfil not in ['Encarregado', 'RH']:
            raise PermissionError("Apenas Encarregados ou RH podem abonar faltas.")
            
        # Passa o setor e o perfil para o serviço fazer a verificação de permissão e abono
        return abonar_registro_ponto(ponto_id, self.setor, self.perfil)

    def get_funcionarios_do_setor(self):
        """ Retorna uma lista de funcionários do setor do encarregado/RH (para exibição). """
        if self.perfil in ['RH', 'Encarregado']:
            # Importação local para evitar circularidade no topo do arquivo
            from services import UsuarioService 
            service = UsuarioService()
            # RH vê todos (setor=None), Encarregado vê o seu setor.
            setor_filtro = None if self.perfil == 'RH' else self.setor
            return service.get_funcionarios_by_setor(setor_filtro)
        return []