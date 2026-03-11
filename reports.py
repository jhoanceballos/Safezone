# -*- coding: utf-8 -*-
"""
Rutas relacionadas con reportes de anomalías
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
import mysql.connector
import os
from werkzeug.utils import secure_filename
from database import get_db
from config import UPLOAD_FOLDER

reports_bp = Blueprint('reports', __name__)

@reports_bp.route("/inicio")
def inicio_html():
    """Muestra la página de inicio para usuarios."""
    if 'user_role' not in session:
        flash("Debes iniciar sesión para acceder.", 'error')
        return redirect(url_for("auth.login_html"))
        
    return render_template("inicio.html")

@reports_bp.route("/panel_info")
def panel_info_html():
    """Muestra el panel de información para administradores con estadísticas reales."""
    if session.get('user_role') not in ['admin_principal', 'admin']:
        flash("Acceso denegado. Solo administradores principales pueden ver este panel.", 'error')
        return redirect(url_for("auth.login_html"))
    
    stats = {
        'reportes_totales': 0,
        'reparaciones': 0,
        'en_proceso': 0,
        'zona_critica': 'Sin datos',
        'reportes_mes': []
    }
    
    conn = get_db()
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            
            # Obtener todas las estadísticas en una sola consulta
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN estado = 'cerrado' THEN 1 ELSE 0 END) as cerrados,
                    SUM(CASE WHEN estado IN ('en_progreso', 'pendiente') THEN 1 ELSE 0 END) as en_proceso
                FROM Reportes
            """)
            result = cursor.fetchone()
            if result:
                stats['reportes_totales'] = result['total']
                stats['reparaciones'] = result['cerrados']
                stats['en_proceso'] = result['en_proceso']
            
            # Zona crítica
            cursor.execute("""
                SELECT barrio, COUNT(*) as total 
                FROM Reportes 
                WHERE barrio IS NOT NULL AND barrio != '' 
                GROUP BY barrio 
                ORDER BY total DESC 
                LIMIT 1
            """)
            result = cursor.fetchone()
            if result:
                stats['zona_critica'] = result['barrio']
            
            # Reportes por mes
            cursor.execute("""
                SELECT 
                    DATE_FORMAT(fecha_reporte, '%Y-%m') as mes,
                    COUNT(*) as total
                FROM Reportes 
                WHERE fecha_reporte >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
                GROUP BY DATE_FORMAT(fecha_reporte, '%Y-%m')
                ORDER BY mes DESC
                LIMIT 6
            """)
            reportes_mes = cursor.fetchall()
            
            if reportes_mes:
                max_reportes = max(r['total'] for r in reportes_mes)
                stats['reportes_mes'] = [
                    {
                        'mes': r['mes'],
                        'total': r['total'],
                        'height': max(int((r['total'] / max_reportes) * 100), 10) if max_reportes > 0 else 10
                    }
                    for r in reversed(reportes_mes)
                ]
                
        except Exception as e:
            flash(f"Error obteniendo estadísticas: {str(e)}", 'error')
        finally:
            if cursor:
                cursor.close()
            if conn.is_connected():
                conn.close()
    
    return render_template("panel_de_informacion.html", stats=stats)



@reports_bp.route("/reporte")
def registro_html():
    """Muestra el formulario para registrar un nuevo reporte."""
    conn = get_db()
    zonas = []
    tipos_anomalia = []
    
    if conn is not None:
        try:
            cursor = conn.cursor(dictionary=True)
            
            # Obtener zonas/barrios
            cursor.execute("SELECT nombre_zona, zona_geografica FROM Zonas WHERE activo = TRUE ORDER BY zona_geografica, nombre_zona")
            zonas = cursor.fetchall()
            
            # Obtener tipos de anomalías
            cursor.execute("SELECT id, nombre_anomalia FROM TiposAnomalia WHERE activo = TRUE ORDER BY nombre_anomalia")
            tipos_anomalia = cursor.fetchall()
            
        except Exception:
            pass  # Error silencioso, se usarán listas vacías
        finally:
            if 'cursor' in locals() and cursor is not None:
                cursor.close()
            if conn is not None and conn.is_connected():
                conn.close()
    
    return render_template('registro_deusuario.html', zonas=zonas, tipos_anomalia=tipos_anomalia)

