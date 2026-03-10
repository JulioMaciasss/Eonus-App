from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

# Inicializamos SQLAlchemy aquí, pero sin vincularlo a la app todavía
db = SQLAlchemy()

# --- MODELO DE USUARIOS ---
class Users(UserMixin, db.Model):
    __tablename__ = 'usuarios'

    idusuarios = db.Column(db.Integer, primary_key=True)
    idcliente = db.Column(db.Integer, nullable=True)
    nombre_usu = db.Column(db.String(45), unique=True, nullable=False)
    email = db.Column(db.String(45), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    admin = db.Column(db.Boolean, default=False)

    def get_id(self):
        return str(self.idusuarios)
