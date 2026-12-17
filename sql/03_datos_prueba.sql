-- =====================================================================
-- Datos de prueba. Cambia los teléfonos por números reales que hayas
-- dado de alta como destinatarios de prueba en tu app de Meta.
-- Las fechas son relativas a NOW() para que siempre haya citas próximas.
-- =====================================================================
SET NAMES utf8mb4;
USE citas_whatsapp;

INSERT INTO servicio (nombre, duracion_min, precio) VALUES
  ('Consulta general',   30, 350.00),
  ('Limpieza dental',    45, 600.00),
  ('Revisión de control', 20, 250.00);

INSERT INTO cliente (nombre, apellidos, telefono, acepta_whatsapp) VALUES
  ('Ana',    'López Pérez',     '5212220000001', TRUE),
  ('Carlos', 'Hernández Ruiz',  '5212220000002', TRUE),
  ('María',  'García Torres',   '5212220000003', TRUE),
  ('Luis',   'Martínez Sosa',   '5212220000004', FALSE);  -- no aceptó WhatsApp

-- Citas mañana (entran en la ventana de recordatorio de 20 a 28 horas)
INSERT INTO cita (id_cliente, id_servicio, fecha_hora) VALUES
  (1, 1, NOW() + INTERVAL 24 HOUR),
  (2, 2, NOW() + INTERVAL 25 HOUR),
  (4, 3, NOW() + INTERVAL 23 HOUR),   -- no se recuerda: sin permiso
  (3, 1, NOW() + INTERVAL 72 HOUR);   -- todavía no toca recordar
