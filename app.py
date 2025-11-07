import chess
import os
import imaplib, base64
import smtplib
import email


from email.utils import parseaddr, parsedate_to_datetime
from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from email.mime.text import MIMEText
from email.utils import formataddr
from dotenv import load_dotenv
from datetime import datetime
from authlib.integrations.flask_client import OAuth

from models import db, Game, Mailthread, Message


load_dotenv('environ.env')  # load variables from .env
print("Environment variables loaded: ", os.environ.get('FLASK_SECRET_KEY'))

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mailchess.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret")


GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")

oauth = OAuth(app)
oauth.register(
    name="google",
    client_id = GOOGLE_CLIENT_ID,
    client_secret = GOOGLE_CLIENT_SECRET,
    server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={
        "scope": "openid email profile https://mail.google.com/"
        ,'access_type': 'offline'}
    )

    
# def imap_connect(user_email, access_token):
#     # connect with SSL
#     imap = imaplib.IMAP4_SSL("imap.gmail.com",port=993)
    
#     # build auth string
#     auth_string = f"user={user_email}\1auth=Bearer {access_token}\1\1"
#     auth_b64 = base64.b64encode(auth_string.encode("utf-8")).decode("utf-8")

#     # authenticate
#     imap.authenticate("XOAUTH2", lambda x: auth_string.encode("utf-8"))

#     # select inbox
#     imap.select("INBOX")

#     # fetch recent mail headers
#     result, data = imap.search(None, "ALL")
#     ids = data[0].split()
#     latest_id = ids[-3]
#     result, msg_data = imap.fetch(latest_id, "(RFC822)")
#     raw_email = msg_data[0][1]
#     msg = email.message_from_bytes(raw_email)

#     subject = msg["Subject"]
#     _,from_email = parseaddr(msg["from"])
#     _,to_email = parseaddr(msg["to"])
#     date = msg["date"]
#     body = msg["body"]

 
#     body = None
#     if msg.is_multipart():
#         for part in msg.walk():
#             content_type = part.get_content_type()
#             content_dispo = str(part.get("Content-Disposition"))

#             # skip attachments
#             if "attachment" in content_dispo:
#                 continue

#             if content_type == "text/plain":
#                 body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
#                 break
#             elif content_type == "text/html" and body is None:
#                 body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
#     else:
#         body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8")


#     new_mailthread = Mailthread(recipient=to_email, sender=from_email, subject=subject)
#     db.session.add(new_mailthread)
#     db.session.commit()

#     new_message = Message(sender = from_email, recipient = to_email, body=body, mail_id=new_mailthread.id)
#     db.session.add(new_message)
#     db.session.commit()
#     # print("Subject: ", subject, "\nFrom: ", from_email, "\nTo: ", to_email, "\nDate: ", date, "\nBody: ", body)
    
#     imap.logout()

def get_body_from_msg(msg):
   
    body = None
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_dispo = str(part.get("Content-Disposition"))
            if "attachment" in content_dispo:
                continue
            if content_type == "text/plain":
                body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
                break
            elif content_type == "text/html" and body is None:
                body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
    else:
        body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8")
    return body

def store_thread(imap, subject_filter=None):
    print("::HEYO :::")
    search_criteria = "ALL"
    if subject_filter:
        search_criteria = f'(HEADER Subject "{subject_filter}")'

    result, data = imap.search(None, search_criteria)
    ids = data[0].split()
    if not ids:
        print("No emails found.")
        return None

    # Use first message as thread header
    first_msg_id = ids[-4]
    result, msg_data = imap.fetch(first_msg_id, "(RFC822)")
    print(result)
    root_msg = email.message_from_bytes(msg_data[0][1])

    new_thread = Mailthread(
        sender=root_msg["From"],
        recipient=root_msg["To"],
        subject=root_msg["Subject"]
    )
    db.session.add(new_thread)
    db.session.flush()  # assign new_thread.id

    # Loop over all messages
    for mail_id in ids[-4]:
        result, msg_data = imap.fetch(mail_id, "(RFC822)")
        raw = msg_data[0][1]
        msg = email.message_from_bytes(raw)

        body = get_body_from_msg(msg)

        new_message = Message(
            sender=msg["From"],
            recipient=msg["To"],
            body=body or "",
            mail_id=new_thread.id
        )
        db.session.add(new_message)
    print("::: I COMPLETED :::")
    db.session.commit()

def imap_connect(user_email, access_token):
    imap = imaplib.IMAP4_SSL("imap.gmail.com", port=993)
    auth_string = f"user={user_email}\1auth=Bearer {access_token}\1\1"
    imap.authenticate("XOAUTH2", lambda x: auth_string.encode("utf-8"))
    imap.select("INBOX")
    store_thread(imap)  # Fetch and store all threads
    imap.logout()
    print("::: LOGGED OUT :::")

def send_email(mime_msg):
    smtp_server = "smtp.gmail.com"
    smtp_port = 587
    smtp_user = "jacobsteinthal.4@gmail.com"
    smtp_pass = "raep qjyh xxsa ssyf"  # not your normal Gmail password!

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(mime_msg)

def caesar_encrypt(text, shift=3):
    result = ""
    for char in text:
        if char.isalpha():  # Only encrypt letters
            base = ord('A') if char.isupper() else ord('a')
            result += chr((ord(char) - base + shift) % 26 + base)
        else:
            result += char  # Keep spaces, punctuation unchanged
    return result


