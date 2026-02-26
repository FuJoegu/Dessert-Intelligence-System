from .chat import chat_bp
from .desserts import desserts_bp


def register_routes(app):
    app.register_blueprint(desserts_bp)
    app.register_blueprint(chat_bp)
