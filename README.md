# DarkFlaskBlog - Full Feature

This is a Flask-based dark-mode blog with:
- Register/Login (first user becomes admin)
- Add/Edit/Delete posts with optional image upload
- Pagination (5 posts per page)
- User profile page showing user's posts
- Admin panel to manage users/posts and promote users
- Deploy-ready (Procfile + gunicorn). Use environment variables FLASK_SECRET and DATABASE_URL in production.

Quick start:
1. python -m venv venv
2. source venv/bin/activate  (or venv\Scripts\activate on Windows)
3. pip install -r requirements.txt
4. python app.py
5. open http://localhost:5000
