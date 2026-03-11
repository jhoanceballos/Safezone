# -*- coding: utf-8 -*-
"""
Configuraciones y constantes de la aplicación
"""
import os

# Configuración de Flask
SECRET_KEY = "TU_CLAVE_SECRETA_SUPER_SEGURA_AQUI_12345"

# Configuración de base de datos
DB_CONFIG = {
    'host': "localhost",
    'user': "root",  # Usuario root que funciona
    'password': "",  # Sin contraseña
    'database': "Prueba",  # Nombre de la base de datos
    'port': 3306,
    'charset': 'utf8mb4',  # Codificación UTF-8 para caracteres especiales
    'collation': 'utf8mb4_unicode_ci',  # Collation para UTF-8
    'use_unicode': True  # Usar Unicode
}

# Configuración de archivos permitidos
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Configuración de subida de archivos
UPLOAD_FOLDER = 'static/uploads'

# Crear directorio de uploads si no existe
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)