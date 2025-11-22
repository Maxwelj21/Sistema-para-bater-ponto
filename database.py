import sqlite3
import bcrypt
# Importa a classe datetime do módulo datetime
from datetime import datetime 

DB_NAME = 'banco_de_dados.db'

# --- Configuração de Hash para Teste ---

# Senhas em texto puro para os usuários de teste
SENHA_FUNCIONARIO = "123456"
SENHA_RH = "rh123"
SENHA_ENCARREGADO = "enc456"

def gerar_hash(senha):
    """Gera um hash bcrypt de uma senha em texto puro."""
    senha_bytes = senha.encode('utf-8')
    # Gera o salt e hasheia
    salt = bcrypt.gensalt()
    hashed_senha = bcrypt.hashpw(senha_bytes, salt)
    # Retorna o hash como uma string decodificada
    return hashed_senha.decode('utf-8')

# Gerando os hashes para inserção
hash_funcionario = gerar_hash(SENHA_FUNCIONARIO)
hash_rh = gerar_hash(SENHA_RH)
hash_encarregado = gerar_hash(SENHA_ENCARREGADO)

# --- Funções de Conexão e Inicialização ---

def get_db():
    """
    Cria e retorna uma nova conexão com o banco de dados.
    Configura row_factory para sqlite3.Row para acessar colunas por nome.
    """
    conn = sqlite3.connect(DB_NAME)
    # Configura para retornar linhas como dicionários (acesso por nome da coluna)
    conn.row_factory = sqlite3.Row 
    return conn

def criar_tabelas():
    """Cria as tabelas e insere dados de teste se o BD estiver vazio."""
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Tabela de Funcionários
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS funcionarios (
            id INTEGER PRIMARY KEY,
            cadastro TEXT UNIQUE NOT NULL, -- Usado como login
            nome TEXT NOT NULL,
            senha_hash TEXT NOT NULL,
            nivel_acesso TEXT NOT NULL, -- 'Funcionario', 'Encarregado', 'RH'
            setor TEXT NOT NULL,
            data_cadastro TEXT NOT NULL
        );
    """)

    # 2. Tabela de Registros de Ponto
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pontos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            funcionario_id INTEGER NOT NULL,
            data TEXT NOT NULL, -- Data e hora do registro (YYYY-MM-DD HH:MM:SS)
            ponto1 TEXT, -- Entrada
            ponto2 TEXT, -- Saída Almoço
            ponto3 TEXT, -- Retorno
            ponto4 TEXT, -- Saída
            abono TEXT, -- Campo para justificativas ou abonos
            FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE,
            UNIQUE (funcionario_id, data)
        );
    """)

    # --- INSERÇÃO DOS DADOS DE TESTE (USANDO HASHES) ---

    # Limpa os dados antigos antes de inserir novos
    cursor.execute("DELETE FROM pontos")
    cursor.execute("DELETE FROM funcionarios")
    
    # Insere os usuários COM AS SENHAS HASHEADAS
    usuarios_teste = [
        # (id, cadastro, nome, nivel_acesso, setor, senha_hash)
        (1, '1001', 'João Silva', 'Funcionario', 'Produção', hash_funcionario),
        (2, '2002', 'Maria Souza', 'Encarregado', 'Produção', hash_encarregado),
        (3, '3003', 'Pedro Alves', 'Funcionario', 'Vendas', hash_funcionario),
        (4, '9009', 'Ana RH', 'RH', 'RH', hash_rh),
    ]

    for user in usuarios_teste:
        # A data_cadastro será a data de hoje
        data_cadastro = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("""
            INSERT INTO funcionarios (id, cadastro, nome, nivel_acesso, setor, senha_hash, data_cadastro) 
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (*user, data_cadastro))
        
    conn.commit()
    conn.close()