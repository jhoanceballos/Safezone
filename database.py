# -*- coding: utf-8 -*-
"""
Funciones de conexión y operaciones de base de datos
"""
import mysql.connector
from config import DB_CONFIG

def get_db():
    """Establece la conexión a la base de datos con codificación UTF-8."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        conn.autocommit = True  # Habilitar autocommit
        
        # Configurar codificación UTF-8 para la sesión
        cursor = conn.cursor()
        cursor.execute("SET NAMES utf8mb4")
        cursor.execute("SET CHARACTER SET utf8mb4")
        cursor.execute("SET character_set_connection=utf8mb4")
        cursor.close()
        
        return conn
    except mysql.connector.Error:
        return None

def get_user_by_email_with_role(email):
    """Obtiene un usuario por su email incluyendo información del rol."""
    return execute_query("""
        SELECT u.id, u.nombre_usuario, u.contrasena_hash, u.id_rol, r.nombre_rol
        FROM Usuarios u
        LEFT JOIN Roles r ON u.id_rol = r.id
        WHERE u.correo_electronico = %s
    """, (email,), fetch_one=True)

def execute_query(query, params=None, fetch_one=False, fetch_all=False):
    """Ejecuta una consulta de base de datos de manera segura."""
    conn = get_db()
    if not conn:
        return None
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())
        
        if fetch_one:
            return cursor.fetchone()
        elif fetch_all:
            return cursor.fetchall()
        else:
            return cursor.rowcount
    except mysql.connector.Error:
        return None
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()