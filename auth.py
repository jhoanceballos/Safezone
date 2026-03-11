# -*- coding: utf-8 -*-
"""
Rutas de autenticación: login, registro, logout
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import mysql.connector
from flask_bcrypt import Bcrypt
from database import get_db, get_user_by_email_with_role

auth_bp = Blueprint('auth', __name__)

def init_auth(app):
    """Inicializa Bcrypt con la aplicación Flask."""
    global bcrypt
    bcrypt = Bcrypt(app)
    return bcrypt

@auth_bp.route("/")
@auth_bp.route("/login_html")
def login_html(): 
    """Muestra la página de inicio de sesión."""
    return render_template("login.html") 

@auth_bp.route("/register_html")
def register_page(): 
    """Muestra la página para crear una cuenta nueva."""
    return render_template("registro.html") 

@auth_bp.route("/guest_login")
def guest_login():
    """Permite el acceso como invitado."""
    session['user_role'] = 'guest'
    session['user_id'] = 0  # ID temporal para invitados
    session['username'] = 'Invitado'
    flash("Has ingresado como invitado. Funciones limitadas.", 'warning')
    
    return redirect(url_for("reports.registro_html"))

@auth_bp.route("/register", methods=["POST"])
def register():
    """Registra un nuevo usuario."""
    conn = get_db()
    if conn is None:
        flash("❌ Error de conexión al registrar. ¡Inicia MySQL!", 'error')
        return redirect(url_for('auth.register_page'))

    nombre_usuario = request.form.get('registerUsername') 
    correo_electronico = request.form.get('registerEmail')  
    contrasena = request.form.get('registerPassword') 

    hashed_password = bcrypt.generate_password_hash(contrasena).decode('utf-8')

    try:
        cursor = conn.cursor()
        sql = """
            INSERT INTO Usuarios 
            (nombre_usuario, correo_electronico, contrasena_hash) 
            VALUES (%s, %s, %s)
        """
        cursor.execute(sql, (nombre_usuario, correo_electronico, hashed_password))
        conn.commit()
        flash(f"🎉 Cuenta creada exitosamente para {nombre_usuario}. Por favor, inicia sesión.", 'success')
        return redirect(url_for('auth.login_html'))
        
    except mysql.connector.IntegrityError:
        flash("El nombre de usuario o correo electrónico ya están registrados.", 'error')
        return redirect(url_for('auth.register_page'))
    except mysql.connector.Error:
        flash("Error al crear la cuenta. Intenta de nuevo.", 'error')
        return redirect(url_for('auth.register_page'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@auth_bp.route("/login", methods=["POST"])
def login():
    """Inicia sesión del usuario."""
    correo = request.form.get('loginEmail') 
    contrasena = request.form.get('loginPassword') 
    
    user = get_user_by_email_with_role(correo)
    
    if user and bcrypt.check_password_hash(user['contrasena_hash'], contrasena):
        session['user_id'] = user['id'] 
        session['username'] = user['nombre_usuario']
        
        # Lógica de asignación de rol basada en la base de datos
        role_name = user.get('nombre_rol', 'usuario')
        
        if role_name == 'admin_principal':
            session['user_role'] = 'admin_principal'
            flash("Bienvenido al panel de administración principal.", 'success')
            return redirect(url_for('admin.panel_admin'))  # Admin principal va a validación
        elif role_name == 'admin_tecnico':
            session['user_role'] = 'admin_tecnico'
            flash("Bienvenido al panel técnico.", 'success')
            return redirect(url_for('admin.panel_tecnico'))  # Admin técnico va a su panel
        else:
            session['user_role'] = 'user'
            flash("Bienvenido al sistema.", 'success')
            return redirect(url_for('reports.inicio_html'))  # Usuarios normales van al inicio
    else:
        flash("Correo o contraseña incorrectos.", 'error')
        return redirect(url_for('auth.login_html'))

@auth_bp.route("/logout")
def logout():
    """Cierra la sesión del usuario."""
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('user_role', None)
    flash("Has cerrado sesión exitosamente.", 'info')
    return redirect(url_for('auth.login_html'))

