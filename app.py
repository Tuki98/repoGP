import os
from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from dotenv import load_dotenv

from config import config
from models import db

load_dotenv()

def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    CORS(app, resources={
        r"/api/*": {
            "origins": app.config.get('CORS_ORIGINS', ['*']),
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "supports_credentials": True
        }
    })
    
    db.init_app(app)
    
    jwt = JWTManager(app)
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({
            'error': 'Token has expired',
            'message': 'Please login again'
        }), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({
            'error': 'Invalid token',
            'message': str(error)
        }), 401
    
    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({
            'error': 'Authorization required',
            'message': 'Request does not contain a valid token'
        }), 401
    
    from routes.auth import auth_bp
    from routes.bundles import bundles_bp
    from routes.transformations import transformations_bp
    from routes.sales import sales_bp
    from routes.reports import reports_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(bundles_bp, url_prefix='/api/bundles')
    app.register_blueprint(transformations_bp, url_prefix='/api/transformations')
    app.register_blueprint(sales_bp, url_prefix='/api/sales-orders')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
    
    @app.route('/api/locations', methods=['GET'])
    def get_locations():
        from routes.reports import get_locations as locations_handler
        return locations_handler()
    
    @app.route('/api/stats/dashboard', methods=['GET'])
    def dashboard():
        from routes.reports import dashboard_stats
        return dashboard_stats()
    
    @app.route('/api/internal-credits', methods=['GET'])
    def internal_credits():
        from routes.sales import get_internal_credits
        return get_internal_credits()
    
    @app.route('/api/labels/<lot_id>/reprint', methods=['POST'])
    def reprint_label(lot_id):
        from routes.reports import reprint_label as reprint_handler
        return reprint_handler(lot_id)
    
    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'message': 'GRP Inventory API is running'
        }), 200
    
    @app.route('/', methods=['GET'])
    def root():
        return jsonify({
            'name': 'GRP Inventory Backend API',
            'version': '3.0.0',
            'description': 'Inventory Management System for GRP',
            'endpoints': {
                'auth': '/api/auth',
                'bundles': '/api/bundles',
                'transformations': '/api/transformations',
                'sales_orders': '/api/sales-orders',
                'internal_credits': '/api/internal-credits',
                'reports': '/api/reports',
                'locations': '/api/locations',
                'dashboard': '/api/stats/dashboard',
                'health': '/api/health'
            }
        }), 200
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            'error': 'Not found',
            'message': 'The requested resource was not found'
        }), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify({
            'error': 'Internal server error',
            'message': 'An unexpected error occurred'
        }), 500
    
    with app.app_context():
        db.create_all()
    
    return app


app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
