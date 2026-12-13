
CREATE TABLE roles (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    codigo VARCHAR(30) NOT NULL,
    descripcion VARCHAR(255) NOT NULL,

    PRIMARY KEY (id),
    UNIQUE KEY uq_roles_codigo (codigo)

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


CREATE TABLE usuarios (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    nombre_usuario VARCHAR(50) NOT NULL,
    correo VARCHAR(254) NOT NULL,
    hash_contrasena VARCHAR(255) NOT NULL,

    rol_id SMALLINT UNSIGNED NOT NULL,

    estado ENUM(
        'activo',
        'suspendido',
        'deshabilitado'
    ) NOT NULL DEFAULT 'activo',

    intentos_fallidos SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    bloqueado_hasta DATETIME(6) NULL,
    ultimo_acceso DATETIME(6) NULL,

    contrasena_actualizada_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    creado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    actualizado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),

    UNIQUE KEY uq_usuarios_nombre (nombre_usuario),
    UNIQUE KEY uq_usuarios_correo (correo),

    KEY idx_usuarios_rol (rol_id),
    KEY idx_usuarios_estado (estado),

    CONSTRAINT fk_usuarios_roles
        FOREIGN KEY (rol_id)
        REFERENCES roles(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


CREATE TABLE clientes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,

    codigo_cliente CHAR(12) NOT NULL,
    nombres VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,

    estado ENUM(
        'activo',
        'suspendido'
    ) NOT NULL DEFAULT 'activo',

    creado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    actualizado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),

    UNIQUE KEY uq_clientes_usuario (usuario_id),
    UNIQUE KEY uq_clientes_codigo (codigo_cliente),

    CONSTRAINT fk_clientes_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


CREATE TABLE cuentas (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    cliente_id BIGINT UNSIGNED NOT NULL,

    numero_cuenta CHAR(20) NOT NULL,

    tipo ENUM(
        'ahorro',
        'cheques'
    ) NOT NULL,

    moneda CHAR(3) NOT NULL DEFAULT 'MXN',

    saldo DECIMAL(15,2) NOT NULL DEFAULT 0.00,

    estado ENUM(
        'activa',
        'bloqueada',
        'cerrada'
    ) NOT NULL DEFAULT 'activa',

    creado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    actualizado_en DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),

    UNIQUE KEY uq_cuentas_numero (numero_cuenta),

    KEY idx_cuentas_cliente (cliente_id),
    KEY idx_cuentas_estado (estado),

    CONSTRAINT chk_cuentas_saldo
        CHECK (saldo >= 0),

    CONSTRAINT fk_cuentas_cliente
        FOREIGN KEY (cliente_id)
        REFERENCES clientes(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


CREATE TABLE movimientos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    referencia CHAR(36) NOT NULL,

    cuenta_origen_id BIGINT UNSIGNED NULL,
    cuenta_destino_id BIGINT UNSIGNED NULL,

    usuario_id BIGINT UNSIGNED NOT NULL,

    tipo ENUM(
        'deposito',
        'retiro',
        'transferencia'
    ) NOT NULL,

    importe DECIMAL(15,2) NOT NULL,
    moneda CHAR(3) NOT NULL DEFAULT 'MXN',

    concepto VARCHAR(160) NULL,

    reversa_de_id BIGINT UNSIGNED NULL,

    fecha_operacion DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),

    UNIQUE KEY uq_movimientos_referencia (referencia),
    UNIQUE KEY uq_movimientos_reversa (reversa_de_id),

    KEY idx_movimientos_origen (cuenta_origen_id),
    KEY idx_movimientos_destino (cuenta_destino_id),
    KEY idx_movimientos_usuario (usuario_id),
    KEY idx_movimientos_fecha (fecha_operacion),

    CONSTRAINT chk_movimientos_importe
        CHECK (importe > 0),

    CONSTRAINT chk_movimientos_cuentas
        CHECK (
            (
                tipo = 'deposito'
                AND cuenta_origen_id IS NULL
                AND cuenta_destino_id IS NOT NULL
            )
            OR
            (
                tipo = 'retiro'
                AND cuenta_origen_id IS NOT NULL
                AND cuenta_destino_id IS NULL
            )
            OR
            (
                tipo = 'transferencia'
                AND cuenta_origen_id IS NOT NULL
                AND cuenta_destino_id IS NOT NULL
                AND cuenta_origen_id <> cuenta_destino_id
            )
        ),

    CONSTRAINT fk_movimientos_origen
        FOREIGN KEY (cuenta_origen_id)
        REFERENCES cuentas(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_movimientos_destino
        FOREIGN KEY (cuenta_destino_id)
        REFERENCES cuentas(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_movimientos_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_movimientos_reversa
        FOREIGN KEY (reversa_de_id)
        REFERENCES movimientos(id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


CREATE TABLE auditoria (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,

    usuario_id BIGINT UNSIGNED NULL,

    accion VARCHAR(80) NOT NULL,
    entidad VARCHAR(60) NULL,
    entidad_id VARCHAR(64) NULL,

    resultado ENUM(
        'exito',
        'fallo',
        'bloqueado'
    ) NOT NULL,

    direccion_ip VARCHAR(45) NULL,
    agente_usuario VARCHAR(255) NULL,

    detalles JSON NULL,

    fecha_evento DATETIME(6)
        NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),

    KEY idx_auditoria_usuario (usuario_id),
    KEY idx_auditoria_fecha (fecha_evento),
    KEY idx_auditoria_accion (accion),

    CONSTRAINT fk_auditoria_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON UPDATE RESTRICT
        ON DELETE SET NULL

) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;


INSERT INTO roles (codigo, descripcion) VALUES
    ('administrador', 'Administracion general del banco'),
    ('empleado', 'Personal operativo del banco'),
    ('auditor', 'Consulta y revision de auditoria'),
    ('cliente', 'Acceso al portal de clientes');


CREATE TABLE IF NOT EXISTS personal (
    usuario_id BIGINT UNSIGNED NOT NULL,
    nombres VARCHAR(100) NOT NULL,
    apellidos VARCHAR(100) NOT NULL,
    creado_en DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    actualizado_en DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (usuario_id),

    CONSTRAINT fk_personal_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;

ALTER TABLE usuarios
    ADD COLUMN requiere_cambio_contrasena TINYINT(1)
        NOT NULL DEFAULT 0
        AFTER contrasena_actualizada_en,

    ADD COLUMN version_sesion BIGINT UNSIGNED
        NOT NULL DEFAULT 1
        AFTER requiere_cambio_contrasena;
