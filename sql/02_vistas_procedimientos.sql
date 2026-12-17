-- =====================================================================
-- Vistas y procedimientos que usa el programa en Python
-- Ejecutar después de 01_esquema.sql
-- =====================================================================
SET NAMES utf8mb4;
USE citas_whatsapp;

-- Citas que necesitan recordatorio: pendientes, cliente con permiso de
-- WhatsApp y que son dentro de las próximas N horas (ver procedimiento).
CREATE OR REPLACE VIEW v_citas_detalle AS
SELECT
  c.id_cita,
  c.fecha_hora,
  c.estado,
  c.recordatorio_enviado_en,
  cl.id_cliente,
  CONCAT(cl.nombre, ' ', cl.apellidos) AS cliente,
  cl.nombre        AS nombre_cliente,
  cl.telefono,
  cl.acepta_whatsapp,
  s.nombre         AS servicio,
  s.duracion_min,
  s.precio
FROM cita c
JOIN cliente  cl ON cl.id_cliente  = c.id_cliente
JOIN servicio s  ON s.id_servicio  = c.id_servicio;

-- Resumen diario de mensajes por estado (útil para reportes)
CREATE OR REPLACE VIEW v_resumen_mensajes AS
SELECT
  DATE(creado_en) AS dia,
  direccion,
  estado,
  COUNT(*)        AS total
FROM mensaje
GROUP BY DATE(creado_en), direccion, estado;

-- Tasa de confirmación por servicio
CREATE OR REPLACE VIEW v_tasa_confirmacion AS
SELECT
  s.nombre AS servicio,
  SUM(c.estado IN ('recordada','confirmada','cancelada','completada','no_asistio')) AS recordadas,
  SUM(c.estado IN ('confirmada','completada'))  AS confirmadas,
  SUM(c.estado = 'cancelada')                   AS canceladas,
  ROUND(100 * SUM(c.estado IN ('confirmada','completada'))
        / NULLIF(SUM(c.estado IN ('recordada','confirmada','cancelada','completada','no_asistio')), 0), 1)
        AS porcentaje_confirmacion
FROM cita c
JOIN servicio s ON s.id_servicio = c.id_servicio
GROUP BY s.nombre;

DELIMITER $$

-- Lista las citas a recordar entre p_desde_horas y p_hasta_horas a partir de ahora
DROP PROCEDURE IF EXISTS sp_citas_por_recordar$$
CREATE PROCEDURE sp_citas_por_recordar(IN p_desde_horas INT, IN p_hasta_horas INT)
BEGIN
  SELECT *
  FROM v_citas_detalle
  WHERE estado = 'pendiente'
    AND acepta_whatsapp = TRUE
    AND recordatorio_enviado_en IS NULL
    AND fecha_hora BETWEEN NOW() + INTERVAL p_desde_horas HOUR
                       AND NOW() + INTERVAL p_hasta_horas HOUR
  ORDER BY fecha_hora;
END$$

-- Cita más próxima de un teléfono que espera respuesta (la que se confirma o cancela)
DROP PROCEDURE IF EXISTS sp_cita_esperando_respuesta$$
CREATE PROCEDURE sp_cita_esperando_respuesta(IN p_telefono VARCHAR(15))
BEGIN
  SELECT *
  FROM v_citas_detalle
  WHERE telefono = p_telefono
    AND estado = 'recordada'
    AND fecha_hora >= NOW()
  ORDER BY fecha_hora
  LIMIT 1;
END$$

DELIMITER ;
