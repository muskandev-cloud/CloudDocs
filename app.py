import uuid
import boto3
import os
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from flask_bcrypt import Bcrypt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv, set_key

# Load environment variables
from pathlib import Path

load_dotenv(
    dotenv_path=Path(__file__).resolve().parent / ".env",
    override=True
)
# AWS S3 Configuration
s3_client = boto3.client(
    "s3",
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    region_name=os.getenv("AWS_REGION")
)

S3_BUCKET = os.getenv("S3_BUCKET_NAME")
print("APP S3 BUCKET:", repr(S3_BUCKET))


if not S3_BUCKET:
    raise ValueError("S3_BUCKET_NAME is missing from .env")

# Flask Configuration

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[]
)

app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

@app.errorhandler(413)
def file_too_large(error):
    return "File is too large! Maximum upload size is 10 MB.", 413
app.secret_key = os.getenv("SECRET_KEY")


if not app.secret_key:
    raise ValueError("SECRET_KEY is missing from .env")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False



csrf = CSRFProtect(app)

bcrypt = Bcrypt(app)


# ==================================
# MYSQL DATABASE CONNECTION
# ==================================

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=3306,
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )


# ==================================
# REGISTRATION PAGE
# ==================================

@app.route("/")
def home():
    return render_template("register.html")


# ==================================
# REGISTER USER
# ==================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
            INSERT INTO users (username, email, password)
            VALUES (%s, %s, %s)
            """

            cursor.execute(query, (username, email, hashed_password))
            connection.commit()

            cursor.close()
            connection.close()

            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login_page"))

        except mysql.connector.Error as e:
            flash("Registration failed. Email may already be registered.", "error")
            return redirect(url_for("register"))

    return render_template("register.html")



# ==================================
# LOGIN PAGE
# ==================================

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login_page():

    if request.method == "GET":
        return render_template("login.html")

    email = request.form["email"]
    password = request.form["password"]

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        if user and bcrypt.check_password_hash(
            user["password"], password
        ):

            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login_page"))

    except mysql.connector.Error:
        return "Database connection error."


# ==================================
# DASHBOARD
# ==================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Count total documents
        cursor.execute(
            "SELECT COUNT(*) AS total FROM documents WHERE user_id = %s",
            (session["user_id"],)
        )

        total_documents = cursor.fetchone()["total"]

        # Calculate total storage used from AWS S3
        total_storage = 0

        cursor.execute(
            "SELECT s3_key FROM documents WHERE user_id = %s",
            (session["user_id"],)
        )

        user_documents = cursor.fetchall()

        for document in user_documents:
            s3_response = s3_client.head_object(
                Bucket=S3_BUCKET,
                Key=document["s3_key"]
            )

            total_storage += s3_response["ContentLength"]

        # Convert bytes into MB
        total_storage_mb = round(
            total_storage / (1024 * 1024), 2
        )

        # Get 5 most recent documents
        cursor.execute(
            """
            SELECT id, file_name, upload_date
            FROM documents
            WHERE user_id = %s
            ORDER BY upload_date DESC
            LIMIT 5
            """,
            (session["user_id"],)
        )

        recent_documents = cursor.fetchall()

        cursor.close()
        connection.close()

        return render_template(
            "dashboard.html",
            username=session["username"],
            total_documents=total_documents,
            total_storage_mb=total_storage_mb,
            recent_documents=recent_documents
        )

    except Exception as e:
        return f"Dashboard error: {e}"



# ==================================
# UPLOAD DOCUMENT TO AWS S3
# ==================================

@app.route("/upload", methods=["POST"])
def upload_document():
    print("UPLOAD ROUTE HIT", flush=True)
    global S3_BUCKET

    if "user_id" not in session:
        return redirect(url_for("login"))

    if "file" not in request.files:
        return "No file selected"

    file = request.files["file"]

    if file.filename == "":
        return "No file selected"

    try:
        allowed_extensions = {"pdf", "docx", "txt", "jpg", "jpeg", "png"}

        if "." not in file.filename:
            return "Invalid file. Please select a supported file."

        file_extension = file.filename.rsplit(".", 1)[1].lower()

        if file_extension not in allowed_extensions:
            return "File type not allowed. Upload PDF, DOCX, TXT, JPG, JPEG, or PNG files only."

        filename = secure_filename(file.filename)
        
        filename = secure_filename(file.filename)

        # Create unique S3 file path
        unique_filename = f"{uuid.uuid4().hex}_{filename}"

        s3_key = f"user_{session['user_id']}/{unique_filename}"

        # Debug information
        print("DEBUG - Bucket:", repr(S3_BUCKET))
        print("DEBUG - File:", repr(file.filename))
        print("DEBUG - S3 Key:", repr(s3_key))

        # Upload document to AWS S3
        # Debug information
        print("DEBUG BUCKET:", repr(S3_BUCKET), flush=True)
        print("DEBUG FILE:", repr(file.filename), flush=True)
        print("DEBUG S3 KEY:", repr(s3_key), flush=True)

        # Upload document to AWS S3
        s3_client.upload_fileobj(
           file,
           S3_BUCKET,
           s3_key
)

        # Save document details in MySQL
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO documents (user_id, file_name, s3_key)
            VALUES (%s, %s, %s)
            """,
            (session["user_id"], filename, s3_key)
        )

        connection.commit()

        cursor.close()
        connection.close()

        print("Document details saved in MySQL!")

        return redirect(url_for("dashboard"))

    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Upload failed: {e}"

# ==================================
# DOWNLOAD DOCUMENT
# ==================================

