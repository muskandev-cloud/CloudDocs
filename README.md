# CloudDocs – Cloud Document Management System

CloudDocs is a web-based Cloud Document Management System developed using Flask, Python, MySQL, and AWS S3.

The application allows users to securely register, log in, upload, manage, search, download, and delete documents through a web-based interface.

## Features

- User Registration and Login
- Secure Password Management
- User Profile Management
- Upload Documents
- AWS S3 Cloud Storage Integration
- View and Download Documents
- Delete Documents
- Search and Manage Documents
- MySQL Database Integration
- CSRF Protection
- Login Rate Limiting
- File Upload Validation

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend Programming |
| Flask | Web Framework |
| HTML | Webpage Structure |
| CSS | User Interface Design |
| MySQL | Database Management |
| AWS S3 | Cloud Document Storage |
| Boto3 | AWS Integration |
| Git | Version Control |
| GitHub | Source Code Management |

## System Architecture

The application uses three main components:

1. **Frontend:** HTML and CSS provide the user interface.
2. **Backend:** Python Flask handles authentication, document management, and application logic.
3. **Cloud and Database:** AWS S3 stores uploaded documents, while MySQL stores user and document information.

## Project Structure

```text
Cloud_Document_Management/
│
├── app.py
├── db_test.py
├── s3_test.py
├── .gitignore
│
├── statics/
│   └── CSS
│
└── templates/
    ├── dashboard.html
    ├── documents.html
    ├── login.html
    ├── register.html
    ├── profile.html
    ├── edit_profile.html
    └── change_password.html
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/muskandev-cloud/CloudDocs.git
```

### 2. Open the Project

```bash
cd CloudDocs
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate Virtual Environment (Windows)

```powershell
venv\Scripts\activate
```

### 5. Install Dependencies

Install the required Python packages used by the application.

### 6. Configure Environment Variables

Create a `.env` file in the project directory and configure your MySQL and AWS settings.

Never upload your `.env` file or AWS credentials to GitHub.

### 7. Run the Application

```bash
python app.py
```

Open the local application in your browser.

## Security Features

- Password hashing
- CSRF protection
- Login rate limiting
- File upload validation
- Environment-based configuration
- Secure session cookie settings

## Project Objective

The main objective of CloudDocs is to provide a centralized cloud-based platform for document storage and management, combining database management with cloud storage technology.

## Author

**Nitish Kumar**

GitHub: https://github.com/muskandev-cloud

---

*CloudDocs – Secure and Centralized Cloud Document Management.*