@reports_bp.route("/mis_reportes")
def mis_reportes_html():
    """Muestra los reportes creados solo por el usuario actual."""
    # Los invitados NO deben acceder.
    if session.get('user_role') == 'guest' or session.get('user_id') is None:
        flash("Funcionalidad solo disponible para usuarios registrados.", 'error')
        return redirect(url_for("reports.registro_html"))
    
    conn = get_db()
    reportes = []
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos para cargar reportes.", 'error')
        return render_template("mis_reportes.html", reportes=reportes)
        
    try:
        user_id = session['user_id']
        cursor = conn.cursor(dictionary=True) 
        # Usando JOINs para obtener nombres de anomalía (barrio ya está como texto)
        sql = """
            SELECT 
                R.id, R.ubicacion, R.barrio as nombre_zona, T.nombre_anomalia, R.gravedad, 
                R.descripcion, R.fecha_reporte, R.estado, R.observaciones, 
                R.imagen, R.imagen2, R.imagen3, R.latitud, R.longitud
            FROM Reportes R
            LEFT JOIN TiposAnomalia T ON R.id_tipo_anomalia = T.id
            WHERE R.usuario_id = %s 
            ORDER BY R.id DESC
        """
        cursor.execute(sql, (user_id,))
        reportes = cursor.fetchall()
    except Exception:
        flash("Ocurrió un error al cargar tus reportes.", 'error')
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()
    
    return render_template("mis_reportes.html", reportes=reportes)

@reports_bp.route("/registro", methods=["POST"])
def registro():
    """Guarda un nuevo reporte de anomalía en la base de datos, usando IDs."""
    conn = get_db()
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos. ¡Reporte no guardado!", 'error')
        return redirect(url_for("reports.registro_html"))

    user_id = session.get('user_id') 
    
    # Captura y validación de datos
    ubicacion = request.form.get("location")
    barrio = request.form.get("zone_id")
    tipo_anomalia_id = request.form.get("tipo_anomalia_id") 
    gravedad = request.form.get("severity")
    descripcion = request.form.get("description")
    info_adicional = request.form.get("additionalInfo")
    latitud = request.form.get("latitude")
    longitud = request.form.get("longitude")
    
    # Validaciones básicas
    campos_requeridos = [
        (ubicacion, "La ubicación es requerida"),
        (barrio, "Debes seleccionar un barrio"),
        (tipo_anomalia_id, "Debes seleccionar el tipo de anomalía"),
        (gravedad, "Debes seleccionar la gravedad"),
        (descripcion, "La descripción es requerida")
    ]
    
    for campo, mensaje in campos_requeridos:
        if not campo:
            flash(f"❌ Error: {mensaje}.", 'error')
            return redirect(url_for("reports.registro_html"))
    
    # Validar coordenadas
    try:
        if latitud:
            latitud = float(latitud)
        else:
            latitud = None
        if longitud:
            longitud = float(longitud)
        else:
            longitud = None
    except (ValueError, TypeError):
        flash("❌ Error: Coordenadas inválidas.", 'error')
        return redirect(url_for("reports.registro_html"))

    # Manejo de múltiples imágenes desde un solo campo
    imagen1_nombre = None
    imagen2_nombre = None
    imagen3_nombre = None
    
    if 'imageUpload' in request.files:
        files = request.files.getlist('imageUpload')
        
        # Procesar hasta 3 imágenes
        for i, file in enumerate(files[:3]):
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                imagen_nombre = f"{os.urandom(8).hex()}_{filename}"
                file.save(os.path.join(UPLOAD_FOLDER, imagen_nombre))
                
                # Asignar a la variable correspondiente
                if i == 0:
                    imagen1_nombre = imagen_nombre
                elif i == 1:
                    imagen2_nombre = imagen_nombre
                elif i == 2:
                    imagen3_nombre = imagen_nombre
            
    try:
        cursor = conn.cursor()
        
        # Convertir tipo_anomalia_id a int
        try:
            tipo_anomalia_id = int(tipo_anomalia_id)
        except (ValueError, TypeError):
            flash("❌ Error: Tipo de anomalía inválido.", 'error')
            return redirect(url_for("reports.registro_html"))
        
        # Preparar datos con múltiples imágenes y coordenadas
        datos = (
            ubicacion, barrio, tipo_anomalia_id, gravedad, descripcion, info_adicional, 
            imagen1_nombre, imagen2_nombre, imagen3_nombre, user_id, latitud, longitud
        )
        
        # SQL actualizado para múltiples imágenes y coordenadas
        sql = """
            INSERT INTO Reportes 
            (ubicacion, barrio, id_tipo_anomalia, gravedad, descripcion, info_adicional, imagen, imagen2, imagen3, usuario_id, estado, latitud, longitud) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'nuevo', %s, %s)
        """
        
        cursor.execute(sql, datos)
        
        # Con autocommit habilitado, no necesitamos commit manual
        # pero lo hacemos por seguridad
        if not conn.autocommit:
            conn.commit()
        
        # Obtener el ID del reporte insertado
        reporte_id = cursor.lastrowid
        flash("✅ Reporte enviado exitosamente. ¡Gracias por tu colaboración!", 'success')
        
    except mysql.connector.Error:
        if not conn.autocommit:
            conn.rollback()
        flash("❌ Ocurrió un error al guardar el reporte en la base de datos.", 'error')
        
    except Exception:
        if not conn.autocommit:
            conn.rollback()
        flash("❌ Error inesperado al guardar el reporte.", 'error')
        
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()
    
    return redirect(url_for("reports.registro_html"))

@reports_bp.route("/api/reportes")
def api_reportes():
    """API endpoint para obtener todos los reportes en formato JSON para el mapa."""
    if 'user_role' not in session:
        return jsonify({"error": "No autorizado"}), 401
    
    conn = get_db()
    if not conn:
        return jsonify({"error": "Error de conexión a la base de datos"}), 500
    
    try:
        cursor = conn.cursor(dictionary=True)
        sql = """
            SELECT 
                R.id, R.ubicacion, R.barrio as zona, T.nombre_anomalia as tipo_anomalia, 
                R.gravedad, R.descripcion, R.info_adicional, R.fecha_reporte, R.estado,
                R.latitud as lat, R.longitud as lng, 
                R.imagen, R.imagen2, R.imagen3,
                U.nombre_usuario AS reportado_por,
                CASE 
                    WHEN R.imagen IS NOT NULL THEN CONCAT('/static/uploads/', R.imagen)
                    ELSE NULL 
                END as image_url,
                CASE 
                    WHEN R.imagen2 IS NOT NULL THEN CONCAT('/static/uploads/', R.imagen2)
                    ELSE NULL 
                END as image_url2,
                CASE 
                    WHEN R.imagen3 IS NOT NULL THEN CONCAT('/static/uploads/', R.imagen3)
                    ELSE NULL 
                END as image_url3
            FROM Reportes R
            LEFT JOIN Usuarios U ON R.usuario_id = U.id
            LEFT JOIN TiposAnomalia T ON R.id_tipo_anomalia = T.id
            ORDER BY R.fecha_reporte DESC
        """
        cursor.execute(sql)
        reportes = cursor.fetchall()
        
        # Convertir fechas a string para JSON
        for reporte in reportes:
            if reporte['fecha_reporte']:
                reporte['fecha_reporte'] = reporte['fecha_reporte'].strftime('%Y-%m-%d %H:%M:%S')
        
        return jsonify(reportes)
        
    except mysql.connector.Error:
        return jsonify({"error": "Error al obtener reportes"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

@reports_bp.route("/editar_reporte/<int:reporte_id>")
def editar_reporte_html(reporte_id):
    """Muestra el formulario para editar un reporte existente."""
    if session.get('user_role') == 'guest' or session.get('user_id') is None:
        flash("Funcionalidad solo disponible para usuarios registrados.", 'error')
        return redirect(url_for("reports.registro_html"))
    
    conn = get_db()
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos.", 'error')
        return redirect(url_for("reports.mis_reportes_html"))
    
    try:
        user_id = session['user_id']
        cursor = conn.cursor(dictionary=True)
        
        # Verificar que el reporte pertenece al usuario actual
        sql = """
            SELECT R.*, T.nombre_anomalia
            FROM Reportes R
            LEFT JOIN TiposAnomalia T ON R.id_tipo_anomalia = T.id
            WHERE R.id = %s AND R.usuario_id = %s
        """
        cursor.execute(sql, (reporte_id, user_id))
        reporte = cursor.fetchone()
        
        if not reporte:
            flash("❌ Reporte no encontrado o no tienes permisos para editarlo.", 'error')
            return redirect(url_for("reports.mis_reportes_html"))
        
        # Obtener tipos de anomalías para el select
        cursor.execute("SELECT id, nombre_anomalia FROM TiposAnomalia ORDER BY nombre_anomalia")
        tipos_anomalia = cursor.fetchall()
        
        # Obtener zonas/barrios para el select
        cursor.execute("SELECT nombre_zona, zona_geografica FROM Zonas WHERE activo = TRUE ORDER BY zona_geografica, nombre_zona")
        zonas = cursor.fetchall()
        
        return render_template("editar_reporte.html", reporte=reporte, tipos_anomalia=tipos_anomalia, zonas=zonas)
        
    except Exception:
        flash("Ocurrió un error al cargar el reporte.", 'error')
        return redirect(url_for("reports.mis_reportes_html"))
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()

@reports_bp.route("/actualizar_reporte/<int:reporte_id>", methods=["POST"])
def actualizar_reporte(reporte_id):
    """Actualiza un reporte existente."""
    if session.get('user_role') == 'guest' or session.get('user_id') is None:
        flash("Funcionalidad solo disponible para usuarios registrados.", 'error')
        return redirect(url_for("reports.registro_html"))
    
    conn = get_db()
    if conn is None:
        flash("❌ Error: No se pudo conectar a la base de datos.", 'error')
        return redirect(url_for("reports.mis_reportes_html"))
    
    try:
        user_id = session['user_id']
        cursor = conn.cursor()
        
        # Verificar que el reporte pertenece al usuario actual
        cursor.execute("SELECT id FROM Reportes WHERE id = %s AND usuario_id = %s", (reporte_id, user_id))
        if not cursor.fetchone():
            flash("❌ Reporte no encontrado o no tienes permisos para editarlo.", 'error')
            return redirect(url_for("reports.mis_reportes_html"))
        
        # Capturar datos del formulario
        ubicacion = request.form.get("location")
        barrio = request.form.get("zone_id")
        tipo_anomalia_id = request.form.get("tipo_anomalia_id")
        gravedad = request.form.get("severity")
        descripcion = request.form.get("description")
        info_adicional = request.form.get("additionalInfo")
        
        # Validaciones básicas
        if not ubicacion or not barrio or not tipo_anomalia_id or not gravedad or not descripcion:
            flash("❌ Error: Todos los campos obligatorios deben estar completos.", 'error')
            return redirect(url_for("reports.editar_reporte_html", reporte_id=reporte_id))
        
        # Actualizar el reporte (sin coordenadas)
        sql = """
            UPDATE Reportes 
            SET ubicacion = %s, barrio = %s, id_tipo_anomalia = %s, gravedad = %s, 
                descripcion = %s, info_adicional = %s
            WHERE id = %s AND usuario_id = %s
        """
        
        datos = (ubicacion, barrio, int(tipo_anomalia_id), gravedad, descripcion, 
                info_adicional, reporte_id, user_id)
        
        cursor.execute(sql, datos)
        
        if not conn.autocommit:
            conn.commit()
        
        flash("✅ Reporte actualizado exitosamente.", 'success')
        return redirect(url_for("reports.mis_reportes_html"))
        
    except Exception:
        if not conn.autocommit:
            conn.rollback()
        flash("❌ Ocurrió un error al actualizar el reporte.", 'error')
        return redirect(url_for("reports.editar_reporte_html", reporte_id=reporte_id))
    finally:
        if 'cursor' in locals() and cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()