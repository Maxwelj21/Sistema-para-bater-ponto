import sqlite3
from datetime import datetime, date
# Importa a função de conexão E A FUNÇÃO DE HASH de database.py
from database import get_db as criar_conexao, gerar_hash 

# --- SERVIÇO DE USUÁRIOS ---

class UsuarioService:
    """
    Classe de serviço responsável por buscar dados de Usuários no banco de dados.
    """
    def __init__(self):
        pass

    def get_usuario_by_matricula(self, matricula):
        """
        Busca um usuário no BD pela matrícula para o login ou carregamento da sessão.
        Retorna um dicionário com os dados do funcionário ou None.
        """
        db = criar_conexao()
        
        # Assumindo que o get_db() já configura o row_factory para sqlite3.Row
        funcionario_data = db.execute('''
            SELECT id, cadastro, nome, senha_hash, nivel_acesso, setor FROM funcionarios 
            WHERE cadastro = ?
        ''', (matricula,)).fetchone()
        
        db.close()
        
        if funcionario_data:
            data = dict(funcionario_data)
            return {
                'id': data['id'],
                'matricula': data['cadastro'],
                'nome': data['nome'],
                'senha_hash': data['senha_hash'],
                'perfil': data['nivel_acesso'],
                'setor': data['setor']
            }
        return None
        
    @staticmethod
    def get_funcionarios_by_setor(setor):
        """Busca todos os funcionários que pertencem a um setor específico. Se setor for None, busca todos."""
        db = criar_conexao()
        
        if setor is None:
            # RH ou visualização geral
            cursor = db.execute('''
                SELECT id, cadastro, nome, nivel_acesso, setor FROM funcionarios 
                ORDER BY setor, nome
            ''')
        else:
            # Encarregado ou filtro por setor
            cursor = db.execute('''
                SELECT id, cadastro, nome, nivel_acesso, setor FROM funcionarios 
                WHERE setor = ?
                ORDER BY nome
            ''', (setor,))
            
        funcionarios = [dict(row) for row in cursor.fetchall()]
        db.close()
        return funcionarios


# --- SERVIÇO DE PONTO ---

def registrar_proximo_ponto(funcionario_id, dry_run=False):
    """ 
    Registra o próximo ponto do funcionário na data atual. 
    Se dry_run=True, apenas retorna o status do dia sem registrar.
    Retorna o status atual [p1, p2, p3, p4].
    """
    db = criar_conexao()
    
    # 1. Tenta buscar o registro de ponto de hoje
    data_hoje = date.today().strftime('%Y-%m-%d')
    registro = db.execute('''
        SELECT id, ponto1, ponto2, ponto3, ponto4, abono FROM pontos 
        WHERE funcionario_id = ? AND date(data) = ?
    ''', (funcionario_id, data_hoje)).fetchone()
    
    # 2. Determina qual ponto deve ser batido (ou se já completou)
    ponto_a_bater = None
    
    if registro:
        registro = dict(registro)
        if registro['abono'] == 'FALTA ABONADA':
             db.close()
             return ["ABONADO", "ABONADO", "ABONADO", "ABONADO"], "info"
        
        if not registro['ponto1']:
            ponto_a_bater = 'ponto1'
            mensagem = "Ponto 1 (Entrada) registrado com sucesso!"
        elif not registro['ponto2']:
            ponto_a_bater = 'ponto2'
            mensagem = "Ponto 2 (Saída Almoço) registrado com sucesso!"
        elif not registro['ponto3']:
            ponto_a_bater = 'ponto3'
            mensagem = "Ponto 3 (Retorno Almoço) registrado com sucesso!"
        elif not registro['ponto4']:
            ponto_a_bater = 'ponto4'
            mensagem = "Ponto 4 (Saída) registrado com sucesso!"
        else:
            # Já completou os 4 pontos
            db.close()
            return [registro['ponto1'], registro['ponto2'], registro['ponto3'], registro['ponto4']], "info"
            
        
        pontos_status = [registro['ponto1'], registro['ponto2'], registro['ponto3'], registro['ponto4']]
        
    else:
        # Novo dia, novo registro
        ponto_a_bater = 'ponto1'
        mensagem = "Ponto 1 (Entrada) registrado com sucesso!"
        pontos_status = [None, None, None, None]
    
    
    if dry_run:
        # Apenas retorna o status do dia atual
        db.close()
        return pontos_status 

    # 3. Executa o registro
    hora_atual = datetime.now().strftime('%H:%M')
    
    if registro:
        # Atualiza o registro existente
        db.execute(
            f"UPDATE pontos SET {ponto_a_bater} = ? WHERE id = ?", 
            (hora_atual, registro['id'])
        )
        
        # Atualiza o status de retorno para refletir o novo ponto
        index_ponto = int(ponto_a_bater.replace('ponto', '')) - 1
        pontos_status[index_ponto] = hora_atual
        
    else:
        # Primeiro registro do dia, insere novo
        data_completa = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        db.execute(f"""
            INSERT INTO pontos (funcionario_id, data, {ponto_a_bater}) 
            VALUES (?, ?, ?)
        """, (funcionario_id, data_completa, hora_atual))
        
        # Atualiza o status de retorno
        pontos_status[0] = hora_atual

    db.commit()
    db.close()
    
    # Retorna o status atual e a mensagem
    return pontos_status, mensagem


