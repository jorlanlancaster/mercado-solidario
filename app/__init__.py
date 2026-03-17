from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config

from datetime import timezone
from zoneinfo import ZoneInfo

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Faça login para acessar esta página."
login_manager.login_message_category = "warning"  # opcional (pra CSS)


def create_app():

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    # ✅ Filtro Jinja: exibe qualquer datetime salvo em UTC no horário do Brasil (Bahia)
    @app.template_filter("dt_br")
    def dt_br(value, fmt="%d/%m/%Y %H:%M"):
        if not value:
            return "-"
        # se vier "naive" (sem timezone), assume UTC
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(ZoneInfo("America/Sao_Paulo")).strftime(fmt)

    from app.auth import auth_bp
    from app.routes import main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    with app.app_context():
        from app.models import User
        db.create_all()
        _seed_admin()

    return app

def _seed_admin():
    from app.models import User
    admin = User.query.filter_by(username="admin").first()
    if not admin:
        admin = User(username="admin")
        admin.set_password("admin")
        db.session.add(admin)
        db.session.commit()