def caesar_decrypt(text, shift=3):
    return caesar_encrypt(text, -shift)

def smtp_send_email(user_email, access_token, to, subject, body):
    auth_string = f"user={user_email}\1auth=Bearer {access_token}\1\1"
    auth_b64 = base64.b64encode(auth_string.encode()).decode()

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    code, resp = server.docmd("AUTH", "XOAUTH2 " + auth_b64)

    if code != 235:
        raise Exception("Authentication failed:", resp)

    message = f"Subject: {subject}\n\n{body}"
    server.sendmail(user_email, to, message)
    server.quit()

def message_to_email(msg):
    # Create plain text email
    msg.body = f"{msg.body}\n\nMove: {msg.move or 'No move'}"
    encrypted_body = caesar_encrypt(msg.body)  # Simple encoding for demonstration
    mime_msg = MIMEText(encrypted_body, "plain")
    
    # Add headers
    mime_msg["From"] = formataddr(("MailChess", msg.sender))   # (display name, address)
    mime_msg["To"] = msg.recipient
    mime_msg["Subject"] = f"MailChess move: {msg.move or 'Message'}"
    
    return mime_msg




# --- DB Initialization ---
def init_db():
    with app.app_context():
        db.create_all()

# --- Helper: Get or Create Game ---
def get_or_create_game(p1, p2, id):
    players = sorted([p1, p2])
    game = Game.query.filter_by(player1=players[0], player2=players[1]).first()
    if game:
        return game.id, game.fen
    else:
        board = chess.Board()
        fen = board.fen()
        new_game = Game(player1=players[0], player2=players[1], fen=fen, mail_id = id)
        db.session.add(new_game)
        db.session.commit()
        return new_game.id, fen


# --- Routes ---
@app.route("/", methods=["GET", "POST"])
def inbox():
    if session.get("user") is None: 
        return redirect(url_for("login"))
    user = session.get("user")

    me = user.get("name")
    threads = Mailthread.query.filter_by().all()
    
    if request.method == "POST":
        new_mail = request.form.get("new_mail")
        subject = request.form.get("subject")
        if request.form.get("imap")=='imap':
            imap_connect(user.get("email"), session["access_token"])
        if new_mail:
            mailthread = Mailthread(recipient=new_mail, sender=user.get("email"),subject=subject)
            db.session.add(mailthread)
            db.session.commit()
            print("committed")
            return redirect(url_for("thread", thread_id=mailthread.id)) 
        
    return render_template("inbox.html", me=me, threads=threads)



@app.route("/thread/<int:thread_id>", methods=["GET", "POST"])
def thread(thread_id):
    user = session.get("user")
    thread = Mailthread.query.get_or_404(thread_id)
    me = thread.sender
    other = thread.recipient

    # Get or create the chess game
    game_id, fen = get_or_create_game(me, other, thread.id)

    if request.method == "POST":
        body = request.form.get("body")
        move_uci = request.form.get("move")

        board = chess.Board(fen)
        if move_uci:
            try:
                move = board.parse_uci(move_uci)
                if move in board.legal_moves:
                    board.push(move)
                    fen = board.fen()
                    if board.is_game_over():
                        result = board.result()
                        print(f"Game over! Result: {result}")
                        # Optionally mark the winner in DB
                        # Reset board for new game if desired
                        board.reset()
                        fen = board.fen()
                else:
                    print("Illegal move attempted")
            except Exception as e:
                print(f"Invalid move string: {e}")

        # Update game state in DB
        game = Game.query.get(game_id)
        game.fen = fen
        db.session.commit()

        # Save message
        msg = Message(sender=me, recipient=other, body=body, move=move_uci, mail_id=thread.id)
        db.session.add(msg)
        db.session.commit()
        # Send email
        user_token = session["access_token"]

        smtp_send_email(user.get("email"),user_token, other, f"MailChess move: {move_uci or 'Message'}", f"{body}\n\nMove: {move_uci or 'No move'}")


        # mime_msg = message_to_email(msg)
        # send_email(mime_msg)
        return redirect(url_for("thread", thread_id=thread_id))  # only need thread_id

    # GET request — fetch messages
    messages = Message.query.filter_by(mail_id=thread.id).order_by(Message.timestamp.asc()).all()
    won_games = [g for g in thread.games if g.victor == 1]
    won_count = len(won_games) 
    return render_template(
        "thread.html",
        thread=thread,
        me=me,
        other=other,
        fen=fen,
        messages=messages,
        won_count = won_count
        
    )




@app.route("/login")
def login():
    redirect_uri = url_for("auth_callback", _external=True)
    print(redirect_uri)
    return oauth.google.authorize_redirect(redirect_uri)

@app.route("/auth/callback")
def auth_callback():
    token = oauth.google.authorize_access_token()
    access_token = token["access_token"]
    userinfo = token["userinfo"]   # Authlib automatically fetches userinfo for Google
    session["user"] = userinfo
    session["access_token"] = access_token
    return redirect(url_for("inbox"))  # only need thread_id
    
# --- Run App ---
if __name__ == "__main__":
    if not os.path.exists("mailchess.db"):
        init_db()
    app.run(debug=True)