@app.route("/download/<int:document_id>")
def download_document(document_id):

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT file_name, s3_key
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, session["user_id"])
        )

        document = cursor.fetchone()

        cursor.close()
        connection.close()

        if not document:
            return "Document not found or access denied", 404

        download_url = s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": S3_BUCKET,
                "Key": document["s3_key"],
                "ResponseContentDisposition":
                    f'attachment; filename="{document["file_name"]}"'
            },
            ExpiresIn=300
        )

        return redirect(download_url)

    except Exception as e:
        return f"Download failed: {e}"  
    # ==================================
# PREVIEW PDF DOCUMENT
# ==================================

@app.route("/preview/<int:document_id>")
def preview_document(document_id):

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT file_name, s3_key
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, session["user_id"])
        )

        document = cursor.fetchone()

        cursor.close()
        connection.close()

        if not document:
            return "Document not found or access denied", 404

        if not document["file_name"].lower().endswith(".pdf"):
            return "Preview is available only for PDF files.", 400

        preview_url = s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": S3_BUCKET,
                "Key": document["s3_key"],
                "ResponseContentDisposition": "inline",
                "ResponseContentType": "application/pdf"
            },
            ExpiresIn=300
        )

        return redirect(preview_url)

    except Exception as e:
        return f"Preview failed: {e}"

# ==================================
# DELETE DOCUMENT
# ==================================

@app.route("/delete/<int:document_id>", methods=["POST"])
def delete_document(document_id):

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Find document belonging to logged-in user
        cursor.execute(
            """
            SELECT s3_key
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, session["user_id"])
        )

        document = cursor.fetchone()

        if not document:
            cursor.close()
            connection.close()
            return "Document not found or access denied", 404

        # Delete file from AWS S3
        s3_client.delete_object(
            Bucket=S3_BUCKET,
            Key=document["s3_key"]
        )

        # Delete document record from MySQL
        cursor.execute(
            """
            DELETE FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, session["user_id"])
        )

        connection.commit()

        cursor.close()
        connection.close()

        return redirect(url_for("my_documents"))

    except Exception as e:
        return f"Document deletion failed: {e}"

# ==================================
# MY DOCUMENTS
# ==================================

@app.route("/documents")
def my_documents():

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, file_name, s3_key, upload_date
            FROM documents
            WHERE user_id = %s
            ORDER BY upload_date DESC
            """,
            (session["user_id"],)
        )

        documents = cursor.fetchall()
        for document in documents:
            s3_response = s3_client.head_object(
                Bucket=S3_BUCKET,
                Key=document["s3_key"]
            )

            document["file_size"] = round(
                s3_response["ContentLength"] / 1024, 2
            )

            document["file_type"] = document["file_name"].rsplit(".", 1)[-1].upper()

        cursor.close()
        connection.close()

        return render_template(
            "documents.html",
            documents=documents
        )

    except Exception as e:
        return f"Unable to load documents: {e}"

# ==================================
# USER PROFILE
# ==================================

@app.route("/profile")
def profile():

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT username, email, created_at
            FROM users
            WHERE id = %s
            """,
            (session["user_id"],)
        )

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        if not user:
            return "User not found", 404

        return render_template("profile.html", user=user)

    except Exception as e:
        return f"Profile error: {e}"   


# ==================================
# EDIT PROFILE
# ==================================

@app.route("/edit-profile", methods=["GET", "POST"])
def edit_profile():

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":

            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip()

            if not username or not email:
                cursor.close()
                connection.close()
                return "Please fill in all fields."

            cursor.execute(
                "SELECT id FROM users WHERE email = %s AND id != %s",
                (email, session["user_id"])
            )

            existing_user = cursor.fetchone()

            if existing_user:
                cursor.close()
                connection.close()
                return "This email address is already registered."

            cursor.execute(
                """
                UPDATE users
                SET username = %s, email = %s
                WHERE id = %s
                """,
                (username, email, session["user_id"])
            )

            connection.commit()
            session["username"] = username

            cursor.close()
            connection.close()

            return redirect(url_for("profile"))

        cursor.execute(
            "SELECT username, email FROM users WHERE id = %s",
            (session["user_id"],)
        )

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        if not user:
            return "User not found.", 404

        return render_template("edit_profile.html", user=user)

    except Exception as e:
        return f"Profile update failed: {e}"

# ==================================
# CHANGE PASSWORD
# ==================================

@app.route("/change-password", methods=["GET", "POST"])
def change_password():

    if "user_id" not in session:
        return redirect(url_for("login_page"))

    if request.method == "POST":

        current_password = request.form.get("current_password")
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")

        if not current_password or not new_password or not confirm_password:
            return "Please fill in all fields."

        if new_password != confirm_password:
            return "New passwords do not match."

        if len(new_password) < 8:
            return "New password must be at least 8 characters."

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT password FROM users WHERE id = %s",
                (session["user_id"],)
            )

            user = cursor.fetchone()

            if not user:
                cursor.close()
                connection.close()
                return "User not found."

            if not bcrypt.check_password_hash(
                user["password"], current_password
            ):
                cursor.close()
                connection.close()
                return "Current password is incorrect."

            hashed_password = bcrypt.generate_password_hash(
                new_password
            ).decode("utf-8")

            cursor.execute(
                "UPDATE users SET password = %s WHERE id = %s",
                (hashed_password, session["user_id"])
            )

            connection.commit()
            cursor.close()
            connection.close()

            return "Password changed successfully!"

        except Exception as e:
            return f"Password change failed: {e}"

    return render_template("change_password.html")

# ==================================
# LOGOUT
# ==================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login_page"))


# ==================================
# RUN APPLICATION
# ==================================


@app.errorhandler(429)
def ratelimit_error(error):
    return (
        "Too many login attempts. Please wait one minute before trying again.",
        429
    )
if __name__ == "__main__":
    app.run(debug=True)