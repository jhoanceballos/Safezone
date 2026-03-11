# -*- coding: utf-8 -*-
"""
Rutas de administración para validar reportes
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import mysql.connector
from database import get_db

admin_bp = Blueprint('admin', __name__)

@admin_bp.route("/admin_panel")
def panel_admin():
    """Muestra la lista de todos los reportes (solo para admin principal)."""
    if session.get('user_role') not in ['admin_principal', 'admin']:
        flash("Acceso denegado. Solo administradores principales pueden ver este panel.", 'error')
        return redirect(url_for("auth.login_html"))

    conn = get_db()
    reportes = []
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos para el panel de administración.", 'error')
        return render_template("validacion_reporte.html", reportes=reportes)
        
    try:
        cursor = conn.cursor(dictionary=True)
        # Obtener reportes con información completa
        sql = """
            SELECT 
                R.id, U.nombre_usuario AS reportado_por, R.ubicacion, R.barrio as nombre_zona, 
                T.nombre_anomalia, R.gravedad, R.descripcion, R.fecha_reporte, 
                R.estado, R.observaciones, R.imagen, R.latitud, R.longitud
            FROM Reportes R
            LEFT JOIN Usuarios U ON R.usuario_id = U.id
            LEFT JOIN TiposAnomalia T ON R.id_tipo_anomalia = T.id
            ORDER BY R.id DESC
        """
        cursor.execute(sql)
        reportes = cursor.fetchall()
    except mysql.connector.Error:
        flash("Ocurrió un error al cargar los reportes.", 'error')
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()
    
    return render_template("validacion_reporte.html", reportes=reportes)

@admin_bp.route("/panel_tecnico")
def panel_tecnico():
    """Panel para admin técnico - Solo reportes aprobados."""
    if session.get('user_role') != 'admin_tecnico':
        flash("Acceso denegado. Solo administradores técnicos pueden ver este panel.", 'error')
        return redirect(url_for("auth.login_html"))

    conn = get_db()
    reportes = []
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos.", 'error')
        return render_template("panel_tecnico.html", reportes=reportes)
        
    try:
        cursor = conn.cursor(dictionary=True)
        # Obtener reportes aprobados para flujo técnico
        sql = """
            SELECT 
                R.id, U.nombre_usuario AS reportado_por, R.ubicacion, R.barrio as zona, 
                T.nombre_anomalia, R.gravedad, R.descripcion, R.fecha_reporte, 
                R.estado, R.observaciones, R.imagen, R.latitud, R.longitud, R.info_adicional
            FROM Reportes R
            LEFT JOIN Usuarios U ON R.usuario_id = U.id
            LEFT JOIN TiposAnomalia T ON R.id_tipo_anomalia = T.id
            WHERE R.estado IN ('pendiente', 'en_progreso', 'resuelto', 'cerrado')
            ORDER BY 
                CASE R.estado 
                    WHEN 'pendiente' THEN 1
                    WHEN 'en_progreso' THEN 2
                    WHEN 'resuelto' THEN 3
                    WHEN 'cerrado' THEN 4
                END, R.fecha_reporte DESC
        """
        cursor.execute(sql)
        reportes = cursor.fetchall()
    except mysql.connector.Error:
        flash("Ocurrió un error al cargar los reportes.", 'error')
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()
    
    return render_template("panel_tecnico.html", reportes=reportes)

@admin_bp.route("/validar/<int:id>", methods=["POST"])
def validar(id):
    """Actualiza el estado y observaciones de un reporte."""
    user_role = session.get('user_role')
    if user_role not in ['admin_principal', 'admin_tecnico', 'admin']:
        flash("Acceso denegado. Solo administradores pueden validar.", 'error')
        return redirect(url_for("auth.login_html"))

    conn = get_db()
    if not conn:
        flash("❌ Error: No se pudo conectar a la base de datos.", 'error')
        return redirect(url_for("admin.panel_admin"))

    estado = request.form.get("estado")
    observaciones = request.form.get("observaciones")
    
    # Validar estados permitidos para admin técnico
    if user_role == 'admin_tecnico':
        estados_permitidos = ['pendiente', 'en_progreso', 'resuelto', 'cerrado']
        if estado not in estados_permitidos:
            flash("Estado no válido para el flujo técnico.", 'error')
            return redirect(url_for("admin.panel_tecnico"))
    
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE Reportes SET estado=%s, observaciones=%s WHERE id=%s",
                       (estado, observaciones, id))
        flash("Validación guardada correctamente.", 'success')
    except mysql.connector.Error:
        flash("Ocurrió un error al validar el reporte.", 'error')
    finally:
        if cursor:
            cursor.close()
        if conn.is_connected():
            conn.close()

    # Redirigir según el tipo de admin
    return redirect(url_for("admin.panel_tecnico" if user_role == 'admin_tecnico' else "admin.panel_admin"))

@admin_bp.route("/admin_info")
def admin_info():
    """Panel de información específico para administradores principales."""
    user_role = session.get('user_role')
    if user_role not in ['admin_principal', 'admin']:
        flash("Acceso denegado. Solo administradores principales pueden ver este panel.", 'error')
        return redirect(url_for("auth.login_html"))
        
    return render_template("panel_de_informacion.html")