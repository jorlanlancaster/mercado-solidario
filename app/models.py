from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

class Family(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    responsavel_nome = db.Column(db.String(120), nullable=False)
    telefone = db.Column(db.String(30), nullable=True)
    endereco = db.Column(db.String(200), nullable=True)
    bairro = db.Column(db.String(80), nullable=True)
    qtd_membros = db.Column(db.Integer, nullable=True)
    observacoes = db.Column(db.String(250), nullable=True)
    ativo = db.Column(db.Boolean, default=True)

    saldo_creditos = db.Column(db.Integer, default=0)

    created_at = db.Column(db.DateTime, server_default=db.func.now())

class CreditTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    family_id = db.Column(db.Integer, db.ForeignKey("family.id"), nullable=False)
    family = db.relationship("Family", backref=db.backref("creditos_movimentos", lazy=True))

    tipo = db.Column(db.String(20), nullable=False)  # "entrada" ou "saida"
    valor = db.Column(db.Integer, nullable=False, default=0)  # em R$

    descricao = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(80), nullable=True)
    unidade = db.Column(db.String(20), nullable=True)  # ex: un, kg, pct
    estoque_atual = db.Column(db.Integer, default=0)
    estoque_minimo = db.Column(db.Integer, default=0)
    ativo = db.Column(db.Boolean, default=True)

    preco = db.Column(db.Integer, nullable=False, default=0)  # em R$ (sem centavos)

    created_at = db.Column(db.DateTime, server_default=db.func.now())


class Atendimento(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    family_id = db.Column(db.Integer, db.ForeignKey("family.id"), nullable=False)
    family = db.relationship("Family", backref=db.backref("atendimentos", lazy=True))

    total_valor = db.Column(db.Integer, nullable=False, default=0)
    observacao = db.Column(db.String(250), nullable=True)

    created_at = db.Column(db.DateTime, server_default=db.func.now())


class AtendimentoItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    atendimento_id = db.Column(db.Integer, db.ForeignKey("atendimento.id"), nullable=False)
    atendimento = db.relationship("Atendimento", backref=db.backref("itens", lazy=True))

    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product = db.relationship("Product")

    quantidade = db.Column(db.Integer, nullable=False, default=1)
    preco_unitario = db.Column(db.Integer, nullable=False, default=0)
    subtotal = db.Column(db.Integer, nullable=False, default=0)


class Donation(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    origem = db.Column(db.String(80), nullable=False)  # ex: "Culto", "Célula", "Empresa", etc.
    observacao = db.Column(db.String(250), nullable=True)

    created_at = db.Column(db.DateTime, server_default=db.func.now())



class DonationItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    donation_id = db.Column(db.Integer, db.ForeignKey("donation.id"), nullable=False)
    donation = db.relationship("Donation", backref=db.backref("itens", lazy=True))

    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product = db.relationship("Product")

    quantidade = db.Column(db.Integer, nullable=False, default=1)









@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
