from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from datetime import timedelta

def init_jwt(app):
    app.config["JWT_SECRET_KEY"] = "super-secret-library-key"  
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=3)
    jwt = JWTManager(app)
    return jwt


def generate_token(user_id, role):
    token = create_access_token(identity=str(user_id), additional_claims={"role": int(role)})
    return token

