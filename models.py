from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

# --- Models ---
class Game(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    player1 = db.Column(db.String(100), nullable=False)
    player2 = db.Column(db.String(100), nullable=False)
    fen = db.Column(db.Text, nullable=False)
    victor = db.Column(db.Integer, default=0)
    mail_id = db.Column(db.Integer, db.ForeignKey('mailthread.id'), nullable=True)

class Mailthread(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    recipient = db.Column(db.String(100), nullable=False)
    sender = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(200), nullable=False)

    messages = db.relationship('Message', backref='thread', lazy = True)
    games = db.relationship('Game', backref='message', lazy=True)    

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(100), nullable=False)
    recipient = db.Column(db.String(100), nullable=False)
    body = db.Column(db.Text, nullable=False)
    move = db.Column(db.String(20), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    mail_id = db.Column(db.Integer, db.ForeignKey('mailthread.id'), nullable=True)