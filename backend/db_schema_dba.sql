CREATE DATABASE IF NOT EXISTS sga_edu
CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE sga_edu;


CREATE TABLE usuario (
    id_usuario INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE,
    senha_hash VARCHAR(255) NOT NULL,
    status ENUM('ativo', 'inativo', 'bloqueado') NOT NULL DEFAULT 'ativo',
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE perfil (
    id_perfil INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(50) NOT NULL UNIQUE,
    descricao VARCHAR(255) NULL
);

CREATE TABLE permissao (
    id_permissao INT AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(100) NOT NULL UNIQUE,
    descricao VARCHAR(255) NULL
);

CREATE TABLE usuario_perfil (
    id_usuario INT NOT NULL,
    id_perfil INT NOT NULL,
    atribuido_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_usuario, id_perfil),
    CONSTRAINT fk_up_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario) ON DELETE CASCADE,
    CONSTRAINT fk_up_perfil FOREIGN KEY (id_perfil) REFERENCES perfil (id_perfil) ON DELETE CASCADE
);

CREATE TABLE perfil_permissao (
    id_perfil INT NOT NULL,
    id_permissao INT NOT NULL,
    PRIMARY KEY (id_perfil, id_permissao),
    CONSTRAINT fk_pp_perfil FOREIGN KEY (id_perfil) REFERENCES perfil (id_perfil) ON DELETE CASCADE,
    CONSTRAINT fk_pp_permissao FOREIGN KEY (id_permissao) REFERENCES permissao (id_permissao) ON DELETE CASCADE
);

CREATE TABLE sequencia (
    tipo VARCHAR(50) NOT NULL,
    ano INT NOT NULL,
    ultimo INT NOT NULL DEFAULT 0,
    PRIMARY KEY (tipo, ano)
);

CREATE TABLE redefinicao_senha (
    id_redefinicao INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NOT NULL,
    token_hash CHAR(64) NOT NULL,
    expira_em DATETIME NOT NULL,
    usado_em DATETIME NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_redefinicao_token_hash (token_hash),
    CONSTRAINT fk_rs_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario) ON DELETE CASCADE
);

CREATE TABLE log_auditoria (
    id_log INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NULL,
    acao VARCHAR(80) NOT NULL,
    entidade VARCHAR(80) NOT NULL,
    id_entidade INT NULL,
    detalhes JSON NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_auditoria_entidade (entidade, id_entidade),
    INDEX idx_auditoria_usuario (id_usuario, criado_em),
    CONSTRAINT fk_log_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario) ON DELETE SET NULL
);


CREATE TABLE departamento (
    id_departamento INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL UNIQUE,
    sigla VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE sala (
    id_sala INT AUTO_INCREMENT PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    bloco_predio VARCHAR(50) NOT NULL,
    capacidade INT NOT NULL,
    tipo VARCHAR(50) NOT NULL DEFAULT 'AULA'
);

CREATE TABLE curso (
    id_curso INT AUTO_INCREMENT PRIMARY KEY,
    id_departamento INT NULL,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    nome VARCHAR(120) NOT NULL,
    grau VARCHAR(50) NOT NULL,
    turno ENUM('matutino', 'vespertino', 'noturno', 'integral') NULL,
    duracao_semestres INT NULL,
    CONSTRAINT fk_curso_departamento FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento)
);

