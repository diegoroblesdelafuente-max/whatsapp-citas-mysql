-- =====================================================================
-- Usuario de MySQL para el programa en Python (no uses root en la app)
-- Cambia la contraseña y ponla igual en tu archivo .env
-- =====================================================================
SET NAMES utf8mb4;
CREATE USER IF NOT EXISTS 'citas_app'@'localhost' IDENTIFIED BY 'CambiaEstaContrasena';
GRANT SELECT, INSERT, UPDATE, EXECUTE ON citas_whatsapp.* TO 'citas_app'@'localhost';
FLUSH PRIVILEGES;
