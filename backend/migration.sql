USE sga_edu;

CREATE TABLE IF NOT EXISTS sequencia (
    tipo VARCHAR(50) NOT NULL,
    ano INT NOT NULL,
    ultimo INT NOT NULL DEFAULT 0,
    PRIMARY KEY (tipo, ano)
);

CREATE TABLE IF NOT EXISTS redefinicao_senha (
    id_redefinicao INT AUTO_INCREMENT PRIMARY KEY,
    id_usuario INT NOT NULL,
    token_hash CHAR(64) NOT NULL,
    expira_em DATETIME NOT NULL,
    usado_em DATETIME NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_redefinicao_token_hash (token_hash),
    CONSTRAINT fk_rs_usuario FOREIGN KEY (id_usuario) REFERENCES usuario (id_usuario) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS professor_disciplina (
    id_professor INT NOT NULL,
    id_disciplina INT NOT NULL,
    PRIMARY KEY (id_professor, id_disciplina),
    CONSTRAINT fk_pd_professor FOREIGN KEY (id_professor) REFERENCES professor (id_professor) ON DELETE CASCADE,
    CONSTRAINT fk_pd_disciplina FOREIGN KEY (id_disciplina) REFERENCES disciplina (id_disciplina) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS departamento (
    id_departamento INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(120) NOT NULL UNIQUE,
    sigla VARCHAR(20) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS periodo_letivo (
    id_periodo INT AUTO_INCREMENT PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    data_inicio DATE NOT NULL,
    data_fim DATE NOT NULL,
    atual BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS oferta_curso (
    id_oferta INT AUTO_INCREMENT PRIMARY KEY,
    id_curso INT NOT NULL,
    id_periodo INT NOT NULL,
    CONSTRAINT uk_oferta_curso_periodo UNIQUE (id_curso, id_periodo),
    CONSTRAINT fk_oc_curso FOREIGN KEY (id_curso) REFERENCES curso (id_curso),
    CONSTRAINT fk_oc_periodo FOREIGN KEY (id_periodo) REFERENCES periodo_letivo (id_periodo)
);

CREATE TABLE IF NOT EXISTS turma_horario (
    id_turma_horario INT AUTO_INCREMENT PRIMARY KEY,
    id_turma INT NOT NULL,
    id_sala INT NOT NULL,
    dia_semana ENUM('SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SAB') NOT NULL,
    hora_inicio TIME NOT NULL,
    hora_fim TIME NOT NULL,
    CONSTRAINT fk_th_turma FOREIGN KEY (id_turma) REFERENCES turma (id_turma) ON DELETE CASCADE,
    CONSTRAINT fk_th_sala FOREIGN KEY (id_sala) REFERENCES sala (id_sala)
);

CREATE TABLE IF NOT EXISTS log_auditoria (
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


ALTER TABLE aluno
    ADD COLUMN id_curso INT NULL AFTER id_usuario,
    ADD CONSTRAINT fk_aluno_curso FOREIGN KEY (id_curso) REFERENCES curso (id_curso);

ALTER TABLE disciplina
    ADD COLUMN carga_horaria INT NULL AFTER nome;

ALTER TABLE matricula_turma
    ADD COLUMN nota_1 DECIMAL(4,2) NULL AFTER id_turma,
    ADD COLUMN nota_2 DECIMAL(4,2) NULL AFTER nota_1;

ALTER TABLE curso
    ADD COLUMN id_departamento INT NULL AFTER id_curso,
    ADD COLUMN turno ENUM('matutino', 'vespertino', 'noturno', 'integral') NULL AFTER grau,
    ADD COLUMN duracao_semestres INT NULL AFTER turno,
    ADD CONSTRAINT fk_curso_departamento FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento);

ALTER TABLE professor
    ADD COLUMN id_departamento INT NULL AFTER id_usuario,
    ADD CONSTRAINT fk_professor_departamento FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento);


ALTER TABLE turma
    MODIFY COLUMN status ENUM('planejada', 'aberta', 'fechada', 'em andamento', 'encerrada', 'cancelada') NOT NULL DEFAULT 'planejada',
    ADD COLUMN id_oferta INT NULL AFTER id_sala,
    ADD COLUMN semestre_curso INT NULL AFTER semestre_letivo,
    ADD COLUMN identificador VARCHAR(30) NULL AFTER codigo_turma,
    ADD COLUMN natureza ENUM('obrigatoria', 'optativa') NULL AFTER identificador,
    ADD CONSTRAINT fk_turma_oferta FOREIGN KEY (id_oferta) REFERENCES oferta_curso (id_oferta);

-- Transação para a migração DML dos dados
START TRANSACTION;

UPDATE turma SET status = 'em andamento' WHERE status = 'fechada';

INSERT INTO turma_horario (id_turma, id_sala, dia_semana, hora_inicio, hora_fim)
SELECT id_turma, id_sala, dia_semana, hora_inicio, hora_fim
FROM turma
WHERE id_sala IS NOT NULL AND dia_semana IS NOT NULL;

COMMIT;

-- Finaliza o ENUM removendo 'fechada' e limpa colunas migradas
ALTER TABLE turma
    MODIFY COLUMN status ENUM('planejada', 'aberta', 'em andamento', 'encerrada', 'cancelada') NOT NULL DEFAULT 'planejada';

DROP INDEX idx_turma_periodo_sala ON turma;
ALTER TABLE turma DROP FOREIGN KEY fk_turma_sala;
ALTER TABLE turma
    DROP COLUMN id_sala,
    DROP COLUMN dia_semana,
    DROP COLUMN hora_inicio,
    DROP COLUMN hora_fim;


CREATE INDEX idx_th_sala_dia_horario ON turma_horario (id_sala, dia_semana, hora_inicio, hora_fim);
CREATE INDEX idx_th_turma ON turma_horario (id_turma);
CREATE INDEX idx_turma_semestre_professor ON turma (semestre_letivo, id_professor);