CREATE TABLE periodo_letivo (
    id_periodo INT AUTO_INCREMENT PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    data_inicio DATE NOT NULL,
    data_fim DATE NOT NULL,
    atual BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE oferta_curso (
    id_oferta INT AUTO_INCREMENT PRIMARY KEY,
    id_curso INT NOT NULL,
    id_periodo INT NOT NULL,
    CONSTRAINT uk_oferta_curso_periodo UNIQUE (id_curso, id_periodo),
    CONSTRAINT fk_oc_curso FOREIGN KEY (id_curso) REFERENCES curso (id_curso),
    CONSTRAINT fk_oc_periodo FOREIGN KEY (id_periodo) REFERENCES periodo_letivo (id_periodo)
);

CREATE TABLE matriz_curricular (
    id_matriz INT AUTO_INCREMENT PRIMARY KEY,
    id_curso INT NOT NULL,
    versao_ano VARCHAR(10) NOT NULL,
    carga_horaria_total INT NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uk_matriz_curso_versao UNIQUE (id_curso, versao_ano),
    CONSTRAINT fk_matriz_curso FOREIGN KEY (id_curso) REFERENCES curso (id_curso)
);

CREATE TABLE disciplina (
    id_disciplina INT AUTO_INCREMENT PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    nome VARCHAR(120) NOT NULL,
    carga_horaria INT NULL,
    ementa TEXT NULL
);

CREATE TABLE matriz_disciplina (
    id_matriz INT NOT NULL,
    id_disciplina INT NOT NULL,
    semestre_ideal INT NOT NULL,
    carga_horaria INT NOT NULL,
    obrigatoria BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_matriz, id_disciplina),
    CONSTRAINT fk_md_matriz FOREIGN KEY (id_matriz) REFERENCES matriz_curricular (id_matriz) ON DELETE RESTRICT,
    CONSTRAINT fk_md_disciplina FOREIGN KEY (id_disciplina) REFERENCES disciplina (id_disciplina) ON DELETE RESTRICT
);

CREATE TABLE disciplina_prerequisito (
    id_disciplina INT NOT NULL,
    id_prerequisito INT NOT NULL,
    PRIMARY KEY (id_disciplina, id_prerequisito),
    CONSTRAINT chk_nao_autoreferencia CHECK (id_disciplina <> id_prerequisito),
    CONSTRAINT fk_dp_disciplina FOREIGN KEY (id_disciplina) REFERENCES disciplina (id_disciplina) ON DELETE CASCADE,
    CONSTRAINT fk_dp_prerequisito FOREIGN KEY (id_prerequisito) REFERENCES disciplina (id_disciplina) ON DELETE CASCADE
);


CREATE TABLE aluno (
    id_aluno INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NOT NULL UNIQUE,
    id_curso INT NULL,
    matricula VARCHAR(30) NOT NULL UNIQUE,
    nome_completo VARCHAR(150) NOT NULL,
    cpf CHAR(11) NOT NULL UNIQUE,
    data_nascimento DATE NOT NULL,
    telefone VARCHAR(20) NULL,
    CONSTRAINT fk_aluno_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario),
    CONSTRAINT fk_aluno_curso FOREIGN KEY (id_curso) REFERENCES curso (id_curso)
);

CREATE TABLE professor (
    id_professor INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NOT NULL UNIQUE,
    id_departamento INT NULL,
    matricula_funcional VARCHAR(30) NOT NULL UNIQUE,
    nome_completo VARCHAR(150) NOT NULL,
    cpf CHAR(11) NOT NULL UNIQUE,
    titulacao VARCHAR(50) NULL,
    CONSTRAINT fk_professor_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario),
    CONSTRAINT fk_professor_departamento FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento)
);

CREATE TABLE professor_disciplina (
    id_professor INT NOT NULL,
    id_disciplina INT NOT NULL,
    PRIMARY KEY (id_professor, id_disciplina),
    CONSTRAINT fk_pd_professor FOREIGN KEY (id_professor) REFERENCES professor (id_professor) ON DELETE CASCADE,
    CONSTRAINT fk_pd_disciplina FOREIGN KEY (id_disciplina) REFERENCES disciplina (id_disciplina) ON DELETE CASCADE
);