def buscar_pontos_de_hoje(funcionario_id=None, setor=None):
    """
    Busca o status dos pontos de hoje.
    - Se funcionario_id, retorna a lista de 4 pontos (p1, p2, p3, p4) para o funcionário.
    - Se nenhum argumento (ou setor=None), retorna o status rápido de todos os funcionários.
    """
    db = criar_conexao()
    data_hoje = date.today().strftime('%Y-%m-%d')
    
    if funcionario_id:
        # Caso 1: Busca para um único funcionário
        registro = db.execute('''
            SELECT ponto1, ponto2, ponto3, ponto4, abono FROM pontos 
            WHERE funcionario_id = ? AND date(data) = ?
        ''', (funcionario_id, data_hoje)).fetchone()
        
        db.close()
        
        if registro:
            registro = dict(registro)
            if registro.get('abono') == 'FALTA ABONADA':
                return ['ABONADO', 'ABONADO', 'ABONADO', 'ABONADO']
            return [registro['ponto1'], registro['ponto2'], registro['ponto3'], registro['ponto4']]
        else:
            return [None, None, None, None]

    else:
        # Caso 2: Busca de Status Rápido (para RH/Encarregado)
        
        # 1. Busca todos os funcionários
        funcionarios = UsuarioService.get_funcionarios_by_setor(setor)
        total_funcionarios = len(funcionarios)
        
        if total_funcionarios == 0:
            db.close()
            return None # Retorna None se não houver dados para evitar erro no template
        
        # Mapeia funcionários por ID
        f_ids = [f['id'] for f in funcionarios]
        f_map = {f['id']: f for f in funcionarios}
        
        # 2. Busca os pontos de hoje para esses funcionários
        placeholders = ','.join('?' * len(f_ids))
        pontos_hoje_data = db.execute(f'''
            SELECT funcionario_id, ponto1, ponto2, ponto3, ponto4, abono FROM pontos 
            WHERE funcionario_id IN ({placeholders}) AND date(data) = ?
        ''', (*f_ids, data_hoje)).fetchall()
        
        db.close()
        
        # 3. Processamento para Status Rápido
        status = {
            'presentes': 0, # Bateu Ponto 1
            'ausentes': total_funcionarios, # Inicia com total
            'almoco': 0, # Bateu Ponto 2, mas não Ponto 3
            'total': total_funcionarios
        }
        
        pontos_do_dia = [dict(ponto) for ponto in pontos_hoje_data]
        
        for ponto in pontos_do_dia:
            f_id = ponto['funcionario_id']
            # Se o funcionário tem registro, ele não está ausente.
            status['ausentes'] -= 1
            
            if ponto['ponto1']:
                status['presentes'] += 1
            
            if ponto['ponto2'] and not ponto['ponto3']:
                status['almoco'] += 1
                
            # O restante que não está ausente/almoço está trabalhando (presente)
            
        return status


def buscar_historico(funcionario_id):
    """ Busca o histórico de ponto de um funcionário específico. """
    db = criar_conexao()
    cursor = db.execute('''
        SELECT id, date(data) as data, ponto1, ponto2, ponto3, ponto4, abono FROM pontos 
        WHERE funcionario_id = ? 
        ORDER BY data DESC
    ''', (funcionario_id,))
    
    historico = [dict(row) for row in cursor.fetchall()]
    db.close()
    return historico


