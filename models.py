from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class AdminUser(db.Model):
    __tablename__ = "admin_user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def is_authenticated(self): return True
    @property
    def is_active(self): return True
    @property
    def is_anonymous(self): return False
    def get_id(self): return str(self.id)

class Customer(db.Model):
    __tablename__ = "customer"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), unique=True, nullable=False, index=True)
    tracking_id = db.Column(db.String(40), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    invoice_path = db.Column(db.String(255), nullable=True)
    courier_receipt_path = db.Column(db.String(255), nullable=True)

    documents = db.relationship("Document", backref="customer", cascade="all, delete-orphan")
    steps = db.relationship("Step", backref="customer", cascade="all, delete-orphan", order_by="Step.order")

class Document(db.Model):
    __tablename__ = "document"
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    path = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class Step(db.Model):
    __tablename__ = "step"
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    order = db.Column(db.Integer, nullable=False)
    is_done = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, nullable=True)

    def mark(self, done: bool):
        from datetime import datetime
        self.is_done = bool(done)
        self.updated_at = datetime.utcnow() if self.is_done else None

DEFAULT_STEPS = ["SDM", "HRD", "MEA", "Embassy", "Dispatch", "Delivery"]