import os
import io
import re
import sqlite3
import datetime
import openpyxl
import unicodedata
from difflib import SequenceMatcher

def load_wb_safe(path):
    with open(path, 'rb') as f:
        data = f.read()
    return openpyxl.load_workbook(io.BytesIO(data), data_only=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)

def resolve_path(rel_name):
    p1 = os.path.join(BASE_DIR, rel_name)
    if os.path.exists(p1):
        return p1
    p2 = os.path.join(PARENT_DIR, rel_name)
    if os.path.exists(p2):
        return p2
    return p1

DB_PATH = os.path.join(BASE_DIR, 'sgp_database.db')
EXCEL_PATH = resolve_path('FUNCIONARIOS.xlsx')
FUNCAO_SALARIO_PATH = resolve_path('Funcao-Salario.xlsx')
DADOS_BANCARIOS_PATH = resolve_path('Dados_Bancarios_Colaboradores_Completo.xlsx')
TELEFONES_PATH = resolve_path('FUNCIONARIOS_TELEFONES.xlsx')
FOTOS_DIR = resolve_path('FOTOS CRACHAS')
ATESTADOS_DIR = resolve_path('ATESTADOS')

def clean_str(val):
    if val is None:
        return ''
    s = str(val).strip()
    return '' if s == 'None' else s

def clean_cpf(val):
    return re.sub(r'\D', '', clean_str(val))

def clean_text_norm(t):
    if not t:
        return ''
    n = unicodedata.normalize('NFKD', str(t)).encode('ASCII', 'ignore').decode('ASCII')
    n = re.sub(r'[^A-Z0-9 ]', ' ', n.upper())
    return re.sub(r'\s+', ' ', n).strip()

def clean_date(val):
    if not val:
        return ''
    if isinstance(val, (datetime.datetime, datetime.date)):
        return val.strftime('%Y-%m-%d')
    s = str(val).strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y', '%d/%m/%y'):
        try:
            return datetime.datetime.strptime(s, fmt).strftime('%Y-%m-%d')
        except ValueError:
            pass
    return s

def clean_number(val):
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace('R$', '').replace(' ', '')
    if not s:
        return 0.0
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return 0.0

def normalize_name(name):
    if not name:
        return ''
    name = name.upper().strip()
    name = re.sub(r'\s+', ' ', name)
    return name