CREATE TABLE turma (
    id_turma INT AUTO_INCREMENT PRIMARY KEY,
    id_disciplina INT NOT NULL,
    id_professor INT NOT NULL,
    id_oferta INT NULL,
    semestre_letivo VARCHAR(10) NOT NULL,
    semestre_curso INT NULL,
    codigo_turma VARCHAR(20) NOT NULL,
    identificador VARCHAR(30) NULL,
    natureza ENUM('obrigatoria', 'optativa') NULL,
    vagas_totais INT NOT NULL,
    status ENUM('planejada', 'aberta', 'em andamento', 'encerrada', 'cancelada') NOT NULL DEFAULT 'planejada',
    CONSTRAINT fk_turma_disciplina FOREIGN KEY (id_disciplina) REFERENCES disciplina (id_disciplina),
    CONSTRAINT fk_turma_professor FOREIGN KEY (id_professor) REFERENCES professor (id_professor),
    CONSTRAINT fk_turma_oferta FOREIGN KEY (id_oferta) REFERENCES oferta_curso (id_oferta)
);

CREATE TABLE turma_horario (
    id_turma_horario INT AUTO_INCREMENT PRIMARY KEY,
    id_turma INT NOT NULL,
    id_sala INT NOT NULL,
    dia_semana ENUM('SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SAB') NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fim TIME NOT NULL,
    CONSTRAINT fk_th_turma FOREIGN KEY (id_turma) REFERENCES turma (id_turma) ON DELETE CASCADE,
    CONSTRAINT fk_th_sala FOREIGN KEY (id_sala) REFERENCES sala (id_sala)
);

CREATE TABLE matricula_turma (
    id_matricula_turma INT AUTO_INCREMENT PRIMARY KEY,
    id_aluno INT NOT NULL,
    id_turma INT NOT NULL,
    nota_1 DECIMAL(4,2) NULL,
    nota_2 DECIMAL(4,2) NULL,
    nota_3 DECIMAL(4,2) NULL, -- Mantida conforme seu ajuste; alinhe com o Backend A no SQLAlchemy
    nota_final DECIMAL(4,2) NULL,
    frequencia DECIMAL(5,2) NULL,
    situacao ENUM('matriculado', 'aprovado', 'reprovado_nota', 'reprovado_falta', 'trancado') NOT NULL DEFAULT 'matriculado',
    CONSTRAINT uk_aluno_turma UNIQUE (id_aluno, id_turma),
    CONSTRAINT fk_mt_aluno FOREIGN KEY (id_aluno) REFERENCES aluno (id_aluno),
    CONSTRAINT fk_mt_turma FOREIGN KEY (id_turma) REFERENCES turma (id_turma)
);

CREATE TABLE frequencia_aula (
    id_frequencia INT AUTO_INCREMENT PRIMARY KEY,
    id_matricula_turma INT NOT NULL,
    data_aula DATE NOT NULL,
    quantidade_faltas INT NOT NULL DEFAULT 0,
    conteudo_ministrado TEXT NULL,
    justificativa VARCHAR(255) NULL,
    CONSTRAINT uk_frequencia_matricula_data UNIQUE (id_matricula_turma, data_aula),
    CONSTRAINT chk_faltas_nao_negativas CHECK (quantidade_faltas >= 0),
    CONSTRAINT fk_fa_matricula_turma FOREIGN KEY (id_matricula_turma) REFERENCES matricula_turma (id_matricula_turma) ON DELETE CASCADE
);


CREATE INDEX idx_matricula_turma_relatorio ON matricula_turma (id_turma, situacao, frequencia);
CREATE INDEX idx_matricula_aluno_desempenho ON matricula_turma (id_aluno, situacao, nota_final);
CREATE INDEX idx_turma_professor_oferta ON turma (semestre_letivo, id_professor, id_disciplina);
CREATE INDEX idx_th_sala_dia_horario ON turma_horario (id_sala, dia_semana, hora_inicio, hora_fim);
CREATE INDEX idx_th_turma ON turma_horario (id_turma);
CREATE INDEX idx_frequencia_matricula_data ON frequencia_aula (id_matricula_turma, data_aula, quantidade_faltas);