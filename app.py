# -*- coding: utf-8 -*-
"""
Aplicación Flask principal - SafeZone
Sistema de reportes de anomalías viales
"""
from flask import Flask
from config import SECRET_KEY, UPLOAD_FOLDER
from auth import auth_bp, init_auth
from reports import reports_bp
from admin import admin_bp
from visualizations import visualizations_bp

def create_app():
    """Factory function para crear la aplicación Flask."""
    app = Flask(__name__)
    
    # Configuración
    app.secret_key = SECRET_KEY
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
    
    # Inicializar extensiones
    bcrypt = init_auth(app)
    
    # Registrar blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(visualizations_bp)
    
    return app

# Crear la aplicación
app = create_app()


if __name__ == "__main__":
    app.run(debug=False, host='127.0.0.1', port=5000)