def ensure_db(conn):
    """
    Garante que todas as tabelas e colunas existam SEM NUNCA apagar,
    dropar ou sobrescrever registros existentes (fotos, férias, holerites,
    atestados, horas extras, EPIs, senhas ou edições manuais).
    """
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS funcionarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        matricula TEXT,
        nome TEXT NOT NULL,
        cpf TEXT,
        rg TEXT,
        data_nascimento TEXT,
        cargo TEXT,
        admissao TEXT,
        demissao TEXT,
        status TEXT DEFAULT 'Ativo',
        valor_hora REAL DEFAULT 0,
        salario_funcao REAL DEFAULT 0,
        premio_assiduidade REAL DEFAULT 0,
        salario_bruto REAL DEFAULT 0,
        salario REAL DEFAULT 0,
        local_trabalho TEXT DEFAULT 'Geral',
        rua TEXT,
        numero TEXT,
        bairro TEXT,
        cidade TEXT,
        cep TEXT,
        telefone TEXT,
        banco TEXT,
        agencia TEXT,
        conta TEXT,
        pix TEXT,
        foto_path TEXT,
        observacoes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS atestados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        funcionario_id INTEGER NOT NULL,
        data_inicio TEXT NOT NULL,
        dias_afastamento INTEGER DEFAULT 1,
        data_retorno TEXT,
        medico_crm TEXT,
        cid TEXT,
        motivo TEXT,
        anexo_path TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS horas_extras (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        funcionario_id INTEGER NOT NULL,
        data TEXT NOT NULL,
        percentual TEXT DEFAULT '50%',
        quantidade_horas REAL NOT NULL,
        motivo TEXT,
        valor_calculado REAL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS epis (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        funcionario_id INTEGER NOT NULL,
        ca TEXT,
        quantidade INTEGER DEFAULT 1,
        descricao TEXT NOT NULL,
        data_entrega TEXT NOT NULL,
        data_devolucao TEXT,
        observacao TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS ferias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        funcionario_id INTEGER NOT NULL,
        periodo_aquisitivo_inicio TEXT,
        periodo_aquisitivo_fim TEXT,
        periodo_concessivo_fim TEXT,
        data_inicio TEXT NOT NULL,
        dias INTEGER NOT NULL DEFAULT 30,
        data_retorno TEXT,
        abono_pecuniario INTEGER DEFAULT 0,
        dias_abono INTEGER DEFAULT 0,
        adiantamento_13 INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Agendada',
        observacoes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contracheques (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        funcionario_id INTEGER NOT NULL,
        ano INTEGER NOT NULL,
        mes INTEGER NOT NULL,
        competencia TEXT NOT NULL,
        arquivo_path TEXT NOT NULL,
        nome_arquivo TEXT NOT NULL,
        tipo_arquivo TEXT DEFAULT 'application/pdf',
        tamanho_bytes INTEGER DEFAULT 0,
        valor_liquido REAL DEFAULT 0,
        observacoes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (funcionario_id) REFERENCES funcionarios(id) ON DELETE CASCADE
    );
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS usuarios_admin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT UNIQUE NOT NULL,
        nome TEXT NOT NULL,
        senha_hash TEXT NOT NULL,
        role TEXT DEFAULT 'admin',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    ''')

    # Garante colunas extras do Portal do Colaborador
    cursor.execute("PRAGMA table_info(funcionarios)")
    cols = [r[1] for r in cursor.fetchall()]
    if 'senha_hash' not in cols:
        cursor.execute("ALTER TABLE funcionarios ADD COLUMN senha_hash TEXT")
    if 'senha_alterada' not in cols:
        cursor.execute("ALTER TABLE funcionarios ADD COLUMN senha_alterada INTEGER DEFAULT 0")

    conn.commit()

def load_funcoes_salarios():
    roles_map = {}
    if not os.path.exists(FUNCAO_SALARIO_PATH):
        return roles_map
    try:
        wb = load_wb_safe(FUNCAO_SALARIO_PATH)
        try:
            ws = wb.active
            for r in range(3, ws.max_row + 1):
                cargo_raw = ws.cell(r, 1).value
                if not cargo_raw:
                    continue
                cargo_norm = clean_text_norm(cargo_raw)
                sal = clean_number(ws.cell(r, 2).value)
                prem = clean_number(ws.cell(r, 3).value)
                peric = clean_number(ws.cell(r, 4).value)
                insal = clean_number(ws.cell(r, 5).value)
                roles_map[cargo_norm] = {
                    'salario_funcao': sal,
                    'premio_assiduidade': prem,
                    'periculosidade': peric,
                    'insalubridade': insal
                }
        finally:
            wb.close()
    except Exception as e:
        print(f"Erro ao carregar Funcao-Salario: {e}")
    return roles_map

def get_photos_map():
    photos = {}
    if not os.path.exists(FOTOS_DIR):
        return photos
    for root, dirs, files in os.walk(FOTOS_DIR):
        for f in files:
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                base_name = os.path.splitext(f)[0].strip().upper()
                rel_path = os.path.relpath(os.path.join(root, f), BASE_DIR).replace('\\', '/')
                photos[base_name] = rel_path
    return photos

def find_best_photo(name, photos_map):
    norm_name = normalize_name(name)
    if norm_name in photos_map:
        return photos_map[norm_name]

    best_score = 0
    best_file = None
    for p_name, p_path in photos_map.items():
        score = SequenceMatcher(None, norm_name, p_name).ratio()
        if score > 0.82 and score > best_score:
            best_score = score
            best_file = p_path
    return best_file

def load_telefones():
    telefones_map = {}
    if not os.path.exists(TELEFONES_PATH):
        return telefones_map
    try:
        wb = load_wb_safe(TELEFONES_PATH)
        try:
            for sname in wb.sheetnames:
                ws = wb[sname]
                for row in ws.iter_rows(min_row=2, values_only=True):
                    if not row or not any(row):
                        continue
                    mat = clean_str(row[0])
                    nome = normalize_name(clean_str(row[1]))
                    tel = ''
                    for cell in row[2:]:
                        c_str = clean_str(cell)
                        if re.match(r'^\d{3}\.\d{3}\.\d{3}', c_str):
                            continue
                        if any(char.isdigit() for char in c_str) and len(c_str) >= 8:
                            tel = c_str
                            break
                    if tel:
                        if mat:
                            telefones_map['mat_' + mat] = tel
                        if nome:
                            telefones_map['nome_' + nome] = tel
        finally:
            wb.close()
    except Exception as e:
        print(f"Erro ao carregar telefones: {e}")
    return telefones_map

def load_dados_bancarios():
    banco_map = {}
    if not os.path.exists(DADOS_BANCARIOS_PATH):
        return banco_map
    try:
        wb = load_wb_safe(DADOS_BANCARIOS_PATH)
        try:
            ws = wb.active
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or not any(row):
                    continue
                nome = normalize_name(clean_str(row[0]))
                banco = clean_str(row[1]) if len(row) > 1 else ''
                agencia = clean_str(row[2]) if len(row) > 2 else ''
                conta = clean_str(row[3]) if len(row) > 3 else ''
                pix = clean_str(row[4]) if len(row) > 4 else ''
                if nome:
                    banco_map[nome] = {
                        'banco': banco,
                        'agencia': agencia,
                        'conta': conta,
                        'pix': pix
                    }
        finally:
            wb.close()
    except Exception as e:
        print(f"Erro ao carregar dados bancários: {e}")
    return banco_map

def load_enderecos(wb):
    enderecos_map = {}
    sheet = None
    for name in wb.sheetnames:
        if 'ENDER' in name.upper():
            sheet = wb[name]
            break
    if not sheet:
        return enderecos_map

    for r in range(3, sheet.max_row + 1):
        mat = clean_str(sheet.cell(r, 1).value)
        nome = normalize_name(clean_str(sheet.cell(r, 2).value))
        rua = clean_str(sheet.cell(r, 3).value)
        num = clean_str(sheet.cell(r, 4).value)
        bairro = clean_str(sheet.cell(r, 5).value)
        cidade = clean_str(sheet.cell(r, 6).value)
        cep = clean_str(sheet.cell(r, 7).value)

        if re.match(r'^\d{3}\.\d{3}\.\d{3}', rua) or re.match(r'^\d{3}\.\d{3}\.\d{3}', num):
            continue

        addr_data = {
            'rua': rua,
            'numero': num,
            'bairro': bairro,
            'cidade': cidade,
            'cep': cep
        }
        if any(addr_data.values()):
            if mat:
                enderecos_map['mat_' + mat] = addr_data
            if nome:
                enderecos_map['nome_' + nome] = addr_data
    return enderecos_map

def detect_sheet_columns(ws, defaults):
    """
    Detecta dinamicamente os índices (1-based) das colunas a partir do cabeçalho da linha 2.
    Caso não encontre, usa os índices padrão informados em `defaults`.
    """
    col_map = dict(defaults)
    header_aliases = {
        'matricula': ('MATRICULA',),
        'nome': ('COLABORADOR', 'NOME', 'FUNCIONARIO'),
        'cpf': ('CPF',),
        'rg': ('RG',),
        'data_nascimento': ('DATA DE NASCIMENTO', 'NASCIMENTO', 'DT NASC', 'DATA NASC'),
        'cargo': ('CARGO', 'FUNCAO'),
        'admissao': ('ADMISSAO', 'DATA ADMISSAO', 'DATA DE ADMISSAO'),
        'demissao': ('DEMISSAO', 'DATA DEMISSAO', 'DATA DE DEMISSAO', 'DESLIGAMENTO'),
        'valor_hora': ('VALOR HORA', 'V HORA', 'HORA'),
        'salario': ('SALARIO', 'SALARIO FUNCAO', 'SALARIO BASE'),
        'premio': ('PREMIO', 'PREMIO ASSIDUIDADE', 'ASSIDUIDADE'),
        'local': ('LOCAL', 'LOCAL DE TRABALHO', 'OBRA', 'UNIDADE')
    }

    for col_idx in range(1, min(ws.max_column + 1, 20)):
        h = clean_text_norm(ws.cell(2, col_idx).value)
        if not h:
            continue
        for key, aliases in header_aliases.items():
            if h in aliases:
                col_map[key] = col_idx
                break
    return col_map

def find_existing_employee(existing_list, mat, cpf_digits, norm_nome, target_status):
    """
    Encontra o colaborador existente no banco de dados sem duplicar registros,
    diferenciando contratos ativos e desligados em caso de recontratação.
    """
    valid_mat = mat if (mat and mat != '0') else ''

    # 1. CPF + Matrícula exatos
    if cpf_digits and valid_mat:
        for emp in existing_list:
            if emp['_cpf'] == cpf_digits and emp['_mat'] == valid_mat:
                return emp

    # 2. CPF + mesmo status
    if cpf_digits:
        for emp in existing_list:
            if emp['_cpf'] == cpf_digits and emp['status'] == target_status:
                return emp

    # 3. Matrícula + mesmo status
    if valid_mat:
        for emp in existing_list:
            if emp['_mat'] == valid_mat and emp['status'] == target_status:
                return emp

    # 4. Nome normalizado + mesmo status
    if norm_nome:
        for emp in existing_list:
            if emp['_norm_nome'] == norm_nome and emp['status'] == target_status:
                return emp

    # 5. Match em qualquer status (com cuidado para não misturar recontratações de matrículas distintas)
    if target_status == 'Ativo':
        if cpf_digits:
            for emp in existing_list:
                if emp['_cpf'] == cpf_digits:
                    if not valid_mat or not emp['_mat'] or emp['_mat'] == valid_mat:
                        return emp
        if valid_mat:
            for emp in existing_list:
                if emp['_mat'] == valid_mat:
                    if (not cpf_digits or not emp['_cpf'] or cpf_digits == emp['_cpf']) or (norm_nome and emp['_norm_nome'] == norm_nome):
                        return emp
        if norm_nome:
            for emp in existing_list:
                if emp['_norm_nome'] == norm_nome:
                    cpf_ok = (not cpf_digits or not emp['_cpf'] or cpf_digits == emp['_cpf'])
                    mat_ok = (not valid_mat or not emp['_mat'] or valid_mat == emp['_mat'])
                    if cpf_ok and mat_ok:
                        return emp
    else:
        # Para DESLIGADOS, evita criar duplicata se já existe por matrícula, CPF ou nome
        if valid_mat:
            for emp in existing_list:
                if emp['_mat'] == valid_mat:
                    return emp
        if cpf_digits:
            for emp in existing_list:
                if emp['_cpf'] == cpf_digits:
                    return emp
        if norm_nome:
            for emp in existing_list:
                if emp['_norm_nome'] == norm_nome:
                    return emp

    return None

def run_import(db_path=None, excel_path=None):
    """
    Sincronização segura e incremental a partir das planilhas Excel:
    - NÃO apaga nem recria tabelas; preserva todos os IDs, fotos, férias,
      contracheques, atestados, horas extras, EPIs, senhas e edições no sistema.
    - Para colaboradores EXISTENTES: atualiza SOMENTE cargo, salário da função,
      prêmio de assiduidade (e salário bruto / valor hora decorrentes) quando alterados.
    - Para colaboradores NOVOS: insere o cadastro completo a partir das planilhas.
    """
    target_db = db_path or DB_PATH
    target_excel = excel_path or EXCEL_PATH

    print("Iniciando sincronização incremental segura para SGP SANTOS MANUTENÇÃO...")
    conn = sqlite3.connect(target_db)
    conn.row_factory = sqlite3.Row
    ensure_db(conn)

    if not os.path.exists(target_excel):
        conn.close()
        msg = f"Arquivo de planilha não encontrado: {target_excel}"
        print(msg)
        return {'error': msg}

    roles_map = load_funcoes_salarios()
    photos_map = get_photos_map()
    telefones_map = load_telefones()
    banco_map = load_dados_bancarios()

    wb = load_wb_safe(target_excel)
    enderecos_map = load_enderecos(wb)

    cursor = conn.cursor()

    # Carrega todos os colaboradores atuais preservando seus IDs originais
    cursor.execute("SELECT * FROM funcionarios ORDER BY id ASC")
    existing_list = []
    for r in cursor.fetchall():
        d = dict(r)
        d['_cpf'] = clean_cpf(d.get('cpf'))
        m = clean_str(d.get('matricula'))
        d['_mat'] = m if (m and m != '0') else ''
        d['_norm_nome'] = clean_text_norm(d.get('nome'))
        existing_list.append(d)

    novos_ativos = 0
    novos_desligados = 0
    atualizados = 0
    sem_alteracoes = 0
    detalhes_novos = []
    detalhes_atualizados = []
    processed_active_ids = set()

    # =========================================================================
    # 1. SINCRONIZAR ABA ATIVOS
    # =========================================================================
    sheet_ativos = None
    for s in wb.sheetnames:
        if s.strip().upper() == 'ATIVOS':
            sheet_ativos = wb[s]
            break
    if not sheet_ativos:
        for s in wb.sheetnames:
            if 'ATIV' in s.upper():
                sheet_ativos = wb[s]
                break

    if sheet_ativos:
        cols_a = detect_sheet_columns(sheet_ativos, {
            'matricula': 1,
            'nome': 2,
            'cpf': 3,
            'rg': 4,
            'data_nascimento': 5,
            'cargo': 6,
            'admissao': 7,
            'valor_hora': 8,
            'salario': 9,
            'premio': 10,
            'local': 11,
        })

        for r in range(3, sheet_ativos.max_row + 1):
            mat = clean_str(sheet_ativos.cell(r, cols_a['matricula']).value)
            nome = clean_str(sheet_ativos.cell(r, cols_a['nome']).value)
            if not nome:
                continue

            cpf = clean_str(sheet_ativos.cell(r, cols_a['cpf']).value)
            rg = clean_str(sheet_ativos.cell(r, cols_a['rg']).value)
            dt_nasc = clean_date(sheet_ativos.cell(r, cols_a['data_nascimento']).value)
            cargo = clean_str(sheet_ativos.cell(r, cols_a['cargo']).value)
            admissao = clean_date(sheet_ativos.cell(r, cols_a['admissao']).value)
            v_hora_raw = sheet_ativos.cell(r, cols_a['valor_hora']).value
            sal_raw = sheet_ativos.cell(r, cols_a['salario']).value
            premio_raw = sheet_ativos.cell(r, cols_a['premio']).value
            local = clean_str(sheet_ativos.cell(r, cols_a['local']).value)
            if not local or local.upper() == 'DESLIGADO':
                local = 'CDA'

            cpf_digits = clean_cpf(cpf)
            norm_nome_match = clean_text_norm(nome)
            norm_nome_upper = normalize_name(nome)
            clean_cargo = clean_text_norm(cargo)

            emp = find_existing_employee(existing_list, mat, cpf_digits, norm_nome_match, 'Ativo')

            if emp is not None:
                # COLABORADOR EXISTENTE:
                # Atualiza SOMENTE cargo, salário função, prêmio de assiduidade,
                # salário bruto e valor hora — preservando 100% de fotos, férias,
                # atestados, contracheques, senhas e demais dados já editados!
                processed_active_ids.add(emp['id'])

                old_cargo = clean_str(emp.get('cargo'))
                old_sal_funcao = round(float(emp.get('salario_funcao') or 0.0), 2)
                old_premio = round(float(emp.get('premio_assiduidade') or 0.0), 2)
                old_sal_bruto = round(float(emp.get('salario_bruto') or 0.0), 2)
                old_v_hora = round(float(emp.get('valor_hora') or 0.0), 2)

                new_cargo = cargo if cargo else old_cargo

                sal_excel = round(clean_number(sal_raw), 2)
                if sal_excel > 0:
                    new_sal_funcao = sal_excel
                elif new_cargo != old_cargo and clean_text_norm(new_cargo) in roles_map:
                    r_sal = round(float(roles_map[clean_text_norm(new_cargo)].get('salario_funcao', 0.0)), 2)
                    new_sal_funcao = r_sal if r_sal > 0 else old_sal_funcao
                else:
                    new_sal_funcao = old_sal_funcao

                # Lê o prêmio de assiduidade explicitamente preenchido (incluindo 0)
                if premio_raw is not None and str(premio_raw).strip() != '':
                    new_premio = round(clean_number(premio_raw), 2)
                else:
                    new_premio = old_premio

                new_sal_bruto = round(new_sal_funcao + new_premio, 2)

                vh_excel = round(clean_number(v_hora_raw), 2)
                if new_sal_funcao != old_sal_funcao:
                    # Quando o salário muda, usa o valor hora da planilha se coerente, ou recalcula sal/220
                    new_v_hora = vh_excel if vh_excel > 0 else (round(new_sal_funcao / 220.0, 2) if new_sal_funcao > 0 else old_v_hora)
                elif vh_excel > 0:
                    new_v_hora = vh_excel
                elif new_sal_funcao > 0 and old_v_hora <= 0:
                    new_v_hora = round(new_sal_funcao / 220.0, 2)
                else:
                    new_v_hora = old_v_hora

                changed_fields = []
                if new_cargo != old_cargo:
                    changed_fields.append(f"cargo: {old_cargo or '—'} -> {new_cargo}")
                if new_sal_funcao != old_sal_funcao:
                    changed_fields.append(f"salário: R$ {old_sal_funcao:.2f} -> R$ {new_sal_funcao:.2f}")
                if new_premio != old_premio:
                    changed_fields.append(f"assiduidade: R$ {old_premio:.2f} -> R$ {new_premio:.2f}")
                if new_v_hora != old_v_hora and new_sal_funcao == old_sal_funcao:
                    changed_fields.append(f"valor/h: R$ {old_v_hora:.2f} -> R$ {new_v_hora:.2f}")
                elif new_sal_bruto != old_sal_bruto and not changed_fields:
                    changed_fields.append(f"bruto: R$ {old_sal_bruto:.2f} -> R$ {new_sal_bruto:.2f}")

                if changed_fields:
                    cursor.execute('''
                    UPDATE funcionarios
                    SET cargo = ?,
                        salario_funcao = ?,
                        premio_assiduidade = ?,
                        salario_bruto = ?,
                        salario = ?,
                        valor_hora = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    ''', (
                        new_cargo, new_sal_funcao, new_premio,
                        new_sal_bruto, new_sal_bruto, new_v_hora,
                        emp['id']
                    ))
                    emp['cargo'] = new_cargo
                    emp['salario_funcao'] = new_sal_funcao
                    emp['premio_assiduidade'] = new_premio
                    emp['salario_bruto'] = new_sal_bruto
                    emp['salario'] = new_sal_bruto
                    emp['valor_hora'] = new_v_hora
                    atualizados += 1
                    detalhes_atualizados.append(f"{emp['nome']} ({'; '.join(changed_fields)})")
                else:
                    sem_alteracoes += 1
            else:
                # NOVO COLABORADOR ATIVO: insere cadastro completo
                salario_funcao = round(clean_number(sal_raw), 2)
                if salario_funcao <= 0:
                    r_info = roles_map.get(clean_cargo, {})
                    salario_funcao = round(float(r_info.get('salario_funcao', 0.0)), 2)

                premio_assiduidade = round(clean_number(premio_raw), 2)
                salario_bruto = round(salario_funcao + premio_assiduidade, 2)

                v_hora = round(clean_number(v_hora_raw), 2)
                if v_hora <= 0 and salario_funcao > 0:
                    v_hora = round(salario_funcao / 220.0, 2)

                addr = enderecos_map.get('mat_' + mat) or enderecos_map.get('nome_' + norm_nome_upper) or {}
                tel = telefones_map.get('mat_' + mat) or telefones_map.get('nome_' + norm_nome_upper) or ''
                if re.match(r'^\d{3}\.\d{3}\.\d{3}', tel):
                    tel = ''
                b_info = banco_map.get(norm_nome_upper, {})
                foto = find_best_photo(nome, photos_map)

                cursor.execute('''
                INSERT INTO funcionarios (
                    matricula, nome, cpf, rg, data_nascimento, cargo, admissao,
                    status, valor_hora, salario_funcao, premio_assiduidade, salario_bruto, salario, local_trabalho,
                    rua, numero, bairro, cidade, cep, telefone,
                    banco, agencia, conta, pix, foto_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Ativo', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    mat, nome, cpf, rg, dt_nasc, cargo, admissao,
                    v_hora, salario_funcao, premio_assiduidade, salario_bruto, salario_bruto, local,
                    addr.get('rua', ''), addr.get('numero', ''), addr.get('bairro', ''), addr.get('cidade', ''), addr.get('cep', ''),
                    tel,
                    b_info.get('banco', ''), b_info.get('agencia', ''), b_info.get('conta', ''), b_info.get('pix', ''),
                    foto
                ))
                new_id = cursor.lastrowid
                processed_active_ids.add(new_id)
                existing_list.append({
                    'id': new_id,
                    'matricula': mat,
                    'nome': nome,
                    'cpf': cpf,
                    'status': 'Ativo',
                    'cargo': cargo,
                    'salario_funcao': salario_funcao,
                    'premio_assiduidade': premio_assiduidade,
                    'salario_bruto': salario_bruto,
                    'salario': salario_bruto,
                    'valor_hora': v_hora,
                    '_cpf': cpf_digits,
                    '_mat': mat if (mat and mat != '0') else '',
                    '_norm_nome': norm_nome_match
                })
                novos_ativos += 1
                detalhes_novos.append(f"{nome} (Ativo - {cargo or 'Sem cargo'})")

    # =========================================================================
    # 2. SINCRONIZAR ABA DESLIGADOS (apenas novos desligados ou ajustes de cargo/salário em já desligados)
    # =========================================================================
    sheet_desl = None
    for s in wb.sheetnames:
        if 'DESL' in s.upper():
            sheet_desl = wb[s]
            break

    if sheet_desl:
        cols_d = detect_sheet_columns(sheet_desl, {
            'matricula': 1,
            'nome': 2,
            'cpf': 3,
            'rg': 4,
            'data_nascimento': 5,
            'cargo': 6,
            'admissao': 7,
            'demissao': 8,
            'salario': 9,
            'premio': None,
        })

        for r in range(3, sheet_desl.max_row + 1):
            mat = clean_str(sheet_desl.cell(r, cols_d['matricula']).value)
            nome = clean_str(sheet_desl.cell(r, cols_d['nome']).value)
            if not nome:
                continue

            cpf = clean_str(sheet_desl.cell(r, cols_d['cpf']).value)
            rg = clean_str(sheet_desl.cell(r, cols_d['rg']).value)
            dt_nasc = clean_date(sheet_desl.cell(r, cols_d['data_nascimento']).value) if cols_d.get('data_nascimento') else ''
            cargo = clean_str(sheet_desl.cell(r, cols_d['cargo']).value)
            admissao = clean_date(sheet_desl.cell(r, cols_d['admissao']).value)
            demissao = clean_date(sheet_desl.cell(r, cols_d['demissao']).value)
            sal_raw = sheet_desl.cell(r, cols_d['salario']).value
            premio_raw = sheet_desl.cell(r, cols_d['premio']).value if cols_d.get('premio') else None

            cpf_digits = clean_cpf(cpf)
            norm_nome_match = clean_text_norm(nome)
            norm_nome_upper = normalize_name(nome)
            clean_cargo = clean_text_norm(cargo)

            emp = find_existing_employee(existing_list, mat, cpf_digits, norm_nome_match, 'Desligado')

            if emp is not None:
                # Nunca sobrescreve um colaborador Ativo com dados históricos da aba DESLIGADOS
                if emp['id'] in processed_active_ids or emp.get('status') == 'Ativo':
                    continue

                old_cargo = clean_str(emp.get('cargo'))
                old_sal_funcao = round(float(emp.get('salario_funcao') or 0.0), 2)
                old_premio = round(float(emp.get('premio_assiduidade') or 0.0), 2)
                old_sal_bruto = round(float(emp.get('salario_bruto') or 0.0), 2)
                old_v_hora = round(float(emp.get('valor_hora') or 0.0), 2)

                new_cargo = cargo if cargo else old_cargo
                sal_excel = round(clean_number(sal_raw), 2)
                new_sal_funcao = sal_excel if sal_excel > 0 else old_sal_funcao

                if premio_raw is not None and str(premio_raw).strip() != '':
                    new_premio = round(clean_number(premio_raw), 2)
                else:
                    new_premio = old_premio

                new_sal_bruto = round(new_sal_funcao + new_premio, 2)
                new_v_hora = round(new_sal_funcao / 220.0, 2) if new_sal_funcao > 0 else old_v_hora

                changed_fields = []
                if new_cargo != old_cargo:
                    changed_fields.append(f"cargo: {old_cargo or '—'} -> {new_cargo}")
                if new_sal_funcao != old_sal_funcao:
                    changed_fields.append(f"salário: R$ {old_sal_funcao:.2f} -> R$ {new_sal_funcao:.2f}")
                if new_premio != old_premio:
                    changed_fields.append(f"assiduidade: R$ {old_premio:.2f} -> R$ {new_premio:.2f}")

                if changed_fields:
                    cursor.execute('''
                    UPDATE funcionarios
                    SET cargo = ?,
                        salario_funcao = ?,
                        premio_assiduidade = ?,
                        salario_bruto = ?,
                        salario = ?,
                        valor_hora = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    ''', (
                        new_cargo, new_sal_funcao, new_premio,
                        new_sal_bruto, new_sal_bruto, new_v_hora,
                        emp['id']
                    ))
                    emp['cargo'] = new_cargo
                    emp['salario_funcao'] = new_sal_funcao
                    emp['premio_assiduidade'] = new_premio
                    emp['salario_bruto'] = new_sal_bruto
                    emp['salario'] = new_sal_bruto
                    emp['valor_hora'] = new_v_hora
                    atualizados += 1
                    detalhes_atualizados.append(f"{emp['nome']} (Desligado - {'; '.join(changed_fields)})")
                else:
                    sem_alteracoes += 1
            else:
                # NOVO COLABORADOR DESLIGADO: insere cadastro completo
                salario_funcao = round(clean_number(sal_raw), 2)
                if premio_raw is not None and str(premio_raw).strip() != '':
                    premio_assiduidade = round(clean_number(premio_raw), 2)
                else:
                    r_info = roles_map.get(clean_cargo, {})
                    premio_assiduidade = round(float(r_info.get('premio_assiduidade', 0.0)), 2)

                salario_bruto = round(salario_funcao + premio_assiduidade, 2)
                v_hora = round(salario_funcao / 220.0, 2) if salario_funcao > 0 else 0.0

                addr = enderecos_map.get('mat_' + mat) or enderecos_map.get('nome_' + norm_nome_upper) or {}
                tel = telefones_map.get('mat_' + mat) or telefones_map.get('nome_' + norm_nome_upper) or ''
                if re.match(r'^\d{3}\.\d{3}\.\d{3}', tel):
                    tel = ''
                b_info = banco_map.get(norm_nome_upper, {})
                foto = find_best_photo(nome, photos_map)

                cursor.execute('''
                INSERT INTO funcionarios (
                    matricula, nome, cpf, rg, data_nascimento, cargo, admissao, demissao,
                    status, valor_hora, salario_funcao, premio_assiduidade, salario_bruto, salario, local_trabalho,
                    rua, numero, bairro, cidade, cep, telefone,
                    banco, agencia, conta, pix, foto_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Desligado', ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    mat, nome, cpf, rg, dt_nasc, cargo, admissao, demissao,
                    v_hora, salario_funcao, premio_assiduidade, salario_bruto, salario_bruto,
                    addr.get('rua', ''), addr.get('numero', ''), addr.get('bairro', ''), addr.get('cidade', ''), addr.get('cep', ''),
                    tel,
                    b_info.get('banco', ''), b_info.get('agencia', ''), b_info.get('conta', ''), b_info.get('pix', ''),
                    foto
                ))
                new_id = cursor.lastrowid
                existing_list.append({
                    'id': new_id,
                    'matricula': mat,
                    'nome': nome,
                    'cpf': cpf,
                    'status': 'Desligado',
                    'cargo': cargo,
                    'salario_funcao': salario_funcao,
                    'premio_assiduidade': premio_assiduidade,
                    'salario_bruto': salario_bruto,
                    'salario': salario_bruto,
                    'valor_hora': v_hora,
                    '_cpf': cpf_digits,
                    '_mat': mat if (mat and mat != '0') else '',
                    '_norm_nome': norm_nome_match
                })
                novos_desligados += 1
                detalhes_novos.append(f"{nome} (Desligado - {cargo or 'Sem cargo'})")

    wb.close()
    conn.commit()
    conn.close()

    total_novos = novos_ativos + novos_desligados
    resumo = (
        f"Sincronização concluída preservando fotos, férias e alterações do sistema!\n\n"
        f"• Novos colaboradores adicionados: {total_novos} ({novos_ativos} ativo(s), {novos_desligados} desligado(s))\n"
        f"• Colaboradores atualizados (salário/prêmio/cargo): {atualizados}\n"
        f"• Sem alterações na planilha: {sem_alteracoes}"
    )
    print(resumo)

    return {
        'success': True,
        'novos_ativos': novos_ativos,
        'novos_desligados': novos_desligados,
        'total_novos': total_novos,
        'atualizados': atualizados,
        'sem_alteracoes': sem_alteracoes,
        'detalhes_novos': detalhes_novos[:30],
        'detalhes_atualizados': detalhes_atualizados[:30],
        'message': resumo
    }

if __name__ == '__main__':
    run_import()
