-- =====================================================================
-- Sistema de recordatorios de citas por WhatsApp
-- Esquema de la base de datos (MySQL 8 / MySQL Workbench)
-- Ejecutar completo en Workbench: File > Open SQL Script > Ejecutar (rayo)
-- =====================================================================
SET NAMES utf8mb4;

DROP DATABASE IF EXISTS citas_whatsapp;
CREATE DATABASE citas_whatsapp
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE citas_whatsapp;

-- ---------------------------------------------------------------------
-- Clientes del negocio. El teléfono se guarda en formato internacional
-- sin "+" ni espacios (ej. 5212281234567), que es como lo usa WhatsApp.
-- ---------------------------------------------------------------------
CREATE TABLE cliente (
  id_cliente       INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre           VARCHAR(80)  NOT NULL,
  apellidos        VARCHAR(100) NOT NULL,
  telefono         VARCHAR(15)  NOT NULL,
  acepta_whatsapp  BOOLEAN      NOT NULL DEFAULT TRUE,   -- consentimiento (opt-in)
  creado_en        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_cliente_telefono UNIQUE (telefono),
  CONSTRAINT ck_cliente_telefono CHECK (telefono REGEXP '^[0-9]{10,15}$')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Servicios que ofrece el negocio
-- ---------------------------------------------------------------------
CREATE TABLE servicio (
  id_servicio   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre        VARCHAR(80)   NOT NULL,
  duracion_min  SMALLINT UNSIGNED NOT NULL,
  precio        DECIMAL(8,2)  NOT NULL,
  activo        BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT uq_servicio_nombre UNIQUE (nombre),
  CONSTRAINT ck_servicio_duracion CHECK (duracion_min BETWEEN 5 AND 480),
  CONSTRAINT ck_servicio_precio CHECK (precio >= 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Citas. El estado avanza así:
--   pendiente -> recordada (se mandó WhatsApp) -> confirmada | cancelada
--   y al final completada | no_asistio
-- ---------------------------------------------------------------------
CREATE TABLE cita (
  id_cita                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_cliente              INT UNSIGNED NOT NULL,
  id_servicio             INT UNSIGNED NOT NULL,
  fecha_hora              DATETIME     NOT NULL,
  estado                  ENUM('pendiente','recordada','confirmada','cancelada','completada','no_asistio')
                          NOT NULL DEFAULT 'pendiente',
  recordatorio_enviado_en DATETIME     NULL,
  respondida_en           DATETIME     NULL,
  notas                   VARCHAR(255) NULL,
  creado_en               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_cita_cliente  FOREIGN KEY (id_cliente)  REFERENCES cliente (id_cliente)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_cita_servicio FOREIGN KEY (id_servicio) REFERENCES servicio (id_servicio)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  INDEX ix_cita_estado_fecha (estado, fecha_hora),
  INDEX ix_cita_cliente (id_cliente)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Bitácora de TODOS los mensajes de WhatsApp (enviados y recibidos).
-- wa_message_id es el id que regresa Meta; con él se actualiza el estado
-- (enviado -> entregado -> leido) cuando llegan los webhooks de estado.
-- ---------------------------------------------------------------------
CREATE TABLE mensaje (
  id_mensaje     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_cliente     INT UNSIGNED NULL,
  id_cita        INT UNSIGNED NULL,
  direccion      ENUM('saliente','entrante') NOT NULL,
  tipo           VARCHAR(20)  NOT NULL,              -- template, text, button, interactive...
  contenido      TEXT         NULL,
  telefono       VARCHAR(15)  NOT NULL,
  wa_message_id  VARCHAR(128) NULL,
  estado         ENUM('en_cola','enviado','entregado','leido','fallido','recibido')
                 NOT NULL DEFAULT 'en_cola',
  error          VARCHAR(500) NULL,
  creado_en      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  actualizado_en DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_mensaje_wa_id UNIQUE (wa_message_id),
  CONSTRAINT fk_mensaje_cliente FOREIGN KEY (id_cliente) REFERENCES cliente (id_cliente)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_mensaje_cita FOREIGN KEY (id_cita) REFERENCES cita (id_cita)
    ON UPDATE CASCADE ON DELETE SET NULL,
  INDEX ix_mensaje_telefono (telefono),
  INDEX ix_mensaje_creado (creado_en)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- Historial de cambios de estado de las citas (lo llena un trigger)
-- ---------------------------------------------------------------------
CREATE TABLE cita_historial (
  id_historial    BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_cita         INT UNSIGNED NOT NULL,
  estado_anterior VARCHAR(20)  NOT NULL,
  estado_nuevo    VARCHAR(20)  NOT NULL,
  cambiado_en     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_historial_cita FOREIGN KEY (id_cita) REFERENCES cita (id_cita)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE = InnoDB;

DELIMITER $$

-- Guarda cada cambio de estado de una cita
CREATE TRIGGER trg_cita_historial
AFTER UPDATE ON cita
FOR EACH ROW
BEGIN
  IF NEW.estado <> OLD.estado THEN
    INSERT INTO cita_historial (id_cita, estado_anterior, estado_nuevo)
    VALUES (NEW.id_cita, OLD.estado, NEW.estado);
  END IF;
END$$

-- Impide agendar en el pasado
CREATE TRIGGER trg_cita_no_pasado
BEFORE INSERT ON cita
FOR EACH ROW
BEGIN
  IF NEW.fecha_hora < NOW() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No se puede agendar una cita en el pasado';
  END IF;
END$$

DELIMITER ;