def buscar_todos_registros():
    """ 
    Busca todos os registros de ponto do sistema para a gestão (RH/Encarregado).
    Retorna dados enriquecidos com nome e setor.
    """
    db = criar_conexao()
    cursor = db.execute('''
        SELECT 
            p.id, 
            p.data, 
            p.ponto1, 
            p.ponto2, 
            p.ponto3, 
            p.ponto4, 
            p.abono,
            f.cadastro, 
            f.nome, 
            f.setor
        FROM pontos p
        JOIN funcionarios f ON p.funcionario_id = f.id
        ORDER BY p.data DESC
    ''')
    
    # O resultado é uma lista de dicionários com todos os dados
    todos_registros = [dict(row) for row in cursor.fetchall()]
    db.close()
    return todos_registros


def abonar_registro_ponto(ponto_id, setor_usuario, perfil_usuario):
    """
    Abona uma falta (ponto1 nulo) para um registro específico, 
    verificando se o usuário tem permissão (setor ou RH).
    """
    db = criar_conexao()
    
    # 1. Busca o registro para verificação
    registro = db.execute('''
        SELECT p.ponto1, f.setor, f.nome 
        FROM pontos p 
        JOIN funcionarios f ON p.funcionario_id = f.id
        WHERE p.id = ?
    ''', (ponto_id,)).fetchone()
    
    if not registro:
        db.close()
        return "Erro: Registro de ponto não encontrado.", 'error'
        
    registro = dict(registro)
    
    # 2. Verifica a permissão (Encarregado só pode abonar o seu setor)
    if perfil_usuario == 'Encarregado' and registro['setor'] != setor_usuario:
        db.close()
        return "Erro: Você só pode abonar faltas de funcionários do seu setor.", 'error'
        
    # 3. Verifica se já não foi batido ou abonado
    if registro['ponto1'] is not None:
        db.close()
        return f"Erro: O funcionário {registro['nome']} já bateu o Ponto 1 nesta data. Não é uma falta.", 'error'
    
    # 4. Abona
    try:
        db.execute("UPDATE pontos SET abono = 'FALTA ABONADA' WHERE id = ?", (ponto_id,))
        db.commit()
        return f"Falta do funcionário {registro['nome']} abonada com sucesso.", 'success'
    except Exception as e:
        db.close()
        return f"Erro ao abonar falta: {e}", 'error'
    finally:
        db.close()


def adicionar_funcionario(cadastro, nome, nivel_acesso, setor, senha_texto_puro): 
    """ Adiciona um novo funcionário. """
    db = criar_conexao()
    
    try:
        # GERA O HASH DA SENHA antes de salvar no banco
        senha_hash = gerar_hash(senha_texto_puro)
        
        # Gera o próximo ID (Simulação)
        cursor = db.execute("SELECT MAX(id) FROM funcionarios")
        max_id = cursor.fetchone()[0]
        new_id = (max_id or 0) + 1
        
        data_cadastro = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        db.execute("""
            INSERT INTO funcionarios (id, cadastro, nome, nivel_acesso, setor, senha_hash, data_cadastro) 
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (new_id, cadastro, nome, nivel_acesso, setor, senha_hash, data_cadastro))
        
        db.commit()
        return f"Funcionário {nome} ({cadastro}) adicionado com sucesso!", 'success'
    
    except sqlite3.IntegrityError:
        return f"Erro: O cadastro {cadastro} já existe.", 'error'
    
    except Exception as e:
        return f"Erro ao adicionar funcionário: {e}", 'error'
        
    finally:
        db.close()


def remover_funcionario(funcionario_id):
    """ Remove um funcionário e todos os seus registros de ponto. """
    db = criar_conexao()
    
    try:
        # Inicia a transação
        db.execute("BEGIN TRANSACTION")
        
        # 1. Remove os registros de ponto
        db.execute("DELETE FROM pontos WHERE funcionario_id = ?", (funcionario_id,))
        
        # 2. Remove o funcionário
        cursor = db.execute("DELETE FROM funcionarios WHERE id = ?", (funcionario_id,))
        
        if cursor.rowcount == 0:
            db.execute("ROLLBACK")
            return "Erro: Funcionário não encontrado.", 'error'
            
        db.execute("COMMIT")
        return "Funcionário e todos os seus registros removidos com sucesso.\n(Será necessário reiniciar o servidor para que o Flask-Login limpe o cache do usuário removido, se ele estiver ativo)", 'success'
        
    except Exception as e:
        db.execute("ROLLBACK")
        return f"Erro ao remover funcionário: {e}", 'error'
    finally:
        db.close()