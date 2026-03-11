# -*- coding: utf-8 -*-
"""
Rutas de visualizaciones: mapa y estadísticas
"""
from flask import Blueprint, render_template, session, redirect, url_for, flash, jsonify, request
from database import execute_query

visualizations_bp = Blueprint('visualizations', __name__)

@visualizations_bp.route("/mapa")
def mapa_html():
    """Muestra el mapa interactivo con los reportes."""
    if 'user_role' not in session:
        flash("Debes iniciar sesión para acceder al mapa.", 'error')
        return redirect(url_for("auth.login_html"))
    
    return render_template("mapa.html")

@visualizations_bp.route("/estadisticas")
def estadisticas_html():
    """Muestra las estadísticas del sistema."""
    if 'user_role' not in session:
        flash("Debes iniciar sesión para acceder a las estadísticas.", 'error')
        return redirect(url_for("auth.login_html"))
    
    return render_template("estadisticas.html")

@visualizations_bp.route("/api/estadisticas")
def api_estadisticas():
    """API endpoint para obtener estadísticas del sistema en formato JSON."""
    if 'user_role' not in session:
        return jsonify({"error": "No autorizado"}), 401
    
    # Obtener datos estadísticos
    stats = get_estadisticas_sistema()
    return jsonify(stats)

@visualizations_bp.route("/api/reportes")
def api_reportes():
    """API endpoint para obtener reportes con filtrado por estado."""
    if 'user_role' not in session:
        return jsonify({"error": "No autorizado"}), 401
    
    estado_filtro = request.args.get('estado', 'todos')
    
    # Construir query base
    base_query = """
        SELECT 
            r.id, r.ubicacion, r.barrio as zona, r.gravedad, r.descripcion, r.info_adicional,
            r.imagen, r.imagen2, r.imagen3, r.latitud as lat, r.longitud as lng,
            r.estado, r.fecha_reporte, ta.nombre_anomalia as tipo_anomalia
        FROM Reportes r
        LEFT JOIN TiposAnomalia ta ON r.id_tipo_anomalia = ta.id
    """
    
    # Aplicar filtro según el estado
    if estado_filtro == 'todos':
        if session.get('user_role') not in ['admin_principal', 'admin_tecnico', 'admin']:
            query = base_query + " WHERE r.estado IN ('pendiente', 'en_progreso', 'resuelto', 'cerrado')"
            params = ()
        else:
            query = base_query
            params = ()
    elif estado_filtro in ['pendiente', 'en_progreso', 'resuelto', 'cerrado', 'rechazado']:
        query = base_query + " WHERE r.estado = %s"
        params = (estado_filtro,)
    else:
        return jsonify({"error": "Estado de filtro inválido"}), 400
    
    query += " ORDER BY r.fecha_reporte DESC"
    
    reportes = execute_query(query, params, fetch_all=True)
    if reportes is None:
        return jsonify({"error": "Error de conexión a la base de datos"}), 500
    
    # Agregar URLs de imágenes
    for reporte in reportes:
        for i, img_field in enumerate(['imagen', 'imagen2', 'imagen3'], 1):
            if reporte[img_field]:
                url_field = 'image_url' if i == 1 else f'image_url{i}'
                reporte[url_field] = f"/static/uploads/{reporte[img_field]}"
        
        # Convertir fecha a string para JSON
        if reporte['fecha_reporte']:
            reporte['fecha_reporte'] = reporte['fecha_reporte'].strftime('%Y-%m-%d %H:%M:%S')
    
    return jsonify(reportes)





def get_estadisticas_sistema():
    """Obtiene estadísticas generales del sistema."""
    # Datos por defecto
    stats_default = {
        'reportes_mes': [{'mes': 'Nov 2024', 'total': 2}, {'mes': 'Dic 2024', 'total': 3}],
        'severidad': [
            {'gravedad': 'critico', 'total': 1},
            {'gravedad': 'severo', 'total': 2},
            {'gravedad': 'moderado', 'total': 1},
            {'gravedad': 'leve', 'total': 1}
        ],
        'evolucion': [
            {'semana': 1, 'total': 2}, {'semana': 2, 'total': 3},
            {'semana': 3, 'total': 1}, {'semana': 4, 'total': 2}
        ]
    }
    
    # Reportes por mes
    reportes_mes = execute_query("""
        SELECT DATE_FORMAT(fecha_reporte, '%Y-%m') as mes, COUNT(*) as total
        FROM Reportes 
        WHERE fecha_reporte >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(fecha_reporte, '%Y-%m')
        ORDER BY mes
    """, fetch_all=True)
    
    if reportes_mes:
        import calendar
        for item in reportes_mes:
            try:
                year, month = item['mes'].split('-')
                item['mes'] = calendar.month_name[int(month)][:3] + " " + year
            except:
                pass
        stats_default['reportes_mes'] = reportes_mes
    
    # Reportes por gravedad
    severidad = execute_query("""
        SELECT gravedad, COUNT(*) as total
        FROM Reportes 
        GROUP BY gravedad
        ORDER BY CASE gravedad 
            WHEN 'critico' THEN 1 WHEN 'severo' THEN 2 
            WHEN 'moderado' THEN 3 WHEN 'leve' THEN 4 END
    """, fetch_all=True)
    
    if severidad:
        stats_default['severidad'] = severidad
    
    # Evolución semanal
    evolucion_raw = execute_query("""
        SELECT WEEK(fecha_reporte) as semana, COUNT(*) as total
        FROM Reportes 
        WHERE fecha_reporte >= DATE_SUB(NOW(), INTERVAL 8 WEEK)
        GROUP BY WEEK(fecha_reporte)
        ORDER BY semana
    """, fetch_all=True)
    
    if evolucion_raw:
        stats_default['evolucion'] = [
            {'semana': i + 1, 'total': item['total']} 
            for i, item in enumerate(evolucion_raw)
        ]
    
    return